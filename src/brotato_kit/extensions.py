"""AI-extensible runtime manager for strategies, capability patches, character profiles, and behavior logic rules."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .errors import STRATEGY_CONFLICT, STRATEGY_INVALID, KitError
from .runner.safe_eval import validate_condition
from .macros import validate_macro_extension
from .runner.strategy import StrategyStore, validate_strategy_schema, validate_threat_patch

logger = logging.getLogger("brotato_kit.extensions")

_EXT_NAME_RE = re.compile(r"^[a-z0-9_-]{1,64}$")
VALID_KINDS = {"strategy", "patch", "profile", "behavior", "macro"}
HISTORY_LIMIT = 10
MAX_REROLLS_PER_WAVE = 10

# hook name -> one-line description (single source of truth for validation + `schema` discovery)
BEHAVIOR_HOOKS: Dict[str, str] = {
    "combat_policy": "When `when` matches, merge `set` (threat-config keys) into the combat policy.",
    "shop_item_bonus": "Add `bonus_tier` (-4..4) to matching `item_ids` during shop scoring (tier>=2 => buy).",
    "upgrade_bonus": "Add `bonus_score` (-20..20) to level-up upgrades matching `stat`.",
    "item_box_override": "Force `action` (take|recycle) for matching crate `item_ids`.",
    "shop_reroll_rule": "After buys, emit `reroll` (max `max_rerolls`/wave) if gold-reroll_cost >= `min_gold_after`.",
    "shop_lock_rule": "Lock unbought, unlocked shop slots whose item is in `item_ids`.",
    "death_diagnosis": "On death, attach {tag, advice} to the death report when `when` matches.",
}


def _validate_name(name: str) -> str:
    if not isinstance(name, str) or not _EXT_NAME_RE.fullmatch(name):
        raise KitError(
            STRATEGY_INVALID,
            f"Invalid extension name `{name}`",
            "Extension name must match ^[a-z0-9_-]{1,64}$.",
        )
    return name


def _canonical_ver(data: Dict[str, Any]) -> str:
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]


def _atomic_write(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f"{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for attempt in range(3):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 2:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def validate_behavior_extension(payload: Dict[str, Any]) -> None:
    """Validate declarative behavior logic extension schema, priority/enabled types, and all AST conditions."""
    if not isinstance(payload, dict):
        raise KitError(STRATEGY_INVALID, "Behavior extension must be a JSON object")

    if "enabled" in payload and not isinstance(payload["enabled"], bool):
        raise KitError(STRATEGY_INVALID, "Behavior `enabled` must be a boolean")
    if "priority" in payload:
        pr = payload["priority"]
        if isinstance(pr, bool) or not isinstance(pr, int) or not (-1000 <= pr <= 1000):
            raise KitError(STRATEGY_INVALID, "Behavior `priority` must be an integer in [-1000, 1000]")

    hooks = payload.get("hooks")
    if not isinstance(hooks, dict):
        raise KitError(STRATEGY_INVALID, "Behavior extension requires `hooks` object")

    allowed_hooks = set(BEHAVIOR_HOOKS)
    unknown = set(hooks.keys()) - allowed_hooks
    if unknown:
        raise KitError(STRATEGY_INVALID, f"Unknown behavior hook(s): {sorted(unknown)}", f"Allowed: {sorted(allowed_hooks)}")

    for hname, hval in hooks.items():
        if not isinstance(hval, list):
            raise KitError(STRATEGY_INVALID, f"Behavior hook `{hname}` must be a list")

    for rule in hooks.get("combat_policy", []):
        if not isinstance(rule, dict):
            raise KitError(STRATEGY_INVALID, "combat_policy rule must be an object")
        validate_condition(str(rule.get("when", "always")))
        if not isinstance(rule.get("set"), dict):
            raise KitError(STRATEGY_INVALID, "combat_policy rule requires `set` object")
        validate_threat_patch(rule["set"])

    for rule in hooks.get("shop_item_bonus", []):
        if not isinstance(rule, dict):
            raise KitError(STRATEGY_INVALID, "shop_item_bonus rule must be an object")
        validate_condition(str(rule.get("when", "always")))
        ids = rule.get("item_ids")
        if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
            raise KitError(STRATEGY_INVALID, "shop_item_bonus requires string list `item_ids`")
        bt = rule.get("bonus_tier", 1)
        if isinstance(bt, bool) or not isinstance(bt, int) or not (-4 <= bt <= 4):
            raise KitError(STRATEGY_INVALID, "shop_item_bonus `bonus_tier` must be int in [-4, 4]")

    for rule in hooks.get("upgrade_bonus", []):
        if not isinstance(rule, dict):
            raise KitError(STRATEGY_INVALID, "upgrade_bonus rule must be an object")
        validate_condition(str(rule.get("when", "always")))
        st = rule.get("stat")
        if not isinstance(st, str) or not st.startswith("stat_") or len(st) <= 5:
            raise KitError(STRATEGY_INVALID, "upgrade_bonus requires valid `stat` (e.g., `stat_max_hp`)")
        bs = rule.get("bonus_score", 0.0)
        if isinstance(bs, bool) or not isinstance(bs, (int, float)) or not (-20.0 <= float(bs) <= 20.0):
            raise KitError(STRATEGY_INVALID, "upgrade_bonus `bonus_score` must be float in [-20, 20]")

    for rule in hooks.get("item_box_override", []):
        if not isinstance(rule, dict):
            raise KitError(STRATEGY_INVALID, "item_box_override rule must be an object")
        validate_condition(str(rule.get("when", "always")))
        ids = rule.get("item_ids")
        if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
            raise KitError(STRATEGY_INVALID, "item_box_override requires string list `item_ids`")
        if rule.get("action") not in {"take", "recycle"}:
            raise KitError(STRATEGY_INVALID, "item_box_override `action` must be `take` or `recycle`")

    for rule in hooks.get("shop_reroll_rule", []):
        if not isinstance(rule, dict):
            raise KitError(STRATEGY_INVALID, "shop_reroll_rule rule must be an object")
        validate_condition(str(rule.get("when", "always")))
        mr = rule.get("max_rerolls", 1)
        if isinstance(mr, bool) or not isinstance(mr, int) or not (1 <= mr <= MAX_REROLLS_PER_WAVE):
            raise KitError(STRATEGY_INVALID, f"shop_reroll_rule `max_rerolls` must be int in [1, {MAX_REROLLS_PER_WAVE}]")
        mg = rule.get("min_gold_after", 0)
        if isinstance(mg, bool) or not isinstance(mg, int) or not (0 <= mg <= 100000):
            raise KitError(STRATEGY_INVALID, "shop_reroll_rule `min_gold_after` must be int in [0, 100000]")

    for rule in hooks.get("shop_lock_rule", []):
        if not isinstance(rule, dict):
            raise KitError(STRATEGY_INVALID, "shop_lock_rule rule must be an object")
        validate_condition(str(rule.get("when", "always")))
        ids = rule.get("item_ids")
        if not isinstance(ids, list) or not ids or not all(isinstance(x, str) for x in ids):
            raise KitError(STRATEGY_INVALID, "shop_lock_rule requires non-empty string list `item_ids`")

    for rule in hooks.get("death_diagnosis", []):
        if not isinstance(rule, dict):
            raise KitError(STRATEGY_INVALID, "death_diagnosis rule must be an object")
        validate_condition(str(rule.get("when", "always")))
        tag = rule.get("tag")
        if not isinstance(tag, str) or not _EXT_NAME_RE.fullmatch(tag):
            raise KitError(STRATEGY_INVALID, "death_diagnosis requires `tag` matching ^[a-z0-9_-]{1,64}$")
        adv = rule.get("advice", "")
        if not isinstance(adv, str) or len(adv) > 500:
            raise KitError(STRATEGY_INVALID, "death_diagnosis `advice` must be a string <= 500 chars")


def validate_patch_extension(payload: Dict[str, Any], strategies: Optional[StrategyStore] = None) -> None:
    if not isinstance(payload, dict) or not isinstance(payload.get("set"), dict):
        raise KitError(STRATEGY_INVALID, "Patch extension requires `set` object")
    when = payload.get("when", {})
    if not isinstance(when, dict):
        raise KitError(STRATEGY_INVALID, "Patch extension `when` must be an object")

    allowed_when = {"min_max_weapons", "dlc", "free_reroll"}
    extra_keys = set(when.keys()) - allowed_when
    if extra_keys:
        raise KitError(STRATEGY_INVALID, f"Unknown patch `when` key(s): {sorted(extra_keys)}", f"Allowed: {sorted(allowed_when)}")
    if "min_max_weapons" in when and (isinstance(when["min_max_weapons"], bool) or not isinstance(when["min_max_weapons"], int)):
        raise KitError(STRATEGY_INVALID, "`when.min_max_weapons` must be an integer")
    if "dlc" in when and not isinstance(when["dlc"], str):
        raise KitError(STRATEGY_INVALID, "`when.dlc` must be a string")
    if "free_reroll" in when and not isinstance(when["free_reroll"], bool):
        raise KitError(STRATEGY_INVALID, "`when.free_reroll` must be a boolean")

    # Validate the patch `set` itself AND dry-compose against built-in strategies to prevent global breakage (P0-2)
    validate_strategy_schema(payload["set"])
    if strategies is not None and strategies.base_dir.exists():
        test_caps = {
            "max_weapons": max(6, int(when.get("min_max_weapons", 6))),
            "dlc_ids": [str(when["dlc"])] if "dlc" in when else [],
        }
        test_fr = bool(when.get("free_reroll", False))
        for f in sorted(strategies.base_dir.glob("character_*.json"))[:5]:
            strategies._compose(f.stem, test_caps, test_fr, strategies.load_override(f.stem), extra_patch=payload)


def validate_profile_extension(payload: Dict[str, Any]) -> None:
    if not isinstance(payload, dict) or not isinstance(payload.get("archetype"), str):
        raise KitError(STRATEGY_INVALID, "Profile extension requires string `archetype`")
    for k in ("start_weapons", "shop_weapons"):
        if k in payload and (not isinstance(payload[k], list) or not all(isinstance(x, str) for x in payload[k])):
            raise KitError(STRATEGY_INVALID, f"Profile `{k}` must be a list of strings")


class ExtensionManager:
    """
    Manages runtime-extensible files under `<state_dir>/extensions/{patches,profiles,behaviors}/`
    and delegates `strategy` to shared StrategyStore.
    """

    def __init__(self, state_dir: Path, strategies: Optional[StrategyStore] = None) -> None:
        self.state_dir = state_dir
        self.ext_root = state_dir / "extensions"
        self.history_root = self.ext_root / ".history"
        self.strategies = strategies or StrategyStore(state_dir)

    def _dir_for(self, kind: str) -> Path:
        folder_map = {"patch": "patches", "profile": "profiles", "behavior": "behaviors", "macro": "macros"}
        if kind not in folder_map:
            raise KitError(STRATEGY_INVALID, f"Unknown extension kind `{kind}`", f"Allowed: {sorted(VALID_KINDS)}")
        return self.ext_root / folder_map[kind]

    def _validate_by_kind(self, kind: str, payload: Dict[str, Any]) -> None:
        if kind == "behavior":
            validate_behavior_extension(payload)
        elif kind == "patch":
            validate_patch_extension(payload, strategies=self.strategies)
        elif kind == "profile":
            validate_profile_extension(payload)
        elif kind == "macro":
            validate_macro_extension(payload)
        else:
            raise KitError(STRATEGY_INVALID, f"Unknown kind `{kind}`")

    def list_extensions(self, kind: str) -> Dict[str, Any]:
        if kind not in VALID_KINDS:
            raise KitError(STRATEGY_INVALID, f"Unknown extension kind `{kind}`", f"Allowed: {sorted(VALID_KINDS)}")
        if kind == "strategy":
            builtin = sorted(p.stem for p in self.strategies.base_dir.glob("character_*.json")) if self.strategies.base_dir.exists() else []
            overrides = sorted(p.stem for p in self.strategies.overrides_dir.glob("*.json")) if self.strategies.overrides_dir.exists() else []
            return {"kind": kind, "builtin_count": len(builtin), "builtin": builtin, "overrides": overrides}
        d = self._dir_for(kind)
        items = sorted(p.stem for p in d.glob("*.json")) if d.exists() else []
        return {"kind": kind, "items": items}

    def get_extension(
        self,
        kind: str,
        name: str,
        *,
        capabilities: Optional[Dict[str, Any]] = None,
        free_reroll: bool = False,
    ) -> Dict[str, Any]:
        if kind == "strategy":
            eff, ver = self.strategies.resolve(name, capabilities=capabilities, free_reroll=free_reroll)
            return {"kind": kind, "name": name, "exists": True, "version": ver, "payload": eff}
        nm = _validate_name(name)
        p = self._dir_for(kind) / f"{nm}.json"
        if not p.exists():
            return {"kind": kind, "name": nm, "exists": False, "version": "none", "payload": {}}
        data = json.loads(p.read_text(encoding="utf-8"))
        return {"kind": kind, "name": nm, "exists": True, "version": _canonical_ver(data), "payload": data}

    def upsert_extension(
        self,
        kind: str,
        name: str,
        payload: Dict[str, Any],
        *,
        dry_run: bool = True,
        expect_base: Optional[str] = None,
        capabilities: Optional[Dict[str, Any]] = None,
        free_reroll: bool = False,
    ) -> Dict[str, Any]:
        if kind == "strategy":
            return self.strategies.update(
                name, payload, dry_run=dry_run, expect_base=expect_base, capabilities=capabilities, free_reroll=free_reroll
            )

        nm = _validate_name(name)
        self._validate_by_kind(kind, payload)

        p = self._dir_for(kind) / f"{nm}.json"
        old_data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        base_ver = _canonical_ver(old_data) if p.exists() else "none"
        new_ver = _canonical_ver(payload)

        if not dry_run:
            if not expect_base:
                raise KitError(STRATEGY_CONFLICT, "expect_base is required when dry_run=False", f"Pass expect_base='{base_ver}'.")
            if expect_base != base_ver:
                raise KitError(
                    STRATEGY_CONFLICT,
                    f"Extension version mismatch: expected {expect_base}, actual {base_ver}",
                    "Run upsert with dry_run=True to inspect latest base_version.",
                )

        if dry_run:
            return {"applied": False, "kind": kind, "name": nm, "base_version": base_ver, "new_version": new_ver}

        hist_dir = self.history_root / kind / nm
        hist_dir.mkdir(parents=True, exist_ok=True)
        _atomic_write(hist_dir / f"{time.time_ns()}_{secrets.token_hex(2)}.json", old_data)
        hist_files = sorted(hist_dir.glob("*.json"))
        for stale in hist_files[:-HISTORY_LIMIT]:
            stale.unlink(missing_ok=True)

        _atomic_write(p, payload)
        return {"applied": True, "kind": kind, "name": nm, "base_version": base_ver, "new_version": new_ver}

    def delete_extension(self, kind: str, name: str) -> Dict[str, Any]:
        if kind == "strategy":
            raise KitError(STRATEGY_INVALID, "Use rollback_strategy to revert strategy overrides", "Built-in strategies are read-only.")
        nm = _validate_name(name)
        p = self._dir_for(kind) / f"{nm}.json"
        if not p.exists():
            return {"deleted": False, "kind": kind, "name": nm}
        old_data = json.loads(p.read_text(encoding="utf-8"))
        hist_dir = self.history_root / kind / nm
        hist_dir.mkdir(parents=True, exist_ok=True)
        _atomic_write(hist_dir / f"{time.time_ns()}_{secrets.token_hex(2)}.json", old_data)
        p.unlink()
        return {"deleted": True, "kind": kind, "name": nm}

    def rollback_extension(
        self,
        kind: str,
        name: str,
        *,
        steps: int = 1,
        capabilities: Optional[Dict[str, Any]] = None,
        free_reroll: bool = False,
    ) -> Dict[str, Any]:
        if kind == "strategy":
            return self.strategies.rollback(name, steps=steps, capabilities=capabilities, free_reroll=free_reroll)
        nm = _validate_name(name)
        hist_dir = self.history_root / kind / nm
        hist_files = sorted(hist_dir.glob("*.json")) if hist_dir.exists() else []
        if not hist_files or steps < 1 or steps > len(hist_files):
            raise KitError(STRATEGY_INVALID, f"Cannot rollback {steps} step(s); history depth={len(hist_files)}")
        chosen = hist_files[-steps]
        restored = json.loads(chosen.read_text(encoding="utf-8"))
        if restored:
            self._validate_by_kind(kind, restored)
        p = self._dir_for(kind) / f"{nm}.json"
        if restored:
            _atomic_write(p, restored)
        else:
            p.unlink(missing_ok=True)
        for f in hist_files[-steps:]:
            f.unlink(missing_ok=True)
        return {"rolled_back_steps": steps, "kind": kind, "name": nm, "new_version": _canonical_ver(restored) if restored else "none"}

    def validate_extension(self, kind: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Validate a payload without touching disk (lets AI iterate on drafts cheaply)."""
        if kind == "strategy":
            validate_strategy_schema(payload)
        else:
            self._dir_for(kind)
            self._validate_by_kind(kind, payload)
        return {"valid": True, "kind": kind, "version": _canonical_ver(payload)}

    def load_macro(self, name: str) -> Dict[str, Any]:
        got = self.get_extension("macro", name)
        if not got["exists"]:
            raise KitError(STRATEGY_INVALID, f"Macro `{name}` not found", "Use manage_extensions(action='list', kind='macro').")
        validate_macro_extension(got["payload"])
        return got["payload"]

    def load_active_behaviors(self) -> List[Dict[str, Any]]:
        """Load all enabled, validated behavior extensions sorted by descending priority."""
        d = self._dir_for("behavior")
        if not d.exists():
            return []
        loaded: List[Dict[str, Any]] = []
        for p in sorted(d.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                validate_behavior_extension(data)
                if data.get("enabled", True):
                    data.setdefault("priority", 0)
                    loaded.append(data)
            except Exception as exc:
                logger.warning("Skipping invalid behavior extension %s: %s", p.name, exc)
        loaded.sort(key=lambda x: x["priority"], reverse=True)
        return loaded

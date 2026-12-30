"""Strategy composition (base ⊕ built-in & extension patches ⊕ overrides), validation, optimistic locking, and rollback."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import re
import secrets
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ..errors import STRATEGY_CONFLICT, STRATEGY_INVALID, KitError
from ..paths import get_assets_root
from .safe_eval import validate_condition

logger = logging.getLogger("brotato_kit.strategy")

HISTORY_LIMIT = 10
_CHAR_ID_RE = re.compile(r"^[a-z0-9_]{1,64}$")

THREAT_BOUNDS: Dict[str, Tuple[float, float]] = {
    "aggression": (0.0, 1.0),
    "greed": (0.0, 1.0),
    "tree_priority": (0.0, 1.0),
    "kite_radius": (80.0, 600.0),
    "small_mob_ignore": (0.0, 1.0),
    "mat_major_threat_limit": (0.1, 50.0),
    "stationary_threat_limit": (0.1, 50.0),
}
THREAT_BOOL_KEYS = {"prefer_stationary", "prefer_perimeter"}


def validate_character_id(character_id: str) -> str:
    if not isinstance(character_id, str) or not _CHAR_ID_RE.fullmatch(character_id):
        raise KitError(
            STRATEGY_INVALID,
            f"Invalid character_id `{character_id}`",
            "character_id must match ^[a-z0-9_]{1,64}$ (e.g., character_streamer).",
        )
    return character_id


def validate_threat_patch(patch: Dict[str, Any]) -> Dict[str, Any]:
    allowed = set(THREAT_BOUNDS.keys()) | THREAT_BOOL_KEYS
    out: Dict[str, Any] = {}
    for k, v in patch.items():
        if k not in allowed:
            raise KitError(STRATEGY_INVALID, f"Unknown threat config key `{k}`", f"Allowed: {sorted(allowed)}")
        if k in THREAT_BOOL_KEYS:
            if not isinstance(v, bool):
                raise KitError(STRATEGY_INVALID, f"`{k}` must be a boolean")
            out[k] = v
        else:
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise KitError(STRATEGY_INVALID, f"`{k}` must be a number")
            lo, hi = THREAT_BOUNDS[k]
            fv = float(v)
            if not (lo <= fv <= hi):
                raise KitError(STRATEGY_INVALID, f"`{k}`={fv} out of bounds [{lo}, {hi}]")
            out[k] = fv
    return out


def deep_merge(base: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in patch.items():
        if v is None:
            out.pop(k, None)
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def merge_keep_tombstones(old_ov: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(old_ov)
    for k, v in patch.items():
        if v is None:
            out[k] = None
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge_keep_tombstones(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def canonical_version(strategy: Dict[str, Any]) -> str:
    raw = json.dumps(strategy, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]


def _walk_validate_conditions(obj: Any) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("cond", "condition") and isinstance(v, str):
                validate_condition(v)
            else:
                _walk_validate_conditions(v)
    elif isinstance(obj, list):
        for item in obj:
            _walk_validate_conditions(item)


def _validate_shop_budgets(economy: Any) -> None:
    if not isinstance(economy, dict) or "shop_budget_by_wave" not in economy:
        return
    bands = economy["shop_budget_by_wave"]
    if not isinstance(bands, dict):
        raise KitError(STRATEGY_INVALID, "shop_budget_by_wave must be an object")
    seen = []
    for band, budget in bands.items():
        match = re.fullmatch(r"W([1-9][0-9]*)-([1-9][0-9]*)", str(band))
        if not match or not isinstance(budget, dict):
            raise KitError(STRATEGY_INVALID, f"Invalid shop budget for {band}")
        lo, hi = map(int, match.groups())
        if hi < lo or any(lo <= end and hi >= start for start, end in seen):
            raise KitError(STRATEGY_INVALID, f"Reversed or overlapping shop budget for {band}")
        seen.append((lo, hi))
        for key, val in budget.items():
            if key == "weapons_first":
                if not isinstance(val, bool):
                    raise KitError(STRATEGY_INVALID, f"{band}.{key} must be boolean")
            elif key not in {"max_rerolls", "max_cost", "reserve", "min_item_tier"} or type(val) is not int or val < 0:
                raise KitError(STRATEGY_INVALID, f"Invalid shop budget {band}.{key}")
        if not 1 <= budget.get("min_item_tier", 2) <= 5:
            raise KitError(STRATEGY_INVALID, f"Invalid minimum item tier in {band}")


def validate_strategy_schema(strategy: Dict[str, Any]) -> None:
    if not isinstance(strategy, dict):
        raise KitError(STRATEGY_INVALID, "Strategy must be a JSON object")
    _walk_validate_conditions(strategy)
    _validate_shop_budgets(strategy.get("economy_rule"))

    cp = strategy.get("combat_policy_by_wave")
    if isinstance(cp, dict):
        for band, cfg in cp.items():
            if not isinstance(cfg, dict):
                continue
            for key, (lo, hi) in THREAT_BOUNDS.items():
                if key in cfg:
                    raw = cfg[key]
                    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                        raise KitError(STRATEGY_INVALID, f"{band}.{key} must be numeric, got {type(raw).__name__}")
                    val = float(raw)
                    if not (lo <= val <= hi):
                        raise KitError(STRATEGY_INVALID, f"{band}.{key}={val} out of bounds [{lo}, {hi}]")
            for bkey in THREAT_BOOL_KEYS:
                if bkey in cfg and not isinstance(cfg[bkey], bool):
                    raise KitError(STRATEGY_INVALID, f"{band}.{bkey} must be boolean")

    imap = strategy.get("item_priority_by_wave")
    if isinstance(imap, dict):
        if "global_ban" in imap and isinstance(imap["global_ban"], list):
            if not all(isinstance(x, str) for x in imap["global_ban"]):
                raise KitError(STRATEGY_INVALID, "item_priority_by_wave.global_ban must contain strings only")
        for bname, band in imap.items():
            if isinstance(band, dict):
                for lkey in ("S_plus_must_buy", "S_must_buy", "A_strong"):
                    if lkey in band and isinstance(band[lkey], list):
                        if not all(isinstance(x, str) for x in band[lkey]):
                            raise KitError(STRATEGY_INVALID, f"{bname}.{lkey} must contain strings only")


def _patch_when_matches(when: Dict[str, Any], capabilities: Dict[str, Any], *, free_reroll: bool = False) -> bool:
    if not when:
        return True
    if "min_max_weapons" in when and int(capabilities.get("max_weapons", 6)) < int(when["min_max_weapons"]):
        return False
    if "dlc" in when and str(when["dlc"]) not in (capabilities.get("dlc_ids") or []):
        return False
    if "free_reroll" in when and bool(free_reroll) != bool(when["free_reroll"]):
        return False
    return True


def _dict_diff(old: Dict[str, Any], new: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    diff: Dict[str, Any] = {}
    for k in sorted(set(old.keys()) | set(new.keys())):
        path = f"{prefix}.{k}" if prefix else k
        if k not in old:
            diff[path] = {"before": None, "after": new[k]}
        elif k not in new:
            diff[path] = {"before": old[k], "after": None}
        elif isinstance(old[k], dict) and isinstance(new[k], dict):
            diff.update(_dict_diff(old[k], new[k], path))
        elif old[k] != new[k]:
            diff[path] = {"before": old[k], "after": new[k]}
    return diff


def _atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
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


class StrategyStore:
    """Read-only built-in strategies + atomic writable overrides under state_dir (single `_compose` path)."""

    def __init__(self, state_dir: Path, assets_root: Optional[Path] = None) -> None:
        self.state_dir = state_dir
        self.assets_root = assets_root or get_assets_root()
        self.base_dir = self.assets_root / "strategies" / "base"
        self.patches_dir = self.assets_root / "strategies" / "patches"
        self.profiles_path = self.assets_root / "strategies" / "_profiles.json"
        self.overrides_dir = self.state_dir / "strategies" / "overrides"
        self.history_dir = self.overrides_dir / ".history"

    def load_profiles(self) -> Dict[str, Dict[str, Any]]:
        profiles: Dict[str, Dict[str, Any]] = {}
        if self.profiles_path.exists():
            data = json.loads(self.profiles_path.read_text(encoding="utf-8"))
            profiles.update(data.get("profiles", {}))
        ext_prof_dir = self.state_dir / "extensions" / "profiles"
        if ext_prof_dir.exists():
            for p in sorted(ext_prof_dir.glob("*.json")):
                try:
                    item = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(item, dict) and isinstance(item.get("archetype"), str):
                        profiles[p.stem] = item
                    else:
                        logger.warning("Skipping invalid profile extension %s: missing string archetype", p.name)
                except Exception as exc:
                    logger.warning("Skipping corrupted profile extension %s: %s", p.name, exc)
        return profiles

    def load_base(self, character_id: str) -> Dict[str, Any]:
        cid = validate_character_id(character_id)
        p = self.base_dir / f"{cid}.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return {"character_id": cid}

    def load_override(self, character_id: str) -> Dict[str, Any]:
        cid = validate_character_id(character_id)
        p = self.overrides_dir / f"{cid}.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return {}

    def _compose(
        self,
        cid: str,
        capabilities: Optional[Dict[str, Any]],
        free_reroll: bool,
        override: Optional[Dict[str, Any]],
        *,
        extra_patch: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Single source of truth for composing `base ⊕ builtin patches ⊕ extension patches ⊕ override`."""
        caps = capabilities or {"max_weapons": 6, "dlc_ids": []}
        eff = self.load_base(cid)

        # 1. Built-in patches
        if self.patches_dir.exists():
            for pp in sorted(self.patches_dir.glob("*.json")):
                pdata = json.loads(pp.read_text(encoding="utf-8"))
                if _patch_when_matches(pdata.get("when") or {}, caps, free_reroll=free_reroll):
                    eff = deep_merge(eff, pdata.get("set") or {})

        # 2. Extension patches (resilient: skip corrupted patch files with warning)
        ext_patches = self.state_dir / "extensions" / "patches"
        if ext_patches.exists():
            for pp in sorted(ext_patches.glob("*.json")):
                try:
                    pdata = json.loads(pp.read_text(encoding="utf-8"))
                    if _patch_when_matches(pdata.get("when") or {}, caps, free_reroll=free_reroll):
                        candidate = deep_merge(eff, pdata.get("set") or {})
                        validate_strategy_schema(candidate)
                        eff = candidate
                except Exception as exc:
                    logger.warning("Skipping invalid extension patch %s: %s", pp.name, exc)

        # 3. Optional dry-run candidate patch
        if extra_patch is not None:
            if _patch_when_matches(extra_patch.get("when") or {}, caps, free_reroll=free_reroll):
                eff = deep_merge(eff, extra_patch.get("set") or {})

        # 4. Character override
        if override:
            eff = deep_merge(eff, override)

        validate_strategy_schema(eff)
        return eff

    def resolve(
        self,
        character_id: str,
        *,
        capabilities: Optional[Dict[str, Any]] = None,
        free_reroll: bool = False,
    ) -> Tuple[Dict[str, Any], str]:
        cid = validate_character_id(character_id)
        eff = self._compose(cid, capabilities, free_reroll, self.load_override(cid))
        return eff, canonical_version(eff)

    def update(
        self,
        character_id: str,
        patch: Dict[str, Any],
        *,
        dry_run: bool = True,
        expect_base: Optional[str] = None,
        capabilities: Optional[Dict[str, Any]] = None,
        free_reroll: bool = False,
    ) -> Dict[str, Any]:
        cid = validate_character_id(character_id)
        if not isinstance(patch, dict):
            raise KitError(STRATEGY_INVALID, "patch must be a JSON object")

        current_eff, base_ver = self.resolve(cid, capabilities=capabilities, free_reroll=free_reroll)
        if not dry_run:
            if not expect_base:
                raise KitError(STRATEGY_CONFLICT, "expect_base is required when dry_run=False", f"Pass expect_base='{base_ver}'.")
            if expect_base != base_ver:
                raise KitError(
                    STRATEGY_CONFLICT,
                    f"Strategy version mismatch: expected {expect_base}, actual {base_ver}",
                    "Re-run update_strategy with dry_run=True to get latest base_version.",
                )

        old_ov = self.load_override(cid)
        merged_ov = merge_keep_tombstones(old_ov, patch)
        eff_check = self._compose(cid, capabilities, free_reroll, merged_ov)
        actual_ver = canonical_version(eff_check)
        diff = _dict_diff(current_eff, eff_check)

        if dry_run:
            return {"applied": False, "base_version": base_ver, "new_version": actual_ver, "diff": diff}

        self.overrides_dir.mkdir(parents=True, exist_ok=True)
        char_hist = self.history_dir / cid
        char_hist.mkdir(parents=True, exist_ok=True)

        _atomic_write_json(char_hist / f"{time.time_ns()}_{secrets.token_hex(2)}.json", old_ov)
        hist_files = sorted(char_hist.glob("*.json"))
        for stale in hist_files[:-HISTORY_LIMIT]:
            stale.unlink(missing_ok=True)

        _atomic_write_json(self.overrides_dir / f"{cid}.json", merged_ov)
        return {"applied": True, "base_version": base_ver, "new_version": actual_ver, "diff": diff}

    def rollback(
        self,
        character_id: str,
        *,
        steps: int = 1,
        capabilities: Optional[Dict[str, Any]] = None,
        free_reroll: bool = False,
    ) -> Dict[str, Any]:
        cid = validate_character_id(character_id)
        char_hist = self.history_dir / cid
        hist_files = sorted(char_hist.glob("*.json")) if char_hist.exists() else []
        if not hist_files or steps < 1 or steps > len(hist_files):
            raise KitError(STRATEGY_INVALID, f"Cannot rollback {steps} step(s); history depth={len(hist_files)}")

        chosen = hist_files[-steps]
        restored = json.loads(chosen.read_text(encoding="utf-8"))
        # Validate via single `_compose` BEFORE writing to disk
        self._compose(cid, capabilities, free_reroll, restored)

        _atomic_write_json(self.overrides_dir / f"{cid}.json", restored)
        for f in hist_files[-steps:]:
            f.unlink(missing_ok=True)

        _, new_ver = self.resolve(cid, capabilities=capabilities, free_reroll=free_reroll)
        return {"rolled_back_steps": steps, "new_version": new_ver}

"""Refactored pure-stdlib Brotato autonomous runner engine with full shop/upgrade/box decisions, lease renewal, and watchdog."""

from __future__ import annotations

import json
import logging
import os
import random
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..errors import E_INVALID_STATE, GAME_UNREACHABLE, KitError
from ..extensions import ExtensionManager
from ..game_state import condition_vars, death_report, player_snapshot, reroll_price, upgrade_options
from ..plugins import GROUP_RUNNER_HOOKS, apply_death_hooks, apply_shop_hooks, load_plugins
from ..protocol import AgentBridgeClient
from .job_manager import HEARTBEAT_INTERVAL_SEC, JobManager, atomic_write_json
from .progress import ProgressStore
from .safe_eval import eval_condition
from .strategy import StrategyStore
from .telemetry import TelemetryStore

logger = logging.getLogger("brotato_kit.runner")

WATCHDOG_STUCK_SEC = 20.0
WATCHDOG_MAX_RETRIES = 3

# Older profiles use shorthand for a few compound names. Only expand on
# the profile side, never by substring matching a shop offer.
PROFILE_WEAPON_ALIASES = {
    "shotgun": "double_barrel_shotgun", "laser": "laser_gun", "sniper": "sniper_gun",
    "dagger": "thief_dagger", "axe": "ghost_axe",
}


def get_wave_band(wave: int, bands: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    for k, v in bands.items():
        if not k.startswith("W") or "-" not in k:
            continue
        try:
            lo, hi = [int(x) for x in k[1:].split("-", 1)]
            if lo <= wave <= hi:
                return k, v
        except Exception:
            continue
    return "", {}


def weapon_family(name: str) -> str:
    """Keep compound names intact. IDs use a one-based tier suffix."""
    raw = name.lower().removeprefix("weapon_")
    stem, _, tier = raw.rpartition("_")
    return stem if stem and tier.isdecimal() else raw


def weapon_capacity(player: dict, capabilities: dict, char_id: str) -> int:
    limit = player.get("max_weapons")
    if isinstance(limit, int) and not isinstance(limit, bool) and limit >= 0:
        return limit
    # Old bridges only advertise the global default at the main menu.
    default = int(capabilities.get("max_weapons", 6))
    if default == 6:
        return {"character_multitasker": 12, "character_one_arm": 1}.get(char_id, default)
    return default


class DecisionEngine:
    """Deterministic decision core testable via Golden Replay without launching Brotato."""

    def __init__(
        self,
        strategy_store: StrategyStore,
        *,
        capabilities: Optional[Dict[str, Any]] = None,
        free_reroll: bool = False,
        rng: Optional[random.Random] = None,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self.store = strategy_store
        self.ext_mgr = ExtensionManager(strategy_store.state_dir)
        self.profiles = strategy_store.load_profiles()
        self.capabilities = capabilities or {"max_weapons": 6, "dlc_ids": []}
        self.free_reroll = free_reroll
        self.rng = rng or random.Random(42)
        self.clock = clock or time.monotonic
        self.runner_hooks: List[Any] = []  # opt-in code plugins (see plugins.py); empty => deterministic core
        self._reroll_counts: Dict[int, int] = {}
        self._upgrade_rerolled: set[int] = set()

    def get_profile(self, char_id: str) -> Dict[str, Any]:
        return self.profiles.get(
            char_id,
            {
                "archetype": "ranged",
                "start_weapons": ["weapon_smg_1", "weapon_double_barrel_shotgun_1", "weapon_slingshot_1"],
                "shop_weapons": ["smg", "shotgun", "revolver", "slingshot", "shredder", "minigun"],
            },
        )

    def resolve_strategy(self, char_id: str) -> Tuple[Dict[str, Any], str]:
        return self.store.resolve(char_id, capabilities=self.capabilities, free_reroll=self.free_reroll)

    def _apply_combat_hooks(
        self, pol: Dict[str, Any], wave: int, stats: Dict[str, Any], player: Dict[str, Any]
    ) -> Dict[str, Any]:
        for beh in self.ext_mgr.load_active_behaviors():
            for rule in (beh.get("hooks") or {}).get("combat_policy", []):
                if eval_condition(str(rule.get("when", "always")), wave=wave, stats=stats,
                                  items=player.get("items"), extra_vars=condition_vars(player)):
                    pol.update(rule.get("set") or {})
        return pol

    def compute_combat_policy(
        self, char_id: str, wave: int, stats: Dict[str, Any], *, player: Optional[Dict[str, Any]] = None,
        strategy: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        strat = strategy if strategy is not None else self.resolve_strategy(char_id)[0]
        if strat and isinstance(strat.get("combat_policy_by_wave"), dict):
            cp_map = strat["combat_policy_by_wave"]
            _, band = get_wave_band(wave, cp_map)
            if isinstance(band, dict) and band:
                pol = {
                    "aggression": float(band.get("aggression", 0.35)),
                    "kite_radius": float(band.get("kite_radius", 280.0)),
                    "greed": float(band.get("greed", 0.40)),
                    "tree_priority": float(band.get("tree_priority", 0.20)),
                    "prefer_stationary": bool(band.get("prefer_stationary", False)),
                    "small_mob_ignore": float(band.get("small_mob_ignore", 0.70)),
                    "mat_major_threat_limit": float(band.get("mat_major_threat_limit", 4.5)),
                    "stationary_threat_limit": float(band.get("stationary_threat_limit", 3.2)),
                    "prefer_perimeter": bool(band.get("prefer_perimeter", False)),
                }
                hp_ov = cp_map.get("high_pressure_override", {})
                if isinstance(hp_ov, dict) and wave in hp_ov.get("waves", []):
                    for k in (
                        "kite_radius", "greed", "tree_priority", "aggression", "prefer_stationary",
                        "small_mob_ignore", "mat_major_threat_limit", "stationary_threat_limit", "prefer_perimeter",
                    ):
                        if k in hp_ov:
                            pol[k] = hp_ov[k]
                return self._apply_combat_hooks(pol, wave, stats, player or {})

        profile = self.get_profile(char_id)
        arch = profile["archetype"]
        hp = float(stats.get("stat_max_hp", 20))
        high_pressure = wave in {9, 11, 12, 14, 15, 17, 18, 19, 20}

        if profile.get("prefer_stationary") or arch == "soldier":
            pol = {
                "prefer_stationary": True,
                "aggression": 0.35,
                "kite_radius": 270.0 if high_pressure else 245.0,
                "greed": 0.20 if high_pressure else 0.35,
                "tree_priority": 0.10,
            }
        elif arch == "bull":
            pol = {
                "prefer_stationary": False,
                "aggression": 0.55 if high_pressure else 0.78,
                "kite_radius": 200.0 if high_pressure else 135.0,
                "greed": 0.25 if high_pressure else 0.55,
                "tree_priority": 0.10 if high_pressure else 0.25,
            }
        elif arch == "pacifist":
            pol = {
                "prefer_stationary": False,
                "aggression": 0.0,
                "kite_radius": 205.0 if wave <= 3 else (245.0 if high_pressure else 225.0),
                "greed": 0.0 if wave <= 4 else 0.08,
                "tree_priority": 0.0,
            }
        else:
            tree_p = float(profile.get("tree_priority", 0.10 if high_pressure else 0.35))
            low_hp_crisis = (wave >= 5 and hp < 30) or (wave >= 10 and hp < 50)
            if high_pressure or low_hp_crisis:
                pol = {
                    "prefer_stationary": False,
                    "aggression": 0.35 if arch in ("melee", "hybrid") else 0.25,
                    "kite_radius": 310.0 if arch in ("melee", "hybrid") else 350.0,
                    "greed": 0.20,
                    "tree_priority": min(tree_p, 0.10),
                }
            elif arch == "melee":
                pol = {"prefer_stationary": False, "aggression": 0.70, "kite_radius": 195.0, "greed": 0.60, "tree_priority": tree_p}
            elif arch == "engineering":
                pol = {"prefer_stationary": False, "aggression": 0.30, "kite_radius": 320.0, "greed": 0.50, "tree_priority": tree_p}
            else:
                pol = {"prefer_stationary": False, "aggression": 0.40, "kite_radius": 300.0, "greed": 0.55, "tree_priority": tree_p}
        return self._apply_combat_hooks(pol, wave, stats, player or {})

    def item_priority_tier(
        self,
        item_id: str,
        char_id: str,
        wave: int,
        stats: Dict[str, Any],
        *,
        items: Optional[Dict[str, int]] = None,
        tags: Optional[Dict[str, int]] = None,
        strategy: Optional[Dict[str, Any]] = None,
    ) -> int:
        iid = item_id.lower()
        strat = strategy if strategy is not None else self.resolve_strategy(char_id)[0]
        if strat and isinstance(strat.get("item_priority_by_wave"), dict):
            imap = strat["item_priority_by_wave"]
            if iid in {x.lower() for x in imap.get("global_ban", [])}:
                return 0
            _, band = get_wave_band(wave, imap)
            if isinstance(band, dict) and band:
                if iid in {x.lower() for x in band.get("S_plus_must_buy", [])}:
                    return 4
                if iid in {x.lower() for x in band.get("S_must_buy", [])}:
                    return 3
                if iid in {x.lower() for x in band.get("A_strong", [])}:
                    return 2
                for cond_entry in band.get("B_conditional", []):
                    if isinstance(cond_entry, dict) and str(cond_entry.get("id", "")).lower() == iid:
                        ok = eval_condition(str(cond_entry.get("cond", "always")), wave=wave, stats=stats, items=items, tags=tags)
                        return int(cond_entry.get("tier", 1)) if ok else 0
                return 0
        logger.debug("Using generic fallback scoring for %s on %s", iid, char_id)
        return 1

    def should_take_item(
        self,
        item_id: str,
        char_id: str,
        stats: Dict[str, Any],
        wave: int = 1,
        *,
        items: Optional[Dict[str, int]] = None,
    ) -> bool:
        return self.item_priority_tier(item_id, char_id, wave, stats, items=items) > 0

    def decide_item_box(self, state: Dict[str, Any], char_id: str, wave: int) -> Dict[str, Any]:
        """Decide `take` vs `recycle` for current item_box using strategy tiers + AI behavior extensions."""
        box = state.get("item_box") or {}
        iid = str(box.get("id") or box.get("item_id") or "").lower()
        player = player_snapshot(state)
        stats = player.get("stats") or {}
        items_map = player["items"]
        for beh in self.ext_mgr.load_active_behaviors():
            for rule in (beh.get("hooks") or {}).get("item_box_override", []):
                if iid in {x.lower() for x in rule.get("item_ids", [])} and eval_condition(
                    str(rule.get("when", "always")), wave=wave, stats=stats, items=items_map, extra_vars=condition_vars(player)
                ):
                    return {"action": str(rule["action"])}
        if iid and not self.should_take_item(iid, char_id, stats, wave, items=items_map):
            return {"action": "recycle"}
        return {"action": "take"}

    def decide_upgrade(self, state: Dict[str, Any], char_id: str, wave: int) -> Dict[str, Any]:
        """Score upgrade options against strategy wave order + targets and return best index (0..3)."""
        opts = upgrade_options(state)
        if not opts:
            raise KitError(E_INVALID_STATE, "No upgrade cards available", "Refresh get_state before choosing.")
        strat, _ = self.resolve_strategy(char_id)
        player = player_snapshot(state)
        stats = player.get("stats") or {}
        items_map = player["items"]
        up_map = strat.get("upgrade_stat_priority_by_wave") or {}
        _, band = get_wave_band(wave, up_map) if isinstance(up_map, dict) else ("", {})
        order = band.get("order") or []
        targets = band.get("targets") or {}
        behaviors = self.ext_mgr.load_active_behaviors()

        best_idx = 0
        best_score = float("-inf")
        for idx, opt in enumerate(opts):
            uid = str(opt.get("id", "")).lower()
            tier = int(opt.get("tier", 1))
            score = 1.0
            for rank, sk in enumerate(order):
                short = sk.replace("stat_", "")
                if f"upgrade_{short}" in uid or (sk == "stat_percent_damage" and uid.startswith("upgrade_damage")):
                    base_w = max(2.0, 6.5 - rank * 0.75)
                    cur_v = float(stats.get(sk, 0))
                    tgt_v = float(targets.get(sk, 0))
                    if tgt_v > 0 and cur_v < tgt_v:
                        base_w += 2.2 * min(1.0, (tgt_v - cur_v) / max(1.0, tgt_v))
                    score = base_w * (1.0 + 0.45 * (tier - 1))
                    break
            else:
                score = 0.5 * (1.0 + 0.45 * (tier - 1))
            for beh in behaviors:
                for rule in (beh.get("hooks") or {}).get("upgrade_bonus", []):
                    short_r = str(rule.get("stat", "")).replace("stat_", "")
                    if f"upgrade_{short_r}" in uid and eval_condition(
                        str(rule.get("when", "always")), wave=wave, stats=stats, items=items_map, extra_vars=condition_vars(player)
                    ):
                        score += float(rule.get("bonus_score", 0.0))
            if score > best_score:
                best_score = score
                best_idx = int(opt.get("index", idx))
        # A fully off-build panel (e.g. ranged stats for a Knight) is worth
        # one cheap refresh. All levels after a wave share the game's price.
        panel = state.get("upgrades")
        price = panel.get("reroll_price") if isinstance(panel, dict) else None
        ceiling = band.get("off_build_reroll_max_cost")
        if (best_score < 2.0 and order and wave not in self._upgrade_rerolled
                and type(price) is int and type(ceiling) is int and 0 <= price <= ceiling
                and player.get("gold", 0) >= price * 3):
            self._upgrade_rerolled.add(wave)
            return {"action": "reroll"}
        return {"action": "choose", "index": best_idx}

    def decide_shop(self, state: Dict[str, Any], char_id: str, wave: int, *,
                    strategy: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Decide shop actions (buy high-priority items / matching weapons, then next_wave)."""
        player = player_snapshot(state)
        gold = int(player.get("gold", 0))
        stats = player.get("stats") or {}
        items_map = player["items"]
        weapons = player.get("weapons") or []
        shop = state.get("shop") or {}
        slots = shop.get("slots") or []
        profile = self.get_profile(char_id)
        families = {weapon_family(w) for w in profile.get("shop_weapons", [])}
        families.update(PROFILE_WEAPON_ALIASES[k] for k in PROFILE_WEAPON_ALIASES.keys() & families)
        max_weapons = weapon_capacity(player, self.capabilities, char_id)
        strat = strategy if strategy is not None else self.resolve_strategy(char_id)[0]
        economy = strat.get("economy_rule") or {}
        budgets = economy.get("shop_budget_by_wave") if isinstance(economy, dict) else None
        _, budget = get_wave_band(wave, budgets or {})
        inventory = Counter(str(w.get("id", "") if isinstance(w, dict) else w).lower() for w in weapons)
        behaviors = self.ext_mgr.load_active_behaviors()

        actions: List[Dict[str, Any]] = []
        weapon_space = max_weapons - len(weapons)
        scored_slots: List[Tuple[int, int, int, str]] = []
        for idx, sl in enumerate(slots):
            if sl.get("bought") or sl.get("empty") or sl.get("can_buy") is False or sl.get("can_afford") is False:
                continue
            if sl.get("price") is None:
                continue
            price = int(sl["price"])
            iid = str(sl.get("item_id") or sl.get("id") or "").lower()
            if not iid or price < 0 or price > gold:
                continue
            slot = int(sl.get("slot", idx))
            if sl.get("type") == "weapon" or iid.startswith("weapon_"):
                if weapon_family(iid) not in families:
                    continue
                # A full inventory can still accept a matching tier. Reserve each
                # original copy at most once. Never infer a merge from a name alone.
                if weapon_space < 0 or (weapon_space == 0 and (
                    not inventory[iid] or sl.get("can_buy") is not True
                    or iid.rpartition("_")[2] not in {"1", "2", "3"}
                    or sl.get("can_combine") is False
                )):
                    continue
                priority = 5 if weapon_space > 0 and budget.get("weapons_first") else 3
                scored_slots.append((priority, -price, slot, iid))
            else:
                tier = self.item_priority_tier(iid, char_id, wave, stats, items=items_map, strategy=strat)
                for beh in behaviors:
                    for rule in (beh.get("hooks") or {}).get("shop_item_bonus", []):
                        if iid in {x.lower() for x in rule.get("item_ids", [])} and eval_condition(
                            str(rule.get("when", "always")), wave=wave, stats=stats, items=items_map, extra_vars=condition_vars(player)
                        ):
                            tier += int(rule.get("bonus_tier", 0))
                if tier >= (budget.get("min_item_tier", 2) if weapon_space > 0 else 2):
                    scored_slots.append((tier, -price, slot, ""))

        scored_slots.sort(reverse=True)
        for _, neg_price, slot_idx, weapon in scored_slots:
            price = -neg_price
            merge = bool(weapon) and len(weapons) == max_weapons and inventory[weapon] > 0
            if gold >= price and (not weapon or weapon_space > 0 or merge):
                actions.append({"action": "buy", "slot": slot_idx})
                gold -= price
                if merge:
                    inventory[weapon] -= 1
                elif weapon:
                    weapon_space -= 1

        bought = {a["slot"] for a in actions}
        actions.extend(self._shop_lock_actions(slots, behaviors, wave, stats, player, bought, gold))
        reroll = self._shop_reroll_action(shop, behaviors, wave, stats, player, gold)
        if budget and not reroll and not any((b.get("hooks") or {}).get("shop_reroll_rule") for b in behaviors):
            cost = reroll_price(shop)
            used = self._reroll_counts.get(wave, 0)
            if (cost is not None and 0 <= cost <= budget.get("max_cost", 0)
                    and used < budget.get("max_rerolls", 0) and gold - cost >= budget.get("reserve", 0)):
                self._reroll_counts[wave] = used + 1
                reroll = {"action": "reroll"}
        actions.append(reroll or {"action": "next_wave"})
        if self.runner_hooks:
            actions = apply_shop_hooks(self.runner_hooks, state, actions, {"char_id": char_id, "wave": wave})
        return actions

    def _shop_lock_actions(self, slots, behaviors, wave, stats, player, bought, gold_left) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        handled = set(bought)
        xv = condition_vars(player, gold_left)
        for beh in behaviors:
            for rule in (beh.get("hooks") or {}).get("shop_lock_rule", []):
                ids = {x.lower() for x in rule.get("item_ids", [])}
                if not eval_condition(str(rule.get("when", "always")), wave=wave, stats=stats, items=player["items"], extra_vars=xv):
                    continue
                for idx, sl in enumerate(slots):
                    iid = str(sl.get("item_id") or sl.get("id") or "").lower()
                    slot = int(sl.get("slot", idx))
                    if iid in ids and not sl.get("empty") and not sl.get("bought") and not sl.get("locked") and slot not in handled:
                        handled.add(slot)
                        out.append({"action": "lock", "slot": slot})
        return out

    def _shop_reroll_action(self, shop, behaviors, wave, stats, player, gold_left) -> Optional[Dict[str, Any]]:
        cost = reroll_price(shop)
        if cost is None or cost < 0:
            return None
        used = self._reroll_counts.get(wave, 0)
        xv = condition_vars(player, gold_left)
        for beh in behaviors:
            for rule in (beh.get("hooks") or {}).get("shop_reroll_rule", []):
                if used >= int(rule.get("max_rerolls", 1)):
                    continue
                if gold_left - cost < int(rule.get("min_gold_after", 0)):
                    continue
                if eval_condition(str(rule.get("when", "always")), wave=wave, stats=stats, items=player["items"], extra_vars=xv):
                    self._reroll_counts[wave] = used + 1
                    return {"action": "reroll"}
        return None

    def diagnose_death(self, report: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Run death_diagnosis behavior hooks and return matched tags and advice."""
        wave = int(report.get("wave_reached", 0) or 0)
        stats = report.get("stats_at_death") or {}
        items = report.get("items") if isinstance(report.get("items"), dict) else None
        out: List[Dict[str, Any]] = []
        for beh in self.ext_mgr.load_active_behaviors():
            for rule in (beh.get("hooks") or {}).get("death_diagnosis", []):
                if eval_condition(str(rule.get("when", "always")), wave=wave, stats=stats, items=items, extra_vars=condition_vars(report)):
                    out.append({"tag": rule["tag"], "advice": rule.get("advice", "")})
        return out


class AutonomousRunner:
    """Long-running job executor with lease renewal (2s), real decisions, auto-start, Watchdog, and reconnect."""

    def __init__(
        self,
        *,
        job_id: str,
        state_dir: Path,
        client: AgentBridgeClient,
        params: Dict[str, Any],
    ) -> None:
        self.job_id = job_id
        self.state_dir = state_dir
        self.client = client
        self.params = params
        self.jobs = JobManager(state_dir)
        self.strategy_store = StrategyStore(state_dir)
        self.telemetry = TelemetryStore(state_dir)
        self.progress_store = ProgressStore(state_dir)
        self._last_heartbeat = 0.0
        self._stuck_phase = ""
        self._stuck_since = time.monotonic()
        self._watchdog_strikes = 0
        self._reward_sent = None
        self._reward_recheck = 0.0

    def _update_job_state(self, **updates: Any) -> None:
        p = self.jobs.job_path(self.job_id)
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schema": 1, "job_id": self.job_id}
        data.update(updates)
        data["pid"] = os.getpid()
        data["heartbeat_at"] = datetime.now(timezone.utc).isoformat()
        atomic_write_json(p, data)
        self.jobs.refresh_lock(self.job_id, os.getpid())

    def _heartbeat_and_renew_if_due(self, progress: Dict[str, Any], strat_ver: str) -> None:
        now = time.monotonic()
        if now - self._last_heartbeat >= HEARTBEAT_INTERVAL_SEC:
            self._last_heartbeat = now
            self._update_job_state(status="running", progress=progress, strategy_version=strat_ver)
            # Renew Mod control lease every 2s so long combat waves never lose control (P0-6)
            try:
                if self.client._lease_id:
                    self.client._raw_request("renew_control", {"ttl_ms": 10000}, lease=self.client._lease_id)
                else:
                    self.client.acquire_control(ttl_ms=10000)
            except KitError as exc:
                if exc.code == GAME_UNREACHABLE:
                    logger.warning("Lease renewal lost connection; main loop will reconnect: %s", exc)
                    return
                try:
                    self.client.acquire_control(ttl_ms=10000)
                except KitError as exc2:
                    if exc2.code == GAME_UNREACHABLE:
                        logger.warning("Lease re-acquire lost connection; main loop will reconnect: %s", exc2)
                        return
                    raise

    def _should_stop(self) -> bool:
        return self.jobs.stop_file(self.job_id).exists()

    def _submit_reward(self, state: dict, action: dict) -> None:
        # Godot may export the previous cards while the next reward animates in.
        # Always decide from a fresh snapshot, never retry an index blindly.
        signature = (state.get("phase"), state.get("upgrades"), state.get("item_box"),
                     (state.get("player") or {}).get("wave"))
        if signature == self._reward_sent and time.monotonic() < self._reward_recheck:
            time.sleep(0.1)
            return
        try:
            self.client.write("decide_wave_reward", action)
        except KitError as exc:
            if exc.code != E_INVALID_STATE or exc.message not in {
                "upgrade_button_unavailable", "item_box_take_button_unavailable",
                "item_box_recycle_button_unavailable", "not_in_upgrade", "not_in_item_box",
                "upgrade_reroll_unavailable",
            }:
                raise
            # A disabled button emits no signal. The phase watchdog bounds this wait.
            time.sleep(0.15)
            return
        self._reward_sent = signature
        self._reward_recheck = time.monotonic() + 0.8
        time.sleep(0.2)

    def _execute_shop(self, state: dict, actions: List[dict]) -> None:
        """A button signal acknowledges dispatch. Observe purchases before spending again."""
        current = state
        for action in actions:
            shop = current.get("shop") or {}
            if action.get("action") != "buy" or "gold" not in shop:
                self.client.write("shop_action", action)
                continue
            slot = action["slot"]
            offer = next((s for s in shop.get("slots", []) if s.get("slot") == slot), None)
            original = next((s for s in state["shop"]["slots"] if s.get("slot") == slot), None)
            if not offer or not original or offer.get("empty") or offer.get("id") != original.get("id"):
                continue
            if offer.get("can_buy") is False or offer.get("can_afford") is False:
                continue
            before = player_snapshot(current)
            self.client.write("shop_action", action)
            # Consecutive button presses during the shop animation can be ignored.
            # Do not replay a write on an ambiguous acknowledgement.
            time.sleep(0.18)
            for _ in range(8):
                observed = self.client.read("get_state")
                after = player_snapshot(observed)
                if observed.get("phase") != "shop" or before.get("wave") != after.get("wave"):
                    raise KitError(E_INVALID_STATE, "Shop changed while confirming a purchase")
                if any(before.get(k) != after.get(k) for k in ("gold", "weapons", "items")):
                    current = observed
                    break
                time.sleep(0.08)
            else:
                raise KitError(E_INVALID_STATE, f"Purchase not confirmed in slot {slot}", "Check inventory before resuming")

    def _watchdog_default_action(self, phase: str) -> None:
        """Execute phase-appropriate default action when stuck > 20s (P0-5)."""
        if phase == "shop":
            self.client.write("shop_action", {"action": "next_wave"})
        elif phase == "upgrade":
            # The upgrade panel may still be rendering its cards.
            cards = upgrade_options(self.client.read("get_state"))
            if cards:
                self.client.write("decide_wave_reward", {"action": "choose", "index": int(cards[0].get("index", 0))})
        elif phase == "item_box":
            self.client.write("decide_wave_reward", {"action": "take"})
        elif phase in ("game_over", "run_end"):
            self.client.write("run_control", {"action": "menu"})

    def run(self) -> int:
        # Verify parent-acquired lock (P0-7)
        self.jobs.verify_and_refresh_lock(self.job_id, os.getpid())
        try:
            self._update_job_state(status="running")
            handshake = self.client.connect(max_retries=3)
            caps = handshake.get("env_capabilities") or {"max_weapons": 6, "dlc_ids": []}
            self.client.acquire_control(ttl_ms=10000)
            engine = DecisionEngine(self.strategy_store, capabilities=caps)
            engine.runner_hooks = load_plugins(GROUP_RUNNER_HOOKS)

            max_waves = int(self.params.get("max_waves", 20))
            char_id = str(self.params.get("character_id", "character_streamer"))
            weapon_id = str(self.params.get("weapon_id", ""))
            danger = int(self.params.get("danger", 5))
            zone_id = str(self.params.get("zone_id", "zone_1"))
            active_strategy, strat_ver = engine.resolve_strategy(char_id)
            waves_completed = 0
            completed = set()
            outcome: Dict[str, Any] = {"run_won": None}

            while not self._should_stop() and waves_completed < max_waves:
                try:
                    st = self.client.read("get_state")
                except KitError as exc:
                    if exc.code == GAME_UNREACHABLE:
                        self.client.connect(max_retries=3, base_delay=0.5)
                        self.client.acquire_control(ttl_ms=10000)
                        continue
                    raise

                phase = str(st.get("phase", "unknown"))
                player = player_snapshot(st)
                wave = int(player.get("wave", 0))
                stats = player.get("stats") or {}
                prog = {"run": 1, "wave": wave, "hp": player.get("hp", 0), "gold": player.get("gold", 0)}
                self._heartbeat_and_renew_if_due(prog, strat_ver)

                if phase != "combat":
                    if phase != self._stuck_phase:
                        self._stuck_phase = phase
                        self._stuck_since = time.monotonic()
                        self._watchdog_strikes = 0
                    elif time.monotonic() - self._stuck_since > WATCHDOG_STUCK_SEC:
                        self._watchdog_strikes += 1
                        self._stuck_since = time.monotonic()
                        if self._watchdog_strikes >= WATCHDOG_MAX_RETRIES:
                            self._update_job_state(
                                status="failed",
                                error={"code": "E_INVALID_STATE", "message": f"Watchdog timeout stuck in phase={phase}"},
                            )
                            return 1
                        self._watchdog_default_action(phase)
                        continue
                else:
                    self._stuck_phase = "combat"
                    self._watchdog_strikes = 0

                if phase in ("menu", "main_menu"):
                    self.client.write(
                        "run_control",
                        {"action": "start", "character_id": char_id, "weapon_id": weapon_id, "danger": danger, "zone_id": zone_id},
                    )
                elif phase == "shop":
                    if wave in completed:
                        time.sleep(0.1)
                        continue
                    shop = st.get("shop") or {}
                    engine.free_reroll = reroll_price(shop) == 0
                    engine.capabilities = {**caps, "max_weapons": weapon_capacity(player, caps, char_id)}
                    # Hot-reload strategy safely between waves (keep previous on error)
                    try:
                        profiles = engine.store.load_profiles()
                        active_strategy, strat_ver = engine.resolve_strategy(char_id)
                        engine.profiles = profiles
                    except Exception as exc:
                        logger.warning("Strategy reload failed; keeping version %s: %s", strat_ver, exc)
                    pol = engine.compute_combat_policy(char_id, wave + 1, stats, player=player, strategy=active_strategy)
                    self.client.write("set_threat_config", pol)
                    shop_acts = engine.decide_shop(st, char_id, wave, strategy=active_strategy)
                    self._execute_shop(st, shop_acts)
                    if shop_acts and shop_acts[-1].get("action") == "reroll":
                        continue  # stay in shop; re-read state and decide again (bounded by max_rerolls)
                    if shop_acts and shop_acts[-1].get("action") == "next_wave":
                        completed.add(wave)
                        waves_completed = len(completed)
                    # Per-wave checkpoint (telemetry + progress)
                    if st.get("progress"):
                        self.progress_store.sync(st["progress"], [f"- Job `{self.job_id}` reached W{wave} ({char_id})"])
                elif phase == "item_box":
                    if (st.get("item_box") or {}).get("empty"):
                        time.sleep(0.15)
                        continue
                    dec = engine.decide_item_box(st, char_id, wave)
                    self._submit_reward(st, dec)
                elif phase == "upgrade":
                    if not upgrade_options(st):
                        time.sleep(0.15)
                        continue
                    dec = engine.decide_upgrade(st, char_id, wave)
                    self._submit_reward(st, dec)
                elif phase in ("game_over", "run_end"):
                    result = st.get("run_result") or {}
                    retry = bool(result.get("is_retry_wave_screen"))
                    reached = result.get("wave_reached", wave)
                    outcome = {"run_won": False if retry else result.get("run_won"),
                               "wave_reached": reached, "is_retry_wave_screen": retry}
                    if outcome["run_won"] is True and reached:
                        completed.add(reached)
                        waves_completed = len(completed)
                    if outcome["run_won"] is False:
                        report = death_report(st, char_id)
                        diag = engine.diagnose_death(report)
                        if diag:
                            report["diagnosis"] = diag
                        if engine.runner_hooks:
                            report = apply_death_hooks(engine.runner_hooks, report, {"job_id": self.job_id})
                        self.telemetry.record_death(report)
                    break
                elif phase == "combat":
                    time.sleep(0.2)
                else:
                    time.sleep(0.4)

            final_status = "stopped" if self._should_stop() else "completed"
            self._update_job_state(
                status=final_status, result={"waves_completed": waves_completed, "strategy_version": strat_ver, **outcome}
            )
            return 0
        except KitError as exc:
            self._update_job_state(status="failed", error=exc.to_dict())
            return 1
        except Exception as exc:
            self._update_job_state(status="failed", error={"code": "E_INTERNAL", "message": str(exc)})
            return 1
        finally:
            self.client.release_control()
            self.client.close()
            self.jobs.release_lock(self.job_id)

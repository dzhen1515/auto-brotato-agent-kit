"""Declarative, bounded multi-step macros (`kind="macro"`).

A macro is pure JSON data: an ordered list of steps drawn from a fixed op whitelist.
There is no code, no loops, no recursion (macros cannot call macros), and execution is capped
by `max_steps`. Conditions use the same whitelist-AST evaluator as behaviors.
Pure stdlib so it can run inside the Runner process as well as the MCP server.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional

from .errors import STRATEGY_INVALID, KitError
from .runner.safe_eval import eval_condition, validate_condition
from .runner.strategy import validate_threat_patch

MAX_MACRO_STEPS = 20
_SAVE_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")

# op -> (is_mutating, description). Read ops run offline against an engine + state snapshot.
MACRO_OPS: Dict[str, tuple] = {
    "get_state": (False, "Refresh state snapshot from the game (offline: keep provided state)."),
    "compute_combat_policy": (False, "Engine combat policy for next wave; args: {wave_offset?: int}."),
    "decide_shop": (False, "Engine shop plan (list of shop actions, incl. behavior hooks)."),
    "decide_upgrade": (False, "Engine level-up choice {action, index}."),
    "decide_item_box": (False, "Engine crate decision {action}."),
    "diagnose_death": (False, "Run death_diagnosis hooks on current state."),
    "note": (False, "Append a text note to the trace; args: {text: str}."),
    "set_threat_config": (True, "Write threat config; args = threat keys, or `from` a saved policy."),
    "shop_action": (True, "Write shop action(s); args {action, slot?, weapon_index?} or `from` a saved plan."),
    "decide_wave_reward": (True, "Write reward decision; args {action, index?} or `from` a saved decision."),
}
_SHOP_ACTIONS = {"buy", "lock", "unlock", "reroll", "combine", "recycle", "next_wave"}
_REWARD_ACTIONS = {"choose", "take", "recycle"}


def _validate_write_args(op: str, args: Dict[str, Any]) -> None:
    if op == "set_threat_config":
        validate_threat_patch(args)
    elif op == "shop_action":
        if args.get("action") not in _SHOP_ACTIONS:
            raise KitError(STRATEGY_INVALID, f"shop_action `action` must be one of {sorted(_SHOP_ACTIONS)}")
        for k in ("slot", "weapon_index"):
            v = args.get(k)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 64):
                raise KitError(STRATEGY_INVALID, f"shop_action `{k}` must be int in [0, 64]")
        extra = set(args) - {"action", "slot", "weapon_index"}
        if extra:
            raise KitError(STRATEGY_INVALID, f"Unknown shop_action arg(s): {sorted(extra)}")
    elif op == "decide_wave_reward":
        if args.get("action") not in _REWARD_ACTIONS:
            raise KitError(STRATEGY_INVALID, f"decide_wave_reward `action` must be one of {sorted(_REWARD_ACTIONS)}")
        idx = args.get("index")
        if idx is not None and (isinstance(idx, bool) or not isinstance(idx, int) or not 0 <= idx <= 3):
            raise KitError(STRATEGY_INVALID, "decide_wave_reward `index` must be int in [0, 3]")
        extra = set(args) - {"action", "index"}
        if extra:
            raise KitError(STRATEGY_INVALID, f"Unknown decide_wave_reward arg(s): {sorted(extra)}")


def validate_macro_extension(payload: Dict[str, Any]) -> None:
    if not isinstance(payload, dict):
        raise KitError(STRATEGY_INVALID, "Macro extension must be a JSON object")
    desc = payload.get("description", "")
    if not isinstance(desc, str) or len(desc) > 500:
        raise KitError(STRATEGY_INVALID, "Macro `description` must be a string <= 500 chars")
    ms = payload.get("max_steps", MAX_MACRO_STEPS)
    if isinstance(ms, bool) or not isinstance(ms, int) or not 1 <= ms <= MAX_MACRO_STEPS:
        raise KitError(STRATEGY_INVALID, f"Macro `max_steps` must be int in [1, {MAX_MACRO_STEPS}]")
    steps = payload.get("steps")
    if not isinstance(steps, list) or not steps or len(steps) > MAX_MACRO_STEPS:
        raise KitError(STRATEGY_INVALID, f"Macro requires 1..{MAX_MACRO_STEPS} `steps`")
    saved: set = set()
    for i, step in enumerate(steps):
        if not isinstance(step, dict):
            raise KitError(STRATEGY_INVALID, f"Macro step #{i} must be an object")
        extra = set(step) - {"op", "args", "when", "stop_if", "save_as", "from"}
        if extra:
            raise KitError(STRATEGY_INVALID, f"Macro step #{i} has unknown key(s): {sorted(extra)}")
        op = step.get("op")
        if op not in MACRO_OPS:
            raise KitError(STRATEGY_INVALID, f"Macro step #{i}: unknown op `{op}`", f"Allowed ops: {sorted(MACRO_OPS)}")
        for ck in ("when", "stop_if"):
            if ck in step:
                validate_condition(str(step[ck]))
        args = step.get("args", {})
        if not isinstance(args, dict):
            raise KitError(STRATEGY_INVALID, f"Macro step #{i}: `args` must be an object")
        if "save_as" in step:
            if not isinstance(step["save_as"], str) or not _SAVE_RE.fullmatch(step["save_as"]):
                raise KitError(STRATEGY_INVALID, f"Macro step #{i}: `save_as` must match {_SAVE_RE.pattern}")
            saved.add(step["save_as"])
        mutating = MACRO_OPS[op][0]
        if "from" in step:
            if not mutating:
                raise KitError(STRATEGY_INVALID, f"Macro step #{i}: `from` only valid on mutating ops")
            if step["from"] not in saved:
                raise KitError(STRATEGY_INVALID, f"Macro step #{i}: `from` references unknown/later save_as `{step['from']}`")
        elif mutating:
            _validate_write_args(op, args)
        if op == "note" and (not isinstance(args.get("text", ""), str) or len(args.get("text", "")) > 300):
            raise KitError(STRATEGY_INVALID, f"Macro step #{i}: note `text` must be a string <= 300 chars")
        if op == "compute_combat_policy":
            wo = args.get("wave_offset", 1)
            if isinstance(wo, bool) or not isinstance(wo, int) or not 0 <= wo <= 1:
                raise KitError(STRATEGY_INVALID, f"Macro step #{i}: `wave_offset` must be 0 or 1")


def _ctx_vars(state: Dict[str, Any]) -> Dict[str, Any]:
    player = state.get("player") or {}
    items = player.get("items") if isinstance(player.get("items"), dict) else {}
    return {
        "wave": int(player.get("wave", 0) or 0),
        "stats": player.get("stats") or {},
        "items": items,
        "extra": {
            "hp": float(player.get("hp", 0) or 0),
            "gold": float(player.get("gold", 0) or 0),
            "weapons_count": len(player.get("weapons") or []),
            "items_count": sum(int(v) for v in items.values()) if items else 0,
        },
    }


def _cond(expr: str, state: Dict[str, Any]) -> bool:
    c = _ctx_vars(state)
    return eval_condition(expr, wave=c["wave"], stats=c["stats"], extra_vars=c["extra"], items=c["items"])


class MacroRunner:
    """Executes a validated macro. When `write` is None (or execute=False) mutating steps are only planned."""

    def __init__(
        self,
        engine: Any,
        *,
        char_id: str,
        read_state: Optional[Callable[[], Dict[str, Any]]] = None,
        write: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
    ) -> None:
        self.engine = engine
        self.char_id = char_id
        self.read_state = read_state
        self.write = write

    def run(self, macro: Dict[str, Any], state: Optional[Dict[str, Any]] = None, *, execute: bool = False) -> Dict[str, Any]:
        validate_macro_extension(macro)
        if execute and self.write is None:
            raise KitError(STRATEGY_INVALID, "execute=True requires a live game writer")
        st: Dict[str, Any] = dict(state or {})
        budget = int(macro.get("max_steps", MAX_MACRO_STEPS))
        saved: Dict[str, Any] = {}
        trace: List[Dict[str, Any]] = []
        stopped = ""
        for i, step in enumerate(macro["steps"]):
            if len(trace) >= budget:
                stopped = "max_steps"
                break
            op = step["op"]
            if "when" in step and not _cond(str(step["when"]), st):
                trace.append({"step": i, "op": op, "skipped": True})
                continue
            out = self._exec(op, step, st, saved, execute)
            if op == "get_state" and isinstance(out, dict):
                st = out
            if "save_as" in step:
                saved[step["save_as"]] = out
            trace.append({"step": i, "op": op, "result": out})
            if "stop_if" in step and _cond(str(step["stop_if"]), st):
                stopped = f"stop_if@{i}"
                break
        return {"executed": execute, "steps_run": len(trace), "stopped": stopped or None, "trace": trace, "saved": saved}

    def _exec(self, op: str, step: Dict[str, Any], st: Dict[str, Any], saved: Dict[str, Any], execute: bool) -> Any:
        args = dict(step.get("args") or {})
        c = _ctx_vars(st)
        eng, cid = self.engine, self.char_id
        if op == "get_state":
            return self.read_state() if (execute and self.read_state) else st
        if op == "compute_combat_policy":
            return eng.compute_combat_policy(cid, c["wave"] + int(args.get("wave_offset", 1)), c["stats"])
        if op == "decide_shop":
            return eng.decide_shop(st, cid, c["wave"])
        if op == "decide_upgrade":
            return eng.decide_upgrade(st, cid, c["wave"])
        if op == "decide_item_box":
            return eng.decide_item_box(st, cid, c["wave"])
        if op == "diagnose_death":
            return eng.diagnose_death({"character_id": cid, "wave_reached": c["wave"], "stats_at_death": c["stats"]})
        if op == "note":
            return {"note": str(args.get("text", ""))}
        # mutating ops
        payloads: List[Dict[str, Any]]
        if "from" in step:
            src = saved.get(step["from"])
            payloads = [x for x in src if isinstance(x, dict)] if isinstance(src, list) else ([src] if isinstance(src, dict) else [])
        else:
            payloads = [args]
        if op == "set_threat_config":
            payloads = [validate_threat_patch(p) for p in payloads]
        else:
            for p in payloads:
                _validate_write_args(op, p)
        if not execute:
            return {"planned": [{"tool": op, "args": p} for p in payloads]}
        return {"written": [{"tool": op, "args": p, "response": self.write(op, p)} for p in payloads]}  # type: ignore[misc]

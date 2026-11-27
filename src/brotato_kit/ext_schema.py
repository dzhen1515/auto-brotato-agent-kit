"""Self-describing extension schema: lets any newly connected AI discover how to extend the kit.

Returned by `manage_extensions(action="schema")`. Everything here is derived from the live
validators' constants, so documentation can never drift from what is actually accepted.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from .extensions import BEHAVIOR_HOOKS, MAX_REROLLS_PER_WAVE, VALID_KINDS
from .macros import MACRO_OPS, MAX_MACRO_STEPS
from .runner.safe_eval import ALLOWED_FUNCS, ALLOWED_VARS, MAX_AST_DEPTH, MAX_AST_NODES, MAX_EXPR_LEN
from .runner.strategy import THREAT_BOOL_KEYS, THREAT_BOUNDS

SCHEMA_VERSION = 2

HOOK_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "combat_policy": {"when": "wave >= 11 and armor < 10", "set": {"kite_radius": 380.0, "greed": 0.15}},
    "shop_item_bonus": {"when": "wave <= 5", "item_ids": ["item_coupon"], "bonus_tier": 2},
    "upgrade_bonus": {"when": "max_hp < 30", "stat": "stat_max_hp", "bonus_score": 8.0},
    "item_box_override": {"when": "wave >= 10", "item_ids": ["item_fresh_meat"], "action": "take"},
    "shop_reroll_rule": {"when": "wave <= 8 and gold >= 60", "max_rerolls": 2, "min_gold_after": 20},
    "shop_lock_rule": {"when": "gold < 40", "item_ids": ["item_gentle_alien"]},
    "death_diagnosis": {"when": "armor < 5 and wave >= 10", "tag": "low_armor", "advice": "Raise armor target to 8+ by W10."},
}

KIND_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "behavior": {"schema": 1, "enabled": True, "priority": 0, "hooks": {"combat_policy": [HOOK_TEMPLATES["combat_policy"]]}},
    "patch": {"when": {"dlc": "abyssal_terrors"}, "set": {"economy_rule": {"dlc_active": True}}},
    "profile": {"archetype": "melee", "start_weapons": ["weapon_knife_1"], "shop_weapons": ["knife", "sword"]},
    "macro": {
        "description": "Plan shop + next-wave policy, then apply them",
        "max_steps": 8,
        "steps": [
            {"op": "get_state"},
            {"op": "compute_combat_policy", "save_as": "pol"},
            {"op": "set_threat_config", "from": "pol"},
            {"op": "decide_shop", "save_as": "plan", "when": "gold > 0"},
            {"op": "shop_action", "from": "plan"},
        ],
    },
    "strategy": {"economy_rule": {"note": "partial override merged onto the built-in strategy"}},
}


def describe_schema(kind: Optional[str] = None) -> Dict[str, Any]:
    """Machine-readable contract for all extension kinds (optionally filtered to one kind)."""
    out: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kinds": sorted(VALID_KINDS),
        "workflow": [
            "1. manage_extensions(action='schema') -> learn kinds/hooks/vars (this response)",
            "2. manage_extensions(action='validate', kind=K, payload=P) -> iterate until valid",
            "3. manage_extensions(action='upsert', kind=K, name=N, payload=P, dry_run=True) -> base_version",
            "4. manage_extensions(action='upsert', ..., dry_run=False, expect_base=<base_version>)",
            "5. macro only: manage_extensions(action='run', kind='macro', name=N, payload={state?, character_id?, execute?})",
            "6. undo: manage_extensions(action='rollback', kind=K, name=N, steps=1)",
        ],
        "name_pattern": "^[a-z0-9_-]{1,64}$",
        "condition_language": {
            "description": "Python-like boolean expression evaluated by a whitelist AST interpreter (no attributes, subscripts, lambdas, imports). 'always' = True.",
            "variables": sorted(ALLOWED_VARS),
            "functions": {
                "min/max/abs": "numeric helpers",
                "has_item(id)": "player owns item",
                "count_item(id)": "owned count of item",
                "count_tag(tag)": "owned items with tag",
            },
            "allowed_functions": sorted(ALLOWED_FUNCS),
            "operators": ["and", "or", "not", "+", "-", "*", "/", "//", "%", "==", "!=", "<", "<=", ">", ">=", "in (const list)", "not in"],
            "limits": {"max_chars": MAX_EXPR_LEN, "max_nodes": MAX_AST_NODES, "max_depth": MAX_AST_DEPTH},
        },
        "threat_config_keys": {
            **{k: {"type": "number", "range": list(v)} for k, v in THREAT_BOUNDS.items()},
            **{k: {"type": "bool"} for k in THREAT_BOOL_KEYS},
        },
        "behavior_hooks": {h: {"description": d, "template": HOOK_TEMPLATES[h]} for h, d in BEHAVIOR_HOOKS.items()},
        "behavior_limits": {"priority": [-1000, 1000], "max_rerolls_per_wave": MAX_REROLLS_PER_WAVE},
        "macro": {
            "ops": {op: {"mutating": m, "description": d} for op, (m, d) in MACRO_OPS.items()},
            "step_keys": {
                "op": "required, one of ops",
                "args": "static JSON args",
                "when": "condition; step skipped if false",
                "stop_if": "condition checked after step; ends macro if true",
                "save_as": "store step result under a name",
                "from": "mutating ops only: use a previously saved result (list => one write per element)",
            },
            "limits": {"max_steps": MAX_MACRO_STEPS, "recursion": False, "loops": False},
            "safety": "execute=False (default) only plans writes; execute=True requires no active runner.",
        },
        "templates": KIND_TEMPLATES,
        "plugins": "Code-level extension points (opt-in, operator-installed): see docs/EXTENSIBILITY.md",
    }
    if kind:
        keep = {"schema_version", "name_pattern", "condition_language", "workflow"}
        filtered = {k: v for k, v in out.items() if k in keep}
        filtered["kind"] = kind
        filtered["template"] = KIND_TEMPLATES.get(kind, {})
        if kind == "behavior":
            filtered["behavior_hooks"] = out["behavior_hooks"]
            filtered["threat_config_keys"] = out["threat_config_keys"]
        if kind == "macro":
            filtered["macro"] = out["macro"]
            filtered["threat_config_keys"] = out["threat_config_keys"]
        return filtered
    return out

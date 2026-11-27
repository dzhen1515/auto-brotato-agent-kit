"""Pure-stdlib whitelist AST condition evaluator replacing eval() cleanly and safely."""

from __future__ import annotations

import ast
import logging
import operator
from typing import Any, Callable, Dict, Mapping, Set

from ..errors import STRATEGY_INVALID, KitError

logger = logging.getLogger("brotato_kit.safe_eval")

MAX_EXPR_LEN = 256
MAX_AST_NODES = 64
MAX_AST_DEPTH = 16
MAX_NUMERIC_ABS = 1e9

ALLOWED_VARS: Set[str] = {
    "wave",
    "speed",
    "armor",
    "dodge",
    "max_hp",
    "hp",
    "gold",
    "regen",
    "lifesteal",
    "engineering",
    "luck",
    "harvesting",
    "crit",
    "attack_speed",
    "damage",
    "melee_damage",
    "ranged_damage",
    "elemental_damage",
    "range",
    "weapons_count",
    "items_count",
    "stat_max_hp",
    "stat_hp_regeneration",
    "stat_lifesteal",
    "stat_percent_damage",
    "stat_melee_damage",
    "stat_ranged_damage",
    "stat_elemental_damage",
    "stat_attack_speed",
    "stat_crit_chance",
    "stat_engineering",
    "stat_range",
    "stat_armor",
    "stat_dodge",
    "stat_speed",
    "stat_luck",
    "stat_harvesting",
}

ALLOWED_FUNCS: Set[str] = {"min", "max", "abs", "has_item", "count_item", "count_tag"}

_BIN_OPS: Dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}

_CMP_OPS: Dict[type, Callable[[Any, Any], bool]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def _check_depth_and_nodes(tree: ast.AST) -> None:
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_AST_NODES:
        raise KitError(STRATEGY_INVALID, f"Condition exceeds {MAX_AST_NODES} AST nodes", "Simplify condition expression.")

    def _depth(node: ast.AST, d: int) -> int:
        if d > MAX_AST_DEPTH:
            raise KitError(STRATEGY_INVALID, f"Condition exceeds max AST depth {MAX_AST_DEPTH}", "Reduce expression nesting.")
        children = list(ast.iter_child_nodes(node))
        return d if not children else max(_depth(ch, d + 1) for ch in children)

    _depth(tree, 0)


def validate_condition(expr: str) -> ast.Expression:
    """Parse and statically validate a condition expression against the strict AST whitelist."""
    if not isinstance(expr, str):
        raise KitError(STRATEGY_INVALID, "Condition must be a string", "Use a valid condition expression.")
    s = expr.strip()
    if not s or s == "always":
        return ast.parse("True", mode="eval")
    if len(s) > MAX_EXPR_LEN:
        raise KitError(STRATEGY_INVALID, f"Condition exceeds {MAX_EXPR_LEN} chars", "Shorten condition expression.")

    try:
        tree = ast.parse(s, mode="eval")
    except SyntaxError as exc:
        raise KitError(STRATEGY_INVALID, f"Invalid condition syntax: {exc.msg}", f"Check expression: {s}") from exc

    _check_depth_and_nodes(tree)
    _validate_node(tree.body)
    return tree


def _validate_node(node: ast.AST) -> None:
    if isinstance(node, ast.BoolOp):
        if not isinstance(node.op, (ast.And, ast.Or)):
            raise KitError(STRATEGY_INVALID, f"Disallowed boolean op: {type(node.op).__name__}")
        for v in node.values:
            _validate_node(v)
        return

    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, (ast.Not, ast.USub)):
            raise KitError(STRATEGY_INVALID, f"Disallowed unary op: {type(node.op).__name__}")
        _validate_node(node.operand)
        return

    if isinstance(node, ast.BinOp):
        if type(node.op) not in _BIN_OPS:
            raise KitError(STRATEGY_INVALID, f"Disallowed binary op: {type(node.op).__name__}")
        _validate_node(node.left)
        _validate_node(node.right)
        return

    if isinstance(node, ast.Compare):
        _validate_node(node.left)
        for op, comp in zip(node.ops, node.comparators):
            if type(op) not in _CMP_OPS:
                raise KitError(STRATEGY_INVALID, f"Disallowed compare op: {type(op).__name__}")
            if isinstance(op, (ast.In, ast.NotIn)):
                if not isinstance(comp, (ast.Tuple, ast.List)):
                    raise KitError(STRATEGY_INVALID, "`in` RHS must be a constant tuple/list")
                for elt in comp.elts:
                    if not isinstance(elt, ast.Constant):
                        raise KitError(STRATEGY_INVALID, "Tuple/List elements in `in` must be constants")
                    _validate_constant(elt)
            else:
                _validate_node(comp)
        return

    if isinstance(node, ast.Constant):
        _validate_constant(node)
        return

    if isinstance(node, ast.Name):
        if node.id not in ALLOWED_VARS:
            raise KitError(STRATEGY_INVALID, f"Unknown variable `{node.id}` in condition", f"Allowed variables: {sorted(ALLOWED_VARS)[:10]}...")
        return

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCS:
            raise KitError(STRATEGY_INVALID, "Disallowed function call in condition", f"Allowed functions: {sorted(ALLOWED_FUNCS)}")
        if node.keywords:
            raise KitError(STRATEGY_INVALID, "Keyword arguments are disallowed in conditions")
        for arg in node.args:
            if isinstance(arg, ast.Starred):
                raise KitError(STRATEGY_INVALID, "Starred arguments are disallowed in conditions")
            _validate_node(arg)
        return

    raise KitError(STRATEGY_INVALID, f"Disallowed AST node `{type(node).__name__}` in condition")


def _validate_constant(node: ast.Constant) -> None:
    val = node.value
    if not isinstance(val, (int, float, str, bool, type(None))):
        raise KitError(STRATEGY_INVALID, f"Disallowed constant type: {type(val).__name__}")
    if isinstance(val, (int, float)) and not isinstance(val, bool) and abs(val) > MAX_NUMERIC_ABS:
        raise KitError(STRATEGY_INVALID, f"Numeric constant exceeds limit {MAX_NUMERIC_ABS}")


def _eval_node(node: ast.AST, env: Mapping[str, Any], funcs: Mapping[str, Callable[..., Any]]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id, 0)
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(elt.value for elt in node.elts if isinstance(elt, ast.Constant))
    if isinstance(node, ast.UnaryOp):
        val = _eval_node(node.operand, env, funcs)
        if isinstance(node.op, ast.Not):
            return not bool(val)
        return -val
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            for v in node.values:
                if not bool(_eval_node(v, env, funcs)):
                    return False
            return True
        for v in node.values:
            if bool(_eval_node(v, env, funcs)):
                return True
        return False
    if isinstance(node, ast.BinOp):
        lhs = _eval_node(node.left, env, funcs)
        rhs = _eval_node(node.right, env, funcs)
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (lhs, rhs)):
            raise TypeError("non-numeric operand in BinOp")
        res = _BIN_OPS[type(node.op)](lhs, rhs)
        if isinstance(res, (int, float)) and not isinstance(res, bool) and abs(res) > MAX_NUMERIC_ABS:
            raise OverflowError("numeric result exceeds bound")
        return res
    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, env, funcs)
        for op, comp in zip(node.ops, node.comparators):
            right = _eval_node(comp, env, funcs)
            if not _CMP_OPS[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.Call):
        assert isinstance(node.func, ast.Name)
        fn = funcs[node.func.id]
        args = [_eval_node(a, env, funcs) for a in node.args]
        return fn(*args)
    raise KitError(STRATEGY_INVALID, f"Unexpected AST node {type(node).__name__}")


def eval_condition(
    expr: str,
    *,
    wave: int,
    stats: Mapping[str, Any],
    extra_vars: Mapping[str, Any] | None = None,
    items: Mapping[str, int] | None = None,
    tags: Mapping[str, int] | None = None,
) -> bool:
    """Validate and safely evaluate a strategy condition expression."""
    tree = validate_condition(expr)
    item_counts = items or {}
    tag_counts = tags or {}
    env: Dict[str, Any] = {
        "wave": int(wave),
        "speed": float(stats.get("stat_speed", 0)),
        "armor": float(stats.get("stat_armor", 0)),
        "dodge": float(stats.get("stat_dodge", 0)),
        "max_hp": float(stats.get("stat_max_hp", 0)),
        "regen": float(stats.get("stat_hp_regeneration", 0)),
        "lifesteal": float(stats.get("stat_lifesteal", 0)),
        "engineering": float(stats.get("stat_engineering", 0)),
        "luck": float(stats.get("stat_luck", 0)),
        "harvesting": float(stats.get("stat_harvesting", 0)),
        "crit": float(stats.get("stat_crit_chance", 0)),
        "attack_speed": float(stats.get("stat_attack_speed", 0)),
        "damage": float(stats.get("stat_percent_damage", 0)),
        "melee_damage": float(stats.get("stat_melee_damage", 0)),
        "ranged_damage": float(stats.get("stat_ranged_damage", 0)),
        "elemental_damage": float(stats.get("stat_elemental_damage", 0)),
        "range": float(stats.get("stat_range", 0)),
    }
    for k, v in stats.items():
        if k in ALLOWED_VARS:
            env[k] = float(v)
    if extra_vars:
        for k, v in extra_vars.items():
            if k in ALLOWED_VARS:
                env[k] = v

    funcs: Dict[str, Callable[..., Any]] = {
        "min": min,
        "max": max,
        "abs": abs,
        "has_item": lambda item_id: item_counts.get(str(item_id), 0) > 0,
        "count_item": lambda item_id: item_counts.get(str(item_id), 0),
        "count_tag": lambda tag: tag_counts.get(str(tag), 0),
    }

    try:
        return bool(_eval_node(tree.body, env, funcs))
    except (ZeroDivisionError, TypeError, ValueError, OverflowError) as exc:
        logger.warning("Runtime condition error for %r: %s", expr, exc)
        return False

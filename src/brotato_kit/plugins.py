"""Opt-in code plugin entry points (pure stdlib `importlib.metadata`).

Plugins are ordinary installed Python packages that the *operator* chooses to enable.
Nothing is loaded unless the entry point name is explicitly allow-listed in the
`BROTATO_KIT_PLUGINS` environment variable (comma separated). AI tools connected via MCP
cannot install or enable plugins, so this adds no remote code-execution surface.

Groups:
- `brotato_kit.mcp_tools`    -> callable `register(mcp, ctx)`; may add tools with `@mcp.tool()`.
- `brotato_kit.runner_hooks` -> object/module exposing optional
      `on_shop_actions(state, actions, ctx) -> actions` and `on_death(report, ctx) -> report`.
"""

from __future__ import annotations

import logging
import os
from importlib import metadata
from typing import Any, Dict, List, Optional

logger = logging.getLogger("brotato_kit.plugins")

ENV_VAR = "BROTATO_KIT_PLUGINS"
GROUP_MCP_TOOLS = "brotato_kit.mcp_tools"
GROUP_RUNNER_HOOKS = "brotato_kit.runner_hooks"


def enabled_names(env: Optional[Dict[str, str]] = None) -> List[str]:
    raw = (env if env is not None else os.environ).get(ENV_VAR, "")
    return [n.strip() for n in raw.split(",") if n.strip()]


def load_plugins(group: str, env: Optional[Dict[str, str]] = None) -> List[Any]:
    """Load allow-listed entry points of `group`; failures are logged and skipped, never fatal."""
    allow = set(enabled_names(env))
    if not allow:
        return []
    try:
        eps = metadata.entry_points(group=group)
    except TypeError:  # pragma: no cover - Python < 3.10 fallback
        eps = metadata.entry_points().get(group, [])  # type: ignore[attr-defined]
    loaded: List[Any] = []
    for ep in eps:
        if ep.name not in allow:
            continue
        try:
            loaded.append(ep.load())
            logger.info("Loaded plugin %s from group %s", ep.name, group)
        except Exception as exc:
            logger.warning("Plugin %s failed to load: %s", ep.name, exc)
    return loaded


def register_mcp_plugins(mcp: Any, ctx: Dict[str, Any], env: Optional[Dict[str, str]] = None) -> List[str]:
    names: List[str] = []
    for reg in load_plugins(GROUP_MCP_TOOLS, env):
        try:
            reg(mcp, ctx)
            names.append(getattr(reg, "__name__", repr(reg)))
        except Exception as exc:
            logger.warning("Plugin register() failed: %s", exc)
    return names


def apply_shop_hooks(hooks: List[Any], state: Dict[str, Any], actions: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    for h in hooks:
        fn = getattr(h, "on_shop_actions", None)
        if not callable(fn):
            continue
        try:
            res = fn(state, list(actions), ctx)
            if isinstance(res, list) and all(isinstance(a, dict) for a in res):
                actions = res
        except Exception as exc:
            logger.warning("Runner hook on_shop_actions failed: %s", exc)
    return actions


def apply_death_hooks(hooks: List[Any], report: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
    for h in hooks:
        fn = getattr(h, "on_death", None)
        if not callable(fn):
            continue
        try:
            res = fn(dict(report), ctx)
            if isinstance(res, dict):
                report = res
        except Exception as exc:
            logger.warning("Runner hook on_death failed: %s", exc)
    return report

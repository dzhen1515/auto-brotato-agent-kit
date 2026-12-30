"""brotato-controller MCP server (16 tools, non-blocking async via anyio.to_thread, MCP 2.x annotations)."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import anyio
from mcp import types
from mcp.server.mcpserver import MCPServer

from ..config import KitConfig, load_config
from ..errors import (
    E_BAD_REQUEST,
    RUNNER_ACTIVE,
    KitError,
)
from ..ext_schema import describe_schema
from ..extensions import ExtensionManager
from ..game_state import player_snapshot
from ..macros import MacroRunner
from ..plugins import register_mcp_plugins
from ..paths import resolve_brotato_user_dir
from ..protocol import AgentBridgeClient
from ..runner.engine import DecisionEngine
from ..runner.job_manager import JobManager
from ..runner.strategy import StrategyStore, validate_character_id, validate_threat_patch
from ..runner.telemetry import TelemetryStore
from .common import configure_mcp_stdio, err_result, ok_result

_PHASE_ALIAS = {"run_end": "game_over", "main_menu": "menu"}
_VALID_PHASES = {"shop", "upgrade", "item_box", "game_over", "menu", "combat"}


def _normalize_phases(phases: Optional[List[str]]) -> set[str]:
    raw = phases or ["shop", "upgrade", "item_box", "game_over", "menu"]
    out: set[str] = set()
    for p in raw:
        norm = _PHASE_ALIAS.get(str(p).strip().lower(), str(p).strip().lower())
        if norm not in _VALID_PHASES:
            raise KitError(E_BAD_REQUEST, f"Invalid phase `{p}`", f"Valid phases: {sorted(_VALID_PHASES)}")
        out.add(norm)
    return out


def create_controller_server(cfg: Optional[KitConfig] = None) -> MCPServer:
    """
    Create the 16-tool brotato-controller MCPServer.
    Cold-start discipline: NEVER connects to game, network, or disk index during initialization.
    All blocking I/O runs via `anyio.to_thread.run_sync` so the MCP event loop stays responsive.
    """
    conf = cfg or load_config()
    mcp = MCPServer("brotato-controller")

    shared_strategies = StrategyStore(conf.state_dir)
    state: Dict[str, Any] = {
        "client": None,
        "jobs": JobManager(conf.state_dir),
        "strategies": shared_strategies,
        "extensions": ExtensionManager(conf.state_dir, strategies=shared_strategies),
        "telemetry": TelemetryStore(conf.state_dir),
    }

    def _client() -> AgentBridgeClient:
        if state["client"] is None:
            udir = resolve_brotato_user_dir(explicit_user_dir=conf.user_dir)
            state["client"] = AgentBridgeClient(
                host=conf.host,
                port=conf.port,
                user_dir=udir,
                is_controller=True,
            )
        return state["client"]

    def _cached_caps() -> Optional[Dict[str, Any]]:
        c = state["client"]
        if c is not None and c.handshake_info:
            return c.handshake_info.get("env_capabilities")
        return None

    def _check_runner_inactive() -> None:
        lk = state["jobs"].get_active_lock()
        if lk is not None:
            raise KitError(
                RUNNER_ACTIVE,
                f"Autonomous runner job `{lk.get('job_id')}` is currently active",
                "Use `get_runner_status` or `stop_session` before calling game-mutating tools.",
                {"job_id": lk.get("job_id")},
            )

    READ_ONLY = types.ToolAnnotations(read_only_hint=True, destructive_hint=False)
    MUTATE = types.ToolAnnotations(read_only_hint=False, destructive_hint=False)
    DESTRUCTIVE = types.ToolAnnotations(read_only_hint=False, destructive_hint=True)

    # 1. ping_game
    @mcp.tool(annotations=READ_ONLY)
    async def ping_game() -> types.CallToolResult:
        """Check connection to LocalAI-AgentBridge, protocol version, phase, and env_capabilities."""
        try:
            res = await anyio.to_thread.run_sync(lambda: _client().read("ping"))
            return ok_result(res)
        except Exception as exc:
            return err_result(exc)

    # 2. get_game_state
    @mcp.tool(annotations=READ_ONLY)
    async def get_game_state(verbose: bool = False, include: Optional[List[str]] = None) -> types.CallToolResult:
        """Get current Brotato state (compact summary by default; verbose=True or include=[progress|threats|inventory|shop])."""
        def _do() -> Dict[str, Any]:
            inc = set(include or [])
            valid_inc = {"progress", "threats", "inventory", "shop"}
            invalid = inc - valid_inc
            if invalid:
                raise KitError(E_BAD_REQUEST, f"Invalid include keys: {sorted(invalid)}", f"Allowed: {sorted(valid_inc)}")
            raw = _client().read("get_state")
            if verbose:
                return raw
            player = player_snapshot(raw)
            summary: Dict[str, Any] = {
                "phase": raw.get("phase"),
                "wave": player.get("wave"),
                "gold": player.get("gold"),
                "hp": player.get("hp"),
                "max_hp": player.get("max_hp"),
                "character": player.get("character"),
                "weapons_count": len(player.get("weapons") or []),
            }
            if "progress" in inc:
                summary["progress"] = raw.get("progress") or _client().read("get_d5_progress", {"zone_id": "zone_1"})
            if "shop" in inc and "shop" in raw:
                summary["shop"] = raw["shop"]
            if "inventory" in inc:
                summary["weapons"] = player.get("weapons")
                summary["items"] = player["items"]
                summary["stats"] = player.get("stats")
            if "threats" in inc and "combat" in raw:
                summary["threats"] = raw["combat"]
            return summary

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 3. get_strategy
    @mcp.tool(annotations=READ_ONLY)
    async def get_strategy(character_id: str) -> types.CallToolResult:
        """Read the effective merged strategy (base ⊕ capability patches ⊕ overrides) and version hash."""
        try:
            eff, ver = await anyio.to_thread.run_sync(lambda: state["strategies"].resolve(character_id, capabilities=_cached_caps()))
            return ok_result({"character_id": character_id, "version": ver, "strategy": eff})
        except Exception as exc:
            return err_result(exc)

    # 4. get_recent_deaths
    @mcp.tool(annotations=READ_ONLY)
    async def get_recent_deaths(n: int = 5) -> types.CallToolResult:
        """Retrieve the N most recent structured death telemetry reports from state_dir."""
        try:
            deaths = await anyio.to_thread.run_sync(lambda: state["telemetry"].recent_deaths(limit=n))
            return ok_result({"deaths": deaths})
        except Exception as exc:
            return err_result(exc)

    # 5. get_runner_status
    @mcp.tool(annotations=READ_ONLY)
    async def get_runner_status(job_id: Optional[str] = None) -> types.CallToolResult:
        """Get status of a specific runner job_id, or summaries of the 5 most recent jobs if omitted."""
        try:
            res = await anyio.to_thread.run_sync(lambda: state["jobs"].get_status(job_id))
            return ok_result(res)
        except Exception as exc:
            return err_result(exc)

    # 6. wait_for_phase
    @mcp.tool(annotations=READ_ONLY)
    async def wait_for_phase(
        phases: Optional[List[str]] = None,
        timeout_sec: int = 25,
    ) -> types.CallToolResult:
        """Wait until game reaches one of target phases (timeout 1..50s; timeout returns reached=False, not an error)."""
        def _do() -> Dict[str, Any]:
            targets = _normalize_phases(phases)
            t_sec = max(1, min(50, int(timeout_sec)))
            start = time.monotonic()
            deadline = start + t_sec
            c = _client()
            last_phase = "unknown"

            while True:
                ping_res = c.read("ping")
                raw_p = str(ping_res.get("phase", "unknown"))
                last_phase = _PHASE_ALIAS.get(raw_p, raw_p)
                if last_phase in targets:
                    st = c.read("get_state")
                    player = player_snapshot(st)
                    summary = {"wave": player.get("wave"), "gold": player.get("gold"), "hp": player.get("hp"), "max_hp": player.get("max_hp")}
                    return {"reached": True, "phase": last_phase, "waited_ms": int((time.monotonic() - start) * 1000), "state": summary}
                if time.monotonic() >= deadline:
                    return {"reached": False, "phase": last_phase, "waited_ms": int((time.monotonic() - start) * 1000), "state": {}}
                wait_until = min(deadline, time.monotonic() + 2.0)
                while time.monotonic() < wait_until:
                    if c.pop_event() is not None:
                        break
                    time.sleep(0.15)

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 7. inspect_game
    @mcp.tool(annotations=READ_ONLY)
    async def inspect_game(
        target: str = "scene",
        path: str = "/root",
        max_depth: int = 3,
        max_nodes: int = 200,
    ) -> types.CallToolResult:
        """Inspect scene tree or singletons (bounded: max_depth<=6, max_nodes<=500, <=64KB)."""
        def _do() -> Dict[str, Any]:
            if target not in {"scene", "singletons"}:
                raise KitError(E_BAD_REQUEST, f"Invalid target `{target}`", "Use `scene` or `singletons`.")
            md = max(1, min(6, int(max_depth)))
            mn = max(1, min(500, int(max_nodes)))
            res = _client().read("inspect_game", {"target": target, "path": path, "max_depth": md, "max_nodes": mn})
            raw_json = json.dumps(res, ensure_ascii=False)
            if len(raw_json.encode("utf-8")) > 65536:
                res = {"target": target, "truncated": True, "hint": "Output exceeded 64KB cap; lower max_depth or max_nodes."}
            return res

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 8. set_threat_config (empty call = read-only, non-empty = validated write)
    @mcp.tool(annotations=MUTATE)
    async def set_threat_config(
        aggression: Optional[float] = None,
        greed: Optional[float] = None,
        tree_priority: Optional[float] = None,
        kite_radius: Optional[float] = None,
        prefer_stationary: Optional[bool] = None,
        small_mob_ignore: Optional[float] = None,
        mat_major_threat_limit: Optional[float] = None,
        stationary_threat_limit: Optional[float] = None,
        prefer_perimeter: Optional[bool] = None,
    ) -> types.CallToolResult:
        """Update (or read when called with no args) 60Hz autopilot and 2D spatial threat-map parameters."""
        def _do() -> Dict[str, Any]:
            raw_patch: Dict[str, Any] = {}
            for k, v in {
                "aggression": aggression,
                "greed": greed,
                "tree_priority": tree_priority,
                "kite_radius": kite_radius,
                "prefer_stationary": prefer_stationary,
                "small_mob_ignore": small_mob_ignore,
                "mat_major_threat_limit": mat_major_threat_limit,
                "stationary_threat_limit": stationary_threat_limit,
                "prefer_perimeter": prefer_perimeter,
            }.items():
                if v is not None:
                    raw_patch[k] = v

            if not raw_patch:
                # Read-only path (no lease, allowed while runner is active: P0-10)
                st = _client().read("get_state")
                return {"policy": st.get("combat_policy") or st.get("policy") or {}}

            validated = validate_threat_patch(raw_patch)
            _check_runner_inactive()
            return _client().write("set_threat_config", validated)

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 9. update_strategy (allowed while runner is active -> hot-reload at shop_enter: P0-9)
    @mcp.tool(annotations=MUTATE)
    async def update_strategy(
        character_id: str,
        patch: Dict[str, Any],
        dry_run: bool = True,
        expect_base: Optional[str] = None,
    ) -> types.CallToolResult:
        """Dry-run or apply (with expect_base optimistic lock) a validated strategy override under state_dir."""
        try:
            res = await anyio.to_thread.run_sync(
                lambda: state["strategies"].update(
                    character_id, patch, dry_run=dry_run, expect_base=expect_base, capabilities=_cached_caps()
                )
            )
            return ok_result(res)
        except Exception as exc:
            return err_result(exc)

    # 10. rollback_strategy (allowed while runner is active: P0-9)
    @mcp.tool(annotations=MUTATE)
    async def rollback_strategy(character_id: str, steps: int = 1) -> types.CallToolResult:
        """Rollback character strategy overrides by N steps (up to 10 archived versions)."""
        try:
            res = await anyio.to_thread.run_sync(
                lambda: state["strategies"].rollback(character_id, steps=steps, capabilities=_cached_caps())
            )
            return ok_result(res)
        except Exception as exc:
            return err_result(exc)

    # 11. start_session
    @mcp.tool(annotations=MUTATE)
    async def start_session(
        character_id: str = "character_streamer",
        weapon_id: str = "",
        max_waves: int = 20,
        danger: int = 5,
        zone_id: str = "zone_1",
    ) -> types.CallToolResult:
        """Launch a detached autonomous runner job immediately returning {job_id}."""
        def _do() -> Dict[str, Any]:
            validate_character_id(character_id)
            if max_waves < 1 or not 0 <= danger <= 5:
                raise KitError(E_BAD_REQUEST, "max_waves must be positive and danger must be 0..5")
            _check_runner_inactive()
            # A recent manual action keeps the controller's lease for up to 10 s.
            # The detached runner authenticates with its own client_id.
            if state["client"] is not None:
                state["client"].release_control()
            job = state["jobs"].start_job(
                {
                    "character_id": character_id,
                    "weapon_id": weapon_id,
                    "max_waves": int(max_waves),
                    "danger": int(danger),
                    "zone_id": zone_id,
                }
            )
            if job.get("detach") == "best_effort":
                job["hint"] = "Keep the harness open until the job finishes. Check detachment with `brotato-kit doctor --runner-survival`."
            return job

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 12. stop_session
    @mcp.tool(annotations=MUTATE)
    async def stop_session(job_id: str) -> types.CallToolResult:
        """Gracefully stop an active autonomous runner job (force-kills after 10s)."""
        try:
            res = await anyio.to_thread.run_sync(lambda: state["jobs"].stop_job(job_id))
            return ok_result(res)
        except Exception as exc:
            return err_result(exc)

    # 13. run_control
    @mcp.tool(annotations=DESTRUCTIVE)
    async def run_control(
        action: str,
        character_id: str = "",
        weapon_id: str = "",
        danger: int = 5,
        zone_id: str = "zone_1",
    ) -> types.CallToolResult:
        """Run lifecycle control: action in {start, menu, autopilot_on, autopilot_off}."""
        def _do() -> Dict[str, Any]:
            _check_runner_inactive()
            if action not in {"start", "menu", "autopilot_on", "autopilot_off"}:
                raise KitError(E_BAD_REQUEST, f"Invalid action `{action}`", "Use start|menu|autopilot_on|autopilot_off.")
            if action == "start":
                if not character_id:
                    raise KitError(E_BAD_REQUEST, "`character_id` is required when action='start'", "Pass a valid character_id.")
                if not (0 <= int(danger) <= 5):
                    raise KitError(E_BAD_REQUEST, "`danger` must be 0..5", "Pass danger between 0 and 5.")
                if zone_id and zone_id != "zone_1":
                    c = _client()
                    c._ensure_connected()
                    caps = c.handshake_info.get("env_capabilities") or {}
                    if not caps.get("dlc_ids"):
                        raise KitError(E_BAD_REQUEST, f"zone_id `{zone_id}` requires DLC", "Use zone_1 or install DLC.")
            return _client().write(
                "run_control",
                {"action": action, "character_id": character_id, "weapon_id": weapon_id, "danger": int(danger), "zone_id": zone_id},
            )

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 14. decide_wave_reward
    @mcp.tool(annotations=DESTRUCTIVE)
    async def decide_wave_reward(action: str, index: Optional[int] = None) -> types.CallToolResult:
        """Handle item_box (take|recycle) or upgrade (choose with index 0..3 | reroll)."""
        def _do() -> Dict[str, Any]:
            _check_runner_inactive()
            if action not in {"take", "recycle", "choose", "reroll"}:
                raise KitError(E_BAD_REQUEST, f"Invalid action `{action}`", "Use take|recycle|choose|reroll.")
            args: Dict[str, Any] = {"action": action}
            if action == "choose":
                if index is None or not (0 <= int(index) <= 3):
                    raise KitError(E_BAD_REQUEST, "`index` (0..3) is required for action='choose'", "Pass index 0..3.")
                args["index"] = int(index)
            return _client().write("decide_wave_reward", args)

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 15. shop_action
    @mcp.tool(annotations=DESTRUCTIVE)
    async def shop_action(
        action: str,
        slot: Optional[int] = None,
        weapon_index: Optional[int] = None,
    ) -> types.CallToolResult:
        """Execute shop action (buy|lock|unlock|reroll|combine|recycle|next_wave) and return post-action shop summary."""
        def _do() -> Dict[str, Any]:
            _check_runner_inactive()
            if action not in {"buy", "lock", "unlock", "reroll", "combine", "recycle", "next_wave"}:
                raise KitError(E_BAD_REQUEST, f"Invalid shop action `{action}`", "Use buy|lock|unlock|reroll|combine|recycle|next_wave.")
            args: Dict[str, Any] = {"action": action}
            if action in {"buy", "lock", "unlock"}:
                if slot is None or not (0 <= int(slot) <= 3):
                    raise KitError(E_BAD_REQUEST, f"`slot` (0..3) required for `{action}`", "Pass slot 0..3.")
                args["slot"] = int(slot)
            if action in {"combine", "recycle"}:
                if weapon_index is None or int(weapon_index) < 0:
                    raise KitError(E_BAD_REQUEST, f"`weapon_index` (>=0) required for `{action}`", "Pass valid weapon_index.")
                args["weapon_index"] = int(weapon_index)
            return _client().write("shop_action", args)

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # 16. manage_extensions (AI runtime extensibility for strategy / patch / profile / behavior logic)
    @mcp.tool(annotations=MUTATE)
    async def manage_extensions(
        action: str,
        kind: str = "",
        name: str = "",
        payload: Optional[Dict[str, Any]] = None,
        dry_run: bool = True,
        expect_base: Optional[str] = None,
        steps: int = 1,
    ) -> types.CallToolResult:
        """
        Discover, inspect, create, hot-update, delete, rollback, or run AI extensions under state_dir/extensions/.
        START HERE: action="schema" (kind optional) returns every kind, hook, condition variable/function,
        limit and a ready-to-edit template, so you never need to guess formats.
        - action: schema | validate | list | get | upsert | delete | rollback | run
        - kind: strategy | patch | profile | behavior (combat/shop/upgrade/item_box/reroll/lock/death hooks) | macro
        - run (kind=macro): payload={"state"?: snapshot, "character_id"?: str, "execute"?: bool}; execute=False
          (default) only plans writes; execute=True drives the live game and requires no active runner.
        All writes are schema + whitelist-AST validated, atomic, versioned, and allowed while runner is active.
        """
        def _do() -> Dict[str, Any]:
            ext: ExtensionManager = state["extensions"]
            caps = _cached_caps()
            if action == "schema":
                return describe_schema(kind or None)
            if action == "validate":
                if payload is None:
                    raise KitError(E_BAD_REQUEST, "`payload` is required for action='validate'")
                return ext.validate_extension(kind, payload)
            if action == "run":
                if kind != "macro":
                    raise KitError(E_BAD_REQUEST, "action='run' is only valid for kind='macro'")
                opts = payload or {}
                execute = opts.get("execute", False)
                if not isinstance(execute, bool):
                    raise KitError(E_BAD_REQUEST, "Macro `execute` must be a JSON boolean")
                macro = ext.load_macro(name)
                if execute:
                    _check_runner_inactive()
                engine = DecisionEngine(state["strategies"], capabilities=caps)
                cli = _client() if execute else None
                runner = MacroRunner(
                    engine,
                    char_id=str(opts.get("character_id", "character_streamer")),
                    read_state=(lambda: cli.read("get_state")) if cli else None,
                    write=(lambda op, a: cli.write(op, a)) if cli else None,
                )
                return runner.run(macro, state=opts.get("state") or {}, execute=execute)
            if action == "list":
                return ext.list_extensions(kind)
            if action == "get":
                return ext.get_extension(kind, name, capabilities=caps)
            if action == "upsert":
                if payload is None:
                    raise KitError(E_BAD_REQUEST, "`payload` is required for action='upsert'")
                return ext.upsert_extension(kind, name, payload, dry_run=dry_run, expect_base=expect_base, capabilities=caps)
            if action == "delete":
                return ext.delete_extension(kind, name)
            if action == "rollback":
                return ext.rollback_extension(kind, name, steps=steps, capabilities=caps)
            raise KitError(E_BAD_REQUEST, f"Invalid action `{action}`", "Use schema|validate|list|get|upsert|delete|rollback|run.")

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    # Opt-in operator plugins (BROTATO_KIT_PLUGINS allow-list); default: none loaded, 16 tools exactly.
    register_mcp_plugins(mcp, {"config": conf, "state": state, "annotations": {"read_only": READ_ONLY, "mutate": MUTATE, "destructive": DESTRUCTIVE}})
    return mcp


def run_controller_stdio(cfg: Optional[KitConfig] = None) -> None:
    configure_mcp_stdio()
    server = create_controller_server(cfg)
    server.run(transport="stdio")

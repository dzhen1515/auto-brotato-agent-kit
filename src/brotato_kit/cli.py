"""Unified CLI entrypoint: `brotato-kit`."""

from __future__ import annotations

import argparse
import json
import os
import sys
import webbrowser
from typing import List, Optional

from . import BROTATO_APP_ID, __version__
from .adapters import generate_harness_config
from .config import load_config
from .doctor import run_doctor, run_setup
from .errors import KitError
from .mod_deployer import deploy_mod, undeploy_mod
from .rag.lite_engine import LiteRAGEngine


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="brotato-kit", description="Brotato Autonomous Agent Kit CLI")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--state-dir", default=None)
    parser.add_argument("--game-dir", default=None)
    parser.add_argument("--steam-dir", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    # setup
    p_setup = sub.add_parser("setup", help="9-step idempotent Zero-Touch Bootstrap")
    p_setup.add_argument("--check", action="store_true", help="Read-only check without modifying files")
    p_setup.add_argument("--json", action="store_true", help="Emit JSON output")
    p_setup.add_argument("--yes", action="store_true", help="Approve writes outside repo (mod deploy / user config merge)")
    p_setup.add_argument("--harness", default="auto", choices=["auto", "claude", "cursor", "antigravity", "codex"])

    # doctor
    p_doc = sub.add_parser("doctor", help="Diagnose Python, FTS5, duplicate mods, RAG, and TCP bridge")
    p_doc.add_argument("--runner-survival", action="store_true", help="Test detached runner survival")
    p_doc.add_argument("--json", action="store_true")

    # deploy-mod / undeploy-mod
    p_dep = sub.add_parser("deploy-mod", help="Build, validate, and deploy LocalAI-AgentBridge.zip")
    p_dep.add_argument("--mute-game", action="store_true", default=None)
    p_dep.add_argument("--port", type=int)
    p_undep = sub.add_parser("undeploy-mod", help="Remove deployed LocalAI-AgentBridge.zip")
    p_undep.add_argument("--restore-backup", action="store_true")
    for command in (p_dep, p_undep):
        command.add_argument("--workshop-item", help="Existing Steam Workshop item ID in the game's library")

    # launch
    sub.add_parser("launch", help="Launch Brotato via Steam URI (steam://rungameid/1942280)")

    # config
    p_cfg = sub.add_parser("config", help="Inspect resolved configuration")
    cfg_sub = p_cfg.add_subparsers(dest="config_cmd", required=True)
    p_cfg_show = cfg_sub.add_parser("show", help="Show configuration")
    p_cfg_show.add_argument("--resolved", action="store_true")

    # export-config
    p_exp = sub.add_parser("export-config", help="Render MCP config for a target harness")
    p_exp.add_argument("--harness", required=True, choices=["claude-code", "cursor", "antigravity", "codex"])
    p_exp.add_argument("--no-uv", action="store_true", help="Use sys.executable instead of uv")

    # rag
    p_rag = sub.add_parser("rag", help="Pre-warm offline SQLite FTS5 wiki index")
    rag_sub = p_rag.add_subparsers(dest="rag_cmd", required=True)
    p_rag_build = rag_sub.add_parser("build", help="Build offline SQLite FTS5 index")
    p_rag_build.add_argument("--force", action="store_true")

    # mcp
    p_mcp = sub.add_parser("mcp", help="Run MCP stdio server")
    p_mcp.add_argument("server", choices=["controller", "rag"])

    args = parser.parse_args(argv)

    try:
        cfg = load_config(cli_overrides={
            "state_dir": args.state_dir, "game_dir": args.game_dir, "steam_dir": args.steam_dir,
            "port": getattr(args, "port", None),
        })
        if args.cmd == "setup":
            res = run_setup(cfg, check_only=args.check, yes=args.yes, harness=args.harness)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res["ready"] or args.check else 1

        if args.cmd == "doctor":
            res = run_doctor(cfg, runner_survival=args.runner_survival)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res["ok"] else 1

        if args.cmd == "deploy-mod":
            res = deploy_mod(game_dir=cfg.game_dir, steam_dir=cfg.steam_dir, user_dir=cfg.user_dir,
                             mute_game=args.mute_game, port=cfg.port, workshop_item=args.workshop_item)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        if args.cmd == "undeploy-mod":
            res = undeploy_mod(game_dir=cfg.game_dir, steam_dir=cfg.steam_dir,
                               restore_backup=args.restore_backup, workshop_item=args.workshop_item)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        if args.cmd == "launch":
            uri = f"steam://rungameid/{BROTATO_APP_ID}"
            if sys.platform == "win32":
                os.startfile(uri)  # type: ignore[attr-defined]
            else:
                webbrowser.open(uri)
            print(json.dumps({"launched": uri}))
            return 0

        if args.cmd == "config" and args.config_cmd == "show":
            print(json.dumps(cfg.to_resolved_dict(), ensure_ascii=False, indent=2))
            return 0

        if args.cmd == "export-config":
            print(generate_harness_config(args.harness, project_root=cfg.project_root, use_uv=not args.no_uv), end="")
            return 0

        if args.cmd == "rag" and args.rag_cmd == "build":
            eng = LiteRAGEngine(cfg.cache_dir)
            print(json.dumps(eng.build_index(force=args.force), ensure_ascii=False, indent=2))
            return 0

        if args.cmd == "mcp":
            if args.server == "controller":
                from .mcp.controller_server import run_controller_stdio
                run_controller_stdio(cfg)
            else:
                from .mcp.rag_server import run_rag_stdio
                run_rag_stdio(cfg)
            return 0

    except KitError as exc:
        print(json.dumps(exc.to_dict(), ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

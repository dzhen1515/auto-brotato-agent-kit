"""Environment diagnostics (`doctor`) and 9-step idempotent Zero-Touch Bootstrap (`setup`)."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import MOD_ID, __version__
from .adapters import merge_user_json_mcp_config
from .config import KitConfig
from .errors import KitError
from .mod_deployer import deploy_mod, is_brotato_running
from .paths import (
    detect_brotato_dir,
    detect_steam_roots,
    detect_workshop_dir,
    find_duplicate_agent_bridge_mods,
    resolve_brotato_user_dir,
)
from .protocol import AgentBridgeClient
from .rag.lite_engine import LiteRAGEngine, _has_fts5
from .runner.job_manager import JobManager


def _read_mod_zip_version(zip_path: Path) -> Optional[str]:
    """Read version_number from mods-unpacked/LocalAI-AgentBridge/manifest.json inside a zip."""
    import json
    import zipfile
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            raw = zf.read(f"mods-unpacked/{MOD_ID}/manifest.json").decode("utf-8")
            return str(json.loads(raw).get("version_number", ""))
    except Exception:
        return None


def _check_runner_survival(state_dir: Path) -> Dict[str, Any]:
    """
    True 3-tier parent-death survival check (P0-16):
    1. Doctor spawns a short-lived intermediate Python parent process.
    2. Intermediate calls JobManager.start_job(..., dummy_survival_sec=4.0), prints job_id, and EXITS.
    3. Doctor waits for intermediate parent to exit, then verifies the grandchild runner keeps writing heartbeats.
    """
    import json

    helper_code = (
        "import json, sys; from pathlib import Path; "
        "from brotato_kit.runner.job_manager import JobManager; "
        "jm = JobManager(Path(sys.argv[1])); "
        "job = jm.start_job({'dummy': True}, dummy_survival_sec=4.0); "
        "print(json.dumps(job))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", helper_code, str(state_dir)],
        capture_output=True,
        text=True,
        timeout=10,
        env=dict(os.environ),
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr.strip() or "intermediate parent failed"}

    job = json.loads(proc.stdout.strip().splitlines()[-1])
    jid = job["job_id"]
    jm = JobManager(state_dir)
    # Intermediate parent has ALREADY exited (`subprocess.run` returned). Verify grandchild lives!
    time.sleep(0.8)
    st1 = jm.get_status(jid)
    time.sleep(0.9)
    st2 = jm.get_status(jid)
    alive = (st1.get("heartbeat_at") != st2.get("heartbeat_at")) or st2.get("status") == "completed"
    jm.stop_job(jid, wait_sec=3.0)
    if sys.platform == "win32":
        # The dummy runner writes its final status before Windows closes the inherited log handle.
        import _winapi

        try:
            handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, job["pid"])
        except OSError as exc:
            if exc.winerror != 87:  # ERROR_INVALID_PARAMETER: process already gone
                raise
        else:
            try:
                if _winapi.WaitForSingleObject(handle, 3000) != _winapi.WAIT_OBJECT_0:
                    return {"ok": False, "job_id": jid, "error": "Diagnostic runner did not exit"}
            finally:
                _winapi.CloseHandle(handle)
    return {"ok": alive, "job_id": jid, "detach": job.get("detach"), "parent_exited": True, "status": st2.get("status")}


def run_doctor(cfg: KitConfig, *, runner_survival: bool = False) -> Dict[str, Any]:
    """Run comprehensive environment, duplicate-mod, FTS5, RAG, and TCP handshake checks."""
    checks: List[Dict[str, Any]] = []
    ok_all = True

    py_ok = sys.version_info >= (3, 11)
    checks.append({"id": "python_version", "ok": py_ok, "detail": sys.version.split()[0]})
    ok_all = ok_all and py_ok

    fts5_ok = _has_fts5()
    checks.append({"id": "sqlite_fts5", "ok": fts5_ok, "detail": sqlite3.sqlite_version})

    roots = detect_steam_roots(cfg.steam_dir)
    bdir = detect_brotato_dir(cfg.game_dir, roots)
    wdir = detect_workshop_dir(bdir, roots)
    udir = resolve_brotato_user_dir(explicit_user_dir=cfg.user_dir, steam_roots=roots)
    checks.append({"id": "steam_and_game", "ok": bdir is not None, "detail": str(bdir) if bdir else "not found"})

    dups = find_duplicate_agent_bridge_mods(bdir, wdir)
    dup_ok = len(dups) <= 1
    checks.append(
        {
            "id": "duplicate_mods",
            "ok": dup_ok,
            "detail": [str(p) for p in dups],
            "error": "Duplicate LocalAI-AgentBridge zips found in mods/ and workshop/; remove one." if not dup_ok else None,
        }
    )
    ok_all = ok_all and dup_ok

    lite = LiteRAGEngine(cfg.cache_dir)
    checks.append({"id": "wiki_fts5_index", "ok": lite.is_index_valid(), "detail": str(lite.db_path)})

    # Optional TCP ping if game is running
    c = AgentBridgeClient(host=cfg.host, port=cfg.port, user_dir=udir)
    try:
        hs = c.connect(max_retries=1)
        version_ok = hs.get("mod_version") == __version__
        checks.append({"id": "game_tcp_handshake", "ok": version_ok, "detail": hs})
        ok_all = ok_all and version_ok
        c.close()
    except KitError as exc:
        checks.append({"id": "game_tcp_handshake", "ok": False, "detail": exc.to_dict()})

    if runner_survival:
        surv = _check_runner_survival(cfg.state_dir)
        checks.append({"id": "runner_survival", **surv})
        ok_all = ok_all and bool(surv["ok"])

    return {"ok": ok_all, "checks": checks}


def run_setup(
    cfg: KitConfig,
    *,
    check_only: bool = True,
    yes: bool = False,
    harness: str = "auto",
) -> Dict[str, Any]:
    """9-step idempotent Zero-Touch Bootstrap setup."""
    steps: List[Dict[str, Any]] = []
    roots = detect_steam_roots(cfg.steam_dir)
    bdir = detect_brotato_dir(cfg.game_dir, roots)
    wdir = detect_workshop_dir(bdir, roots)
    udir = resolve_brotato_user_dir(explicit_user_dir=cfg.user_dir, steam_roots=roots)

    # 1. python_env
    steps.append({"id": "python_env", "status": "ok", "detail": sys.executable, "next_action": "", "needs_user": False, "needs_restart": None})

    # 2. steam
    steps.append(
        {
            "id": "steam",
            "status": "ok" if bdir else "fail",
            "detail": str(bdir) if bdir else "Brotato directory not found",
            "next_action": "" if bdir else "Install Brotato via Steam or pass --game-dir",
            "needs_user": not bool(bdir),
            "needs_restart": None,
        }
    )

    # 3. game_initialized
    user_ok = udir.exists()
    steps.append(
        {
            "id": "game_initialized",
            "status": "ok" if user_ok else "todo",
            "detail": str(udir),
            "next_action": "" if user_ok else "Launch Brotato once via Steam so user:// directory is created",
            "needs_user": not user_ok,
            "needs_restart": None,
        }
    )

    # 4. An already deployed bridge does not require a running game to be closed.
    dups = find_duplicate_agent_bridge_mods(bdir, wdir)
    deployed_ver = _read_mod_zip_version(dups[0]) if dups else None
    mod_ok = len(dups) == 1 and deployed_ver == __version__
    running = is_brotato_running()
    needs_close = running and not mod_ok
    steps.append(
        {
            "id": "game_closed",
            "status": "todo" if needs_close else "ok",
            "detail": "Brotato is running" if running else "Brotato is closed",
            "next_action": "Close Brotato before deploying mod" if needs_close else "",
            "needs_user": needs_close,
            "needs_restart": None,
        }
    )

    # 5. mod_deployed (verify BOTH existence AND version == __version__: P0-13)
    local_zip = bdir / "mods" / f"{MOD_ID}.zip" if bdir else None
    local_target = not dups or dups == [local_zip]
    if not mod_ok and not check_only and yes and bdir and not running and local_target:
        deploy_mod(game_dir=bdir, user_dir=udir, port=cfg.port, check_running=False)
        dups = find_duplicate_agent_bridge_mods(bdir, wdir)
        deployed_ver = _read_mod_zip_version(dups[0]) if dups else None
        mod_ok = len(dups) == 1 and deployed_ver == __version__
    deploy_hint = "Run `uv run brotato-kit deploy-mod`"
    if len(dups) > 1:
        deploy_hint = "Back up duplicate bridge archives outside the game and Workshop directories first"
    elif not local_target:
        item = dups[0].parent
        if item.parent == wdir and item.name.isdecimal() and dups[0].name == f"{MOD_ID}.zip":
            deploy_hint = f"Update the existing bridge with `uv run brotato-kit deploy-mod --workshop-item {item.name}`"
        else:
            deploy_hint = "Check the existing custom AgentBridge location before updating"
    steps.append(
        {
            "id": "mod_deployed",
            "status": "ok" if mod_ok else "todo",
            "detail": f"{dups[0]} (v{deployed_ver})" if dups else "LocalAI-AgentBridge.zip not deployed",
            "next_action": "" if mod_ok else f"{deploy_hint} (expected v{__version__}, found v{deployed_ver})",
            "needs_user": not mod_ok,
            "needs_restart": "game" if not mod_ok else None,
        }
    )

    # 6. duplicate_mods
    dup_ok = len(dups) <= 1
    steps.append(
        {
            "id": "duplicate_mods",
            "status": "ok" if dup_ok else "fail",
            "detail": [str(p) for p in dups],
            "next_action": "" if dup_ok else "Back up duplicate LocalAI-AgentBridge.zip files outside the loader directories",
            "needs_user": not dup_ok,
            "needs_restart": None,
        }
    )

    # 7. harness_config (only modifies user config when explicitly requested with --yes & harness=antigravity)
    h_status = "ok"
    h_detail = f"harness={harness} (project-scoped .mcp.json/.cursor/mcp.json ready)"
    h_next = ""
    h_restart = None
    if harness == "antigravity" and not cfg.project_root:
        h_status = "fail"
        h_detail = "Cannot locate the Brotato Agent Kit project"
        h_next = "Run setup from the cloned project directory"
    elif harness == "antigravity":
        agy_cfg = Path.home() / ".gemini" / "config" / "mcp_config.json"
        h_detail = str(agy_cfg)
        try:
            merge = merge_user_json_mcp_config(agy_cfg, cfg.project_root, check_only=check_only or not yes)
            if merge["updated"]:
                h_detail = f"Merged brotato-* into {agy_cfg}"
                h_restart = "harness"
            elif merge["changed"]:
                h_status = "todo"
                h_next = "Run `uv run brotato-kit setup --harness antigravity --yes` to merge brotato-* into ~/.gemini/config/mcp_config.json"
        except KitError as exc:
            h_status = "fail"
            h_detail = exc.message
            h_next = exc.hint or "Check the JSON structure before retrying setup."
    steps.append({"id": "harness_config", "status": h_status, "detail": h_detail, "next_action": h_next, "needs_user": h_status != "ok", "needs_restart": h_restart})

    # 8. rag_lite_index
    lite = LiteRAGEngine(cfg.cache_dir)
    if not lite.is_index_valid() and not check_only:
        lite.build_index()
    rag_ok = lite.is_index_valid()
    steps.append(
        {
            "id": "rag_lite_index",
            "status": "ok" if rag_ok else "todo",
            "detail": str(lite.db_path),
            "next_action": "" if rag_ok else "Run `uv run brotato-kit rag build`",
            "needs_user": False,
            "needs_restart": None,
        }
    )

    # 9. game_reachable
    reachable = False
    reach_detail = "Not connected"
    reach_next = "Launch Brotato via `brotato-kit launch`"
    c = AgentBridgeClient(host=cfg.host, port=cfg.port, user_dir=udir)
    try:
        hs = c.connect(max_retries=1)
        reachable = hs.get("mod_version") == __version__
        reach_detail = f"Connected (protocol={hs.get('protocol')}, mod={hs.get('mod_version')})"
        reach_next = f"Restart Brotato with AgentBridge v{__version__}. Check for an older Workshop copy."
        c.close()
    except KitError as exc:
        reach_detail = str(exc)
        if running:
            reach_next = ("Check logs/modloader.log for disabled mods, missing ZIPs or script errors. "
                          "Steam may ignore mods/. See docs/DEPENDENCIES.md for --workshop-item.")
    steps.append(
        {
            "id": "game_reachable",
            "status": "ok" if reachable else "todo",
            "detail": reach_detail,
            "next_action": "" if reachable else reach_next,
            "needs_user": not reachable,
            "needs_restart": "game" if not reachable else None,
        }
    )

    ready = all(s["status"] == "ok" for s in steps)
    return {"ready": ready, "steps": steps}

"""CLI entrypoint for detached runner subprocess (`python -m brotato_kit.runner`)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from ..config import load_config
from ..paths import resolve_brotato_user_dir
from ..protocol import AgentBridgeClient
from .engine import AutonomousRunner
from .job_manager import JobManager, atomic_write_json


def _run_dummy_survival(job_id: str, state_dir: Path, duration_sec: float) -> int:
    """Dummy heartbeat job used by `brotato-kit doctor --runner-survival`."""
    jm = JobManager(state_dir)
    jm.verify_and_refresh_lock(job_id, os.getpid())
    end_t = time.monotonic() + duration_sec
    try:
        while time.monotonic() < end_t and not jm.stop_file(job_id).exists():
            p = jm.job_path(job_id)
            data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schema": 1, "job_id": job_id}
            data["status"] = "running"
            data["pid"] = os.getpid()
            data["heartbeat_at"] = datetime.now(timezone.utc).isoformat()
            atomic_write_json(p, data)
            jm.refresh_lock(job_id, os.getpid())
            time.sleep(0.3)
        p = jm.job_path(job_id)
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schema": 1, "job_id": job_id}
        data["status"] = "stopped" if jm.stop_file(job_id).exists() else "completed"
        data["heartbeat_at"] = datetime.now(timezone.utc).isoformat()
        atomic_write_json(p, data)
        return 0
    finally:
        jm.release_lock(job_id)


def main() -> int:
    parser = argparse.ArgumentParser(prog="brotato_kit.runner")
    parser.add_argument("--job", required=True)
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("--dummy-survival", type=float, default=0.0)
    args = parser.parse_args()

    state_dir = Path(args.state_dir)
    if args.dummy_survival > 0:
        return _run_dummy_survival(args.job, state_dir, args.dummy_survival)

    cfg = load_config(cli_overrides={"state_dir": str(state_dir)})
    jm = JobManager(state_dir)
    job_data = json.loads(jm.job_path(args.job).read_text(encoding="utf-8"))
    params = job_data.get("params") or {}
    user_dir = resolve_brotato_user_dir(explicit_user_dir=cfg.user_dir)
    client = AgentBridgeClient(
        host=cfg.host,
        port=cfg.port,
        client_id=f"runner-{args.job}",
        user_dir=user_dir,
        is_controller=False,
    )
    runner = AutonomousRunner(job_id=args.job, state_dir=state_dir, client=client, params=params)
    return runner.run()


if __name__ == "__main__":
    sys.exit(main())

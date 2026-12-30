"""Detached runner job lifecycle manager with parent-side O_EXCL lock, safe atomic writes, and clean stop."""

from __future__ import annotations

import json
import os
import re
import secrets
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..errors import E_BAD_REQUEST, JOB_NOT_FOUND, RUNNER_ACTIVE, KitError

HEARTBEAT_INTERVAL_SEC = 2.0
STALE_HEARTBEAT_SEC = 15.0
STOP_WAIT_SEC = 10.0


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _age_sec(iso_ts: str) -> float:
    try:
        dt = datetime.fromisoformat(iso_ts)
        return (datetime.now(timezone.utc) - dt).total_seconds()
    except Exception:
        return 1e9


def atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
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


class JobManager:
    def __init__(self, state_dir: Path) -> None:
        self.state_dir = state_dir
        self.jobs_dir = state_dir / "jobs"
        self.lock_path = state_dir / "runner.lock"

    def _read_lock(self) -> Optional[Dict[str, Any]]:
        if not self.lock_path.exists():
            return None
        try:
            return json.loads(self.lock_path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def get_active_lock(self) -> Optional[Dict[str, Any]]:
        lk = self._read_lock()
        if lk is None:
            return None
        if _age_sec(str(lk.get("heartbeat_at", ""))) <= STALE_HEARTBEAT_SEC:
            return lk
        # Clean stale lock only if still the same job_id
        stale_jid = lk.get("job_id")
        lk2 = self._read_lock()
        if lk2 and lk2.get("job_id") == stale_jid and _age_sec(str(lk2.get("heartbeat_at", ""))) > STALE_HEARTBEAT_SEC:
            self.lock_path.unlink(missing_ok=True)
        return None

    def acquire_lock(self, job_id: str, pid: int) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        active = self.get_active_lock()
        if active is not None:
            raise KitError(
                RUNNER_ACTIVE,
                f"Runner job `{active.get('job_id')}` is already active",
                "Check `get_runner_status` or call `stop_session` first.",
                {"job_id": active.get("job_id")},
            )
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        try:
            fd = os.open(str(self.lock_path), flags)
        except FileExistsError as exc:
            raise KitError(RUNNER_ACTIVE, "Runner lock contention detected", "Retry or inspect runner status.") from exc
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"pid": pid, "job_id": job_id, "heartbeat_at": _iso_now()}, f)

    def verify_and_refresh_lock(self, job_id: str, pid: int) -> None:
        """Called by child runner: verify parent-acquired lock belongs to this job_id (or acquire if standalone)."""
        lk = self._read_lock()
        if lk is None:
            self.acquire_lock(job_id, pid)
            return
        if lk.get("job_id") != job_id:
            raise KitError(RUNNER_ACTIVE, f"Lock owned by another job `{lk.get('job_id')}`", "Abort duplicate runner.")
        atomic_write_json(self.lock_path, {"pid": pid, "job_id": job_id, "heartbeat_at": _iso_now()})

    def refresh_lock(self, job_id: str, pid: int) -> None:
        atomic_write_json(self.lock_path, {"pid": pid, "job_id": job_id, "heartbeat_at": _iso_now()})

    def release_lock(self, job_id: str) -> None:
        lk = self._read_lock()
        if lk and lk.get("job_id") == job_id:
            self.lock_path.unlink(missing_ok=True)

    def _job_file(self, job_id: str, suffix: str) -> Path:
        if not isinstance(job_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", job_id):
            raise KitError(E_BAD_REQUEST, "Invalid job_id", "Use the job_id returned by start_session.")
        path = self.jobs_dir / f"{job_id}.{suffix}"
        if path.is_symlink() or (os.name == "nt" and re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[1-9]", job_id, re.I)):
            raise KitError(E_BAD_REQUEST, "Invalid job file")
        return path

    def job_path(self, job_id: str) -> Path:
        return self._job_file(job_id, "json")

    def stop_file(self, job_id: str) -> Path:
        return self._job_file(job_id, "stop")

    def start_job(
        self,
        params: Dict[str, Any],
        *,
        dummy_survival_sec: float = 0.0,
    ) -> Dict[str, Any]:
        job_id = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
        # Parent acquires O_EXCL lock BEFORE Popen to eliminate spawn race window (P0-7)
        self.acquire_lock(job_id, os.getpid())

        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.jobs_dir / f"{job_id}.log"
        cmd = [sys.executable, "-m", "brotato_kit.runner", "--job", job_id, "--state-dir", str(self.state_dir)]
        if dummy_survival_sec > 0:
            cmd.extend(["--dummy-survival", str(dummy_survival_sec)])

        now = _iso_now()
        initial_state = {
            "schema": 1,
            "job_id": job_id,
            "status": "starting",
            "pid": 0,
            "detach": "full",
            "created_at": now,
            "heartbeat_at": now,
            "params": params,
            "progress": {"run": 0, "wave": 0, "hp": 0, "gold": 0},
            "strategy_version": "",
            "result": None,
            "error": None,
            "log_path": str(log_path),
        }
        atomic_write_json(self.job_path(job_id), initial_state)

        detach_mode = "full"
        log_f = log_path.open("a", encoding="utf-8")
        try:
            kwargs: Dict[str, Any] = {
                "stdin": subprocess.DEVNULL,
                "stdout": log_f,
                "stderr": subprocess.STDOUT,
                "close_fds": True,
            }
            if sys.platform == "win32":
                DETACHED_PROCESS = 0x00000008
                CREATE_NEW_PROCESS_GROUP = 0x00000200
                CREATE_BREAKAWAY_FROM_JOB = 0x01000000
                try:
                    proc = subprocess.Popen(
                        cmd,
                        creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB,
                        **kwargs,
                    )
                except OSError:
                    detach_mode = "best_effort"
                    proc = subprocess.Popen(
                        cmd,
                        creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                        **kwargs,
                    )
            else:
                proc = subprocess.Popen(cmd, start_new_session=True, **kwargs)
        except Exception:
            log_f.close()
            self.release_lock(job_id)
            raise
        finally:
            log_f.close()

        initial_state["pid"] = proc.pid
        initial_state["detach"] = detach_mode
        atomic_write_json(self.job_path(job_id), initial_state)
        self.refresh_lock(job_id, proc.pid)
        return initial_state

    def _load_job_readonly(self, path: Path) -> Dict[str, Any]:
        """Read-only status load: marks stale running job as `orphaned` in returned dict without mutating disk."""
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("status") in ("starting", "running", "stopping"):
            if _age_sec(str(data.get("heartbeat_at", ""))) > STALE_HEARTBEAT_SEC:
                data["status"] = "orphaned"
        return data

    def get_status(self, job_id: Optional[str] = None) -> Dict[str, Any]:
        if job_id is not None:
            p = self.job_path(job_id)
            if not p.exists():
                raise KitError(JOB_NOT_FOUND, f"Job `{job_id}` not found", "Call `get_runner_status()` without job_id to list recent jobs.")
            return self._load_job_readonly(p)

        if not self.jobs_dir.exists():
            return {"jobs": []}
        records = (p for p in self.jobs_dir.glob("*.json") if not p.is_symlink())
        files = sorted(records, key=lambda p: p.stat().st_mtime, reverse=True)[:5]
        summaries: List[Dict[str, Any]] = []
        for f in files:
            try:
                j = self._load_job_readonly(f)
                summaries.append(
                    {
                        "job_id": j.get("job_id"),
                        "status": j.get("status"),
                        "pid": j.get("pid"),
                        "progress": j.get("progress"),
                        "heartbeat_at": j.get("heartbeat_at"),
                    }
                )
            except Exception:
                continue
        return {"jobs": summaries}

    def stop_job(self, job_id: str, *, wait_sec: float = STOP_WAIT_SEC) -> Dict[str, Any]:
        st = self.get_status(job_id)
        if st.get("status") in ("completed", "failed", "stopped", "orphaned"):
            return st

        self.stop_file(job_id).write_text(_iso_now(), encoding="utf-8")
        deadline = time.monotonic() + wait_sec
        while time.monotonic() < deadline:
            cur = self.get_status(job_id)
            if cur.get("status") in ("completed", "failed", "stopped", "orphaned"):
                return cur
            time.sleep(0.25)

        # Re-read both records after waiting. A finished job may already have handed off the lock.
        st = self.get_status(job_id)
        if st.get("status") in ("completed", "failed", "stopped", "orphaned"):
            return st
        pid = int(st.get("pid") or 0)
        lock = self.get_active_lock() or {}
        if (st.get("job_id") != job_id or lock.get("job_id") != job_id or lock.get("pid") != pid
                or pid <= 1 or pid == os.getpid()):
            raise KitError(E_BAD_REQUEST, "Cannot confirm runner ownership", "Check get_runner_status before retrying.")
        try:
            if sys.platform == "win32":
                res = subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
                killed = res.returncode == 0
            else:
                os.kill(pid, signal.SIGKILL)
                killed = True
        except (OSError, subprocess.TimeoutExpired):
            killed = False

        if killed:
            st["status"] = "stopped"
            st["heartbeat_at"] = _iso_now()
            atomic_write_json(self.job_path(job_id), st)
            self.release_lock(job_id)
        else:
            st["status"] = "stopping"
            st["error"] = {"code": "E_INTERNAL", "message": f"Failed to terminate PID {pid}"}
        return st

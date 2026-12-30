"""AgentBridge Protocol v1 client (pure Python stdlib: socket, threading, collections.deque)."""

from __future__ import annotations

import json
import os
import secrets
import socket
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, Optional, Tuple

from . import PROTOCOL_VERSION
from .errors import (
    E_AUTH,
    E_INVALID_STATE,
    E_LEASE_HELD,
    E_LEASE_REQUIRED,
    E_PROTOCOL_VERSION,
    GAME_NOT_RUNNING,
    GAME_UNREACHABLE,
    RUNNER_ACTIVE,
    SETUP_REQUIRED,
    KitError,
)


MAX_LINE_BYTES = 1_048_576
EVENT_QUEUE_MAXLEN = 256
STALE_ID_TTL_SEC = 30.0
DEFAULT_REQ_TIMEOUT = 5.0


class _PendingSlot:
    __slots__ = ("event", "response", "error")

    def __init__(self) -> None:
        self.event = threading.Event()
        self.response: Optional[Dict[str, Any]] = None
        self.error: Optional[KitError] = None


def read_discovery_file(user_dir: Path) -> Optional[Dict[str, Any]]:
    """Read user://agent_bridge.json written by LocalAI-AgentBridge v0.5.5+."""
    p = user_dir / "agent_bridge.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


class AgentBridgeClient:
    """
    Thread-safe NDJSON client for AgentBridge Protocol v1.
    - Single background reader thread demultiplexes `id` responses vs `event` frames.
    - `seq` is monotonically incremented per `client_id` and reused on retry.
    - Events are hints only; consumers must re-sync via `get_state` if `events_dropped > 0` or reconnected.
    """

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 18888,
        token: str = "",
        client_id: Optional[str] = None,
        user_dir: Optional[Path] = None,
        is_controller: bool = True,
    ) -> None:
        self.host = host
        self.port = port
        self.token = token
        self.user_dir = user_dir
        self.is_controller = is_controller
        self.client_id = client_id or f"controller-{os.getpid()}-{int(time.time())}"

        self._sock: Optional[socket.socket] = None
        self._send_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._reader_thread: Optional[threading.Thread] = None
        self._connected = False

        self._pending: Dict[str, _PendingSlot] = {}
        self._stale_ids: Dict[str, float] = {}
        self._events: Deque[Dict[str, Any]] = deque(maxlen=EVENT_QUEUE_MAXLEN)
        self.events_dropped: int = 0
        self.reconnect_count: int = 0

        self._seq: int = 0
        self._lease_id: Optional[str] = None
        self._lease_expires_mono: float = 0.0
        self.handshake_info: Dict[str, Any] = {}

    def _refresh_discovery(self) -> None:
        if self.user_dir is None:
            return
        info = read_discovery_file(self.user_dir)
        if info:
            if info.get("port"):
                self.port = int(info["port"])
            if info.get("token"):
                self.token = str(info["token"])

    def connect(self, *, max_retries: int = 1, base_delay: float = 0.2) -> Dict[str, Any]:
        """Connect, perform 3s auth handshake + protocol version negotiation."""
        last_err: Optional[KitError] = None
        for attempt in range(max(1, max_retries)):
            self._refresh_discovery()
            try:
                self._open_and_auth()
                return dict(self.handshake_info)
            except KitError as exc:
                last_err = exc
                if exc.code in (E_AUTH, E_PROTOCOL_VERSION, SETUP_REQUIRED):
                    raise
                if attempt + 1 < max_retries:
                    time.sleep(base_delay * (2**attempt))
        assert last_err is not None
        raise last_err

    def _open_and_auth(self) -> None:
        self.close()
        try:
            sock = socket.create_connection((self.host, self.port), timeout=3.0)
            sock.settimeout(0.5)
        except ConnectionRefusedError as exc:
            raise KitError(
                GAME_NOT_RUNNING,
                f"Cannot connect to Brotato AgentBridge at {self.host}:{self.port}",
                "Start Brotato via `brotato-kit launch` or run `uv run brotato-kit setup`.",
            ) from exc
        except OSError as exc:
            raise KitError(
                GAME_UNREACHABLE,
                f"Network error connecting to {self.host}:{self.port}: {exc}",
                "Verify Brotato is running and LocalAI-AgentBridge v0.5.5+ is loaded.",
            ) from exc

        with self._state_lock:
            self._sock = sock
            self._connected = True
            self._events.clear()
        self._reader_thread = threading.Thread(target=self._reader_loop, args=(sock,), daemon=True)
        self._reader_thread.start()

        try:
            data = self._raw_request(
                "auth",
                {
                    "token": self.token,
                    "client_id": self.client_id,
                    "protocol": {"min": PROTOCOL_VERSION, "max": PROTOCOL_VERSION},
                },
                timeout=3.0,
            )
        except KitError:
            self.close()
            raise

        with self._state_lock:
            self.handshake_info = data
            self.reconnect_count += 1

    def close(self) -> None:
        with self._state_lock:
            sock = self._sock
            self._sock = None
            self._connected = False
            self._lease_id = None
            self._lease_expires_mono = 0.0
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        if self._reader_thread and self._reader_thread is not threading.current_thread():
            self._reader_thread.join(timeout=1.0)

    def _fail_all_pending(self, err: KitError) -> None:
        with self._state_lock:
            slots = list(self._pending.values())
            self._pending.clear()
            self._events.clear()
            self._connected = False
        for s in slots:
            s.error = err
            s.event.set()

    def _reader_loop(self, sock: socket.socket) -> None:
        buf = b""
        try:
            while True:
                try:
                    chunk = sock.recv(65536)
                except socket.timeout:
                    with self._state_lock:
                        if not self._connected:
                            break
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    raw_line, buf = buf.split(b"\n", 1)
                    if not raw_line.strip():
                        continue
                    try:
                        msg = json.loads(raw_line.decode("utf-8"))
                    except Exception:
                        continue
                    if not isinstance(msg, dict):
                        continue

                    if "id" in msg and msg["id"]:
                        rid = str(msg["id"])
                        with self._state_lock:
                            slot = self._pending.pop(rid, None)
                            self._prune_stale_ids_unlocked()
                            if slot is None and rid in self._stale_ids:
                                continue
                        if slot is not None:
                            slot.response = msg
                            slot.event.set()
                    elif "event" in msg:
                        with self._state_lock:
                            if len(self._events) == self._events.maxlen:
                                self.events_dropped += 1
                            self._events.append(msg)
        finally:
            self._fail_all_pending(
                KitError(
                    GAME_UNREACHABLE,
                    "Disconnected from Brotato AgentBridge",
                    "Check if Brotato is still running; client will reconnect on next request.",
                )
            )

    def _prune_stale_ids_unlocked(self) -> None:
        now = time.monotonic()
        expired = [k for k, ts in self._stale_ids.items() if ts <= now]
        for k in expired:
            self._stale_ids.pop(k, None)

    def pop_event(self) -> Optional[Dict[str, Any]]:
        with self._state_lock:
            if self._events:
                return self._events.popleft()
            return None

    def _ensure_connected(self) -> None:
        with self._state_lock:
            ok = self._connected and self._sock is not None
        if not ok:
            self.connect(max_retries=2)

    def _raw_request(
        self,
        cmd: str,
        args: Optional[Dict[str, Any]] = None,
        *,
        lease: Optional[str] = None,
        seq: Optional[int] = None,
        timeout: float = DEFAULT_REQ_TIMEOUT,
    ) -> Dict[str, Any]:
        req_id = secrets.token_hex(8)
        payload: Dict[str, Any] = {
            "v": PROTOCOL_VERSION,
            "id": req_id,
            "cmd": cmd,
            "args": args or {},
        }
        if lease is not None:
            payload["lease"] = lease
        if seq is not None:
            payload["seq"] = seq

        encoded = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        if len(encoded) > MAX_LINE_BYTES:
            raise KitError("E_TOO_LARGE", "Request exceeds 1 MB limit", "Reduce payload size.")

        slot = _PendingSlot()
        with self._state_lock:
            sock = self._sock
            if sock is None or not self._connected:
                raise KitError(GAME_UNREACHABLE, "Not connected to AgentBridge", "Reconnect and retry.")
            self._pending[req_id] = slot

        try:
            with self._send_lock:
                sock.sendall(encoded)
        except OSError as exc:
            with self._state_lock:
                self._pending.pop(req_id, None)
            raise KitError(GAME_UNREACHABLE, f"Send failed: {exc}", "Verify Brotato is running.") from exc

        if not slot.event.wait(timeout=timeout):
            with self._state_lock:
                self._pending.pop(req_id, None)
                self._stale_ids[req_id] = time.monotonic() + STALE_ID_TTL_SEC
            raise KitError(GAME_UNREACHABLE, f"Timed out waiting for response to `{cmd}` ({timeout}s)", "Retry or check game responsiveness.")

        if slot.error is not None:
            raise slot.error
        assert slot.response is not None
        if not slot.response.get("ok"):
            err = slot.response.get("error") or {}
            raise KitError(
                str(err.get("code", "E_INTERNAL")),
                str(err.get("message", "Command failed")),
                str(err.get("hint", "")),
                err.get("details"),
            )
        data = slot.response.get("data") or {}
        # Some v1 operations (notably run_control/start) wrap game errors in a successful RPC.
        if isinstance(data, dict) and data.get("ok") is False:
            reason = data.get("error") or data.get("reason") or "Game rejected the action"
            raise KitError(E_INVALID_STATE, f"{cmd}: {reason}", "Check game state and arguments.", data)
        return data

    def read(self, cmd: str, args: Optional[Dict[str, Any]] = None, *, timeout: float = DEFAULT_REQ_TIMEOUT) -> Dict[str, Any]:
        """Execute a read-only command (no lease/seq required)."""
        self._ensure_connected()
        try:
            return self._raw_request(cmd, args, timeout=timeout)
        except KitError as exc:
            if exc.code == GAME_UNREACHABLE:
                self.connect(max_retries=2)
                return self._raw_request(cmd, args, timeout=timeout)
            raise

    def acquire_control(self, ttl_ms: int = 10000) -> str:
        """Acquire write control lease; maps runner-* holder to RUNNER_ACTIVE for controllers."""
        self._ensure_connected()
        try:
            data = self._raw_request("acquire_control", {"ttl_ms": ttl_ms})
        except KitError as exc:
            if exc.code == E_LEASE_HELD and self.is_controller:
                holder = (exc.details or {}).get("holder", "")
                if str(holder).startswith("runner-"):
                    job_id = str(holder).removeprefix("runner-")
                    raise KitError(
                        RUNNER_ACTIVE,
                        f"Autonomous runner job `{job_id}` currently holds control",
                        "Use `get_runner_status` or `stop_session` before manual write actions.",
                        {"job_id": job_id, "holder": holder},
                    ) from exc
            raise
        lease = str(data["lease"])
        with self._state_lock:
            self._lease_id = lease
            self._lease_expires_mono = time.monotonic() + ttl_ms / 1000.0
        return lease

    def release_control(self) -> None:
        with self._state_lock:
            lease = self._lease_id
            self._lease_id = None
            self._lease_expires_mono = 0.0
        if lease and self._connected:
            try:
                self._raw_request("release_control", {}, lease=lease, timeout=2.0)
            except KitError:
                pass

    def _ensure_lease(self, ttl_ms: int = 10000) -> str:
        with self._state_lock:
            if self._lease_id and (self._lease_expires_mono - time.monotonic()) > 1.0:
                return self._lease_id
        return self.acquire_control(ttl_ms=ttl_ms)

    def write(
        self,
        cmd: str,
        args: Optional[Dict[str, Any]] = None,
        *,
        timeout: float = DEFAULT_REQ_TIMEOUT,
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        """
        Execute a state-mutating command with automatic lease acquisition and
        client_id-scoped monotonic `seq` reused across reconnect retries (preventing double-buy).
        """
        with self._state_lock:
            self._seq += 1
            seq = self._seq

        last_err: Optional[KitError] = None
        for attempt in range(max(1, max_retries)):
            self._ensure_connected()
            lease = self._ensure_lease()
            try:
                res = self._raw_request(cmd, args, lease=lease, seq=seq, timeout=timeout)
                with self._state_lock:
                    self._lease_expires_mono = time.monotonic() + 10.0
                return res
            except KitError as exc:
                last_err = exc
                if exc.code in (E_LEASE_REQUIRED, GAME_UNREACHABLE) and attempt + 1 < max_retries:
                    with self._state_lock:
                        self._lease_id = None
                        self._lease_expires_mono = 0.0
                    if exc.code == GAME_UNREACHABLE:
                        self.connect(max_retries=2)
                    continue
                if exc.code == E_LEASE_HELD and self.is_controller:
                    holder = (exc.details or {}).get("holder", "")
                    if str(holder).startswith("runner-"):
                        job_id = str(holder).removeprefix("runner-")
                        raise KitError(
                            RUNNER_ACTIVE,
                            f"Autonomous runner job `{job_id}` currently holds control",
                            "Use `get_runner_status` or `stop_session` before manual write actions.",
                            {"job_id": job_id, "holder": holder},
                        ) from exc
                raise
        assert last_err is not None
        raise last_err

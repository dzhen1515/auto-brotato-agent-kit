"""In-process Fake Game Server implementing AgentBridge Protocol v1 for offline testing."""

from __future__ import annotations

import json
import secrets
import socket
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional


MAX_LINE_BYTES = 1_048_576
MAX_CONNECTIONS = 4
SEQ_CACHE_SIZE = 64


class FakeGameServer:
    """Thread-based TCP NDJSON server implementing AgentBridge Protocol v1."""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        token: Optional[str] = None,
        protocol_version: int = 1,
        mod_version: str = "0.5.7",
        game_version: str = "1.2.0.4",
        user_dir: Optional[Path] = None,
    ) -> None:
        self.host = host
        self.requested_port = port
        self.port = 0
        self.token = token or secrets.token_hex(32)
        self.protocol_version = protocol_version
        self.mod_version = mod_version
        self.game_version = game_version
        self.user_dir = user_dir

        self._sock: Optional[socket.socket] = None
        self._stop = threading.Event()
        self._accept_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._active_conns: List[socket.socket] = []

        # Lease state: {lease_id, client_id, expires_at_mono, sock}
        self._lease: Optional[Dict[str, Any]] = None
        # client_id -> OrderedDict[seq, response_dict]
        self._seq_cache: Dict[str, OrderedDict[int, Dict[str, Any]]] = {}
        self._client_max_seq: Dict[str, int] = {}

        # Mutable fake game state
        self.phase = "shop"
        self.wave = 5
        self.gold = 200
        self.reroll_cost = 10
        self.env_capabilities: Dict[str, Any] = {
            "max_weapons": 6,
            "dlc_ids": [],
            "loaded_mods": [{"id": "LocalAI-AgentBridge", "version": mod_version}],
            "items_hash": "0123456789abcdef",
            "characters_hash": "fedcba9876543210",
        }
        self.threat_config: Dict[str, Any] = {
            "aggression": 0.45,
            "greed": 0.60,
            "tree_priority": 0.40,
            "kite_radius": 260.0,
            "prefer_stationary": False,
            "small_mob_ignore": 0.70,
            "mat_major_threat_limit": 4.5,
            "stationary_threat_limit": 3.2,
            "prefer_perimeter": False,
        }
        self.shop_slots: List[Dict[str, Any]] = [
            {"slot": 0, "item_id": "item_padding", "price": 80, "locked": False, "bought": False},
            {"slot": 1, "item_id": "item_turret", "price": 45, "locked": False, "bought": False},
            {"slot": 2, "item_id": "weapon_wrench_1", "price": 30, "locked": False, "bought": False},
            {"slot": 3, "item_id": "item_piggy_bank", "price": 50, "locked": False, "bought": False},
        ]
        self.weapons: List[Dict[str, Any]] = [
            {"index": 0, "id": "weapon_wrench_1", "tier": 1},
            {"index": 1, "id": "weapon_wrench_1", "tier": 1},
        ]
        self.buy_counter = 0

    def start(self) -> "FakeGameServer":
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.host, self.requested_port))
        self._sock.listen(8)
        self._sock.settimeout(0.2)
        self.port = self._sock.getsockname()[1]

        if self.user_dir is not None:
            self.user_dir.mkdir(parents=True, exist_ok=True)
            info = {
                "port": self.port,
                "token": self.token,
                "protocol": self.protocol_version,
                "mod_version": self.mod_version,
                "game_version": self.game_version,
                "pid": 99999,
                "started_at": "2026-11-28T00:00:00Z",
            }
            (self.user_dir / "agent_bridge.json").write_text(json.dumps(info), encoding="utf-8")

        self._accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._accept_thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        with self._lock:
            for c in list(self._active_conns):
                try:
                    c.close()
                except OSError:
                    pass
            self._active_conns.clear()
        if self._accept_thread:
            self._accept_thread.join(timeout=2.0)

    def broadcast_event(self, event_name: str, data: Dict[str, Any]) -> None:
        line = (json.dumps({"v": 1, "event": event_name, "data": data}) + "\n").encode("utf-8")
        with self._lock:
            for c in list(self._active_conns):
                try:
                    c.sendall(line)
                except OSError:
                    pass

    def _accept_loop(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with self._lock:
                if len(self._active_conns) >= MAX_CONNECTIONS:
                    err = {"v": 1, "id": "", "ok": False, "error": {"code": "E_BUSY", "message": "Max connections reached", "hint": "Close unused clients"}}
                    try:
                        conn.sendall((json.dumps(err) + "\n").encode("utf-8"))
                    except OSError:
                        pass
                    conn.close()
                    continue
                self._active_conns.append(conn)
            threading.Thread(target=self._handle_conn, args=(conn,), daemon=True).start()

    def _release_lease_for_sock(self, conn: socket.socket) -> None:
        with self._lock:
            if self._lease and self._lease.get("sock") is conn:
                self._lease = None

    def _handle_conn(self, conn: socket.socket) -> None:
        authed = False
        client_id = ""
        conn.settimeout(3.0)
        buf = b""
        try:
            while not self._stop.is_set():
                try:
                    chunk = conn.recv(65536)
                except socket.timeout:
                    if not authed:
                        break
                    continue
                if not chunk:
                    break
                buf += chunk
                if len(buf) > MAX_LINE_BYTES and b"\n" not in buf:
                    resp = {"v": 1, "id": "", "ok": False, "error": {"code": "E_TOO_LARGE", "message": "Line exceeds 1MB", "hint": "Reduce payload"}}
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                    break
                while b"\n" in buf:
                    raw_line, buf = buf.split(b"\n", 1)
                    if len(raw_line) > MAX_LINE_BYTES:
                        resp = {"v": 1, "id": "", "ok": False, "error": {"code": "E_TOO_LARGE", "message": "Line exceeds 1MB", "hint": "Reduce payload"}}
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                        return
                    if not raw_line.strip():
                        continue
                    try:
                        req = json.loads(raw_line.decode("utf-8"))
                    except Exception:
                        resp = {"v": 1, "id": "", "ok": False, "error": {"code": "E_BAD_REQUEST", "message": "Invalid JSON", "hint": "Send valid NDJSON"}}
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                        continue

                    req_id = str(req.get("id", ""))[:64]
                    cmd = req.get("cmd", "")
                    args = req.get("args") or {}

                    if not authed:
                        if cmd != "auth":
                            resp = self._err(req_id, "E_AUTH", "First message must be auth", "Send auth with token")
                            conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                            return
                        if args.get("token") != self.token:
                            resp = self._err(req_id, "E_AUTH", "Invalid token", "Read token from agent_bridge.json")
                            conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                            return
                        proto = args.get("protocol") or {}
                        pmin, pmax = int(proto.get("min", 1)), int(proto.get("max", 1))
                        if not (pmin <= self.protocol_version <= pmax):
                            resp = self._err(req_id, "E_PROTOCOL_VERSION", "Protocol mismatch", "Run brotato-kit deploy-mod")
                            conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                            return
                        authed = True
                        client_id = str(args.get("client_id", "unknown"))
                        conn.settimeout(0.5)
                        resp = self._ok(
                            req_id,
                            {
                                "protocol": self.protocol_version,
                                "mod_version": self.mod_version,
                                "game_version": self.game_version,
                                "env_capabilities": self.env_capabilities,
                            },
                        )
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                        continue

                    resp = self._dispatch(conn, client_id, req_id, cmd, args, req.get("lease"), req.get("seq"))
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
        except OSError:
            pass
        finally:
            self._release_lease_for_sock(conn)
            with self._lock:
                if conn in self._active_conns:
                    self._active_conns.remove(conn)
            try:
                conn.close()
            except OSError:
                pass

    @staticmethod
    def _ok(req_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        return {"v": 1, "id": req_id, "ok": True, "data": data}

    @staticmethod
    def _err(req_id: str, code: str, message: str, hint: str = "", details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        err: Dict[str, Any] = {"code": code, "message": message, "hint": hint}
        if details:
            err["details"] = details
        return {"v": 1, "id": req_id, "ok": False, "error": err}

    def _active_lease_unlocked(self) -> Optional[Dict[str, Any]]:
        if self._lease and time.monotonic() >= self._lease["expires_at_mono"]:
            self._lease = None
        return self._lease

    def _dispatch(
        self,
        conn: socket.socket,
        client_id: str,
        req_id: str,
        cmd: str,
        args: Dict[str, Any],
        lease: Optional[str],
        seq: Optional[int],
    ) -> Dict[str, Any]:
        # Read-only commands
        if cmd == "ping":
            return self._ok(
                req_id,
                {
                    "protocol": self.protocol_version,
                    "mod_version": self.mod_version,
                    "game_version": self.game_version,
                    "phase": self.phase,
                    "env_capabilities": self.env_capabilities,
                },
            )
        if cmd == "get_state":
            return self._ok(
                req_id,
                {
                    "phase": self.phase,
                    "player": {
                        "wave": self.wave,
                        "gold": self.gold,
                        "hp": 45,
                        "max_hp": 50,
                        "character": {"id": "character_streamer", "name": "Streamer"},
                        "stats": {"stat_max_hp": 50, "stat_armor": 8, "stat_speed": 15, "stat_dodge": 20},
                        "weapons": self.weapons,
                    },
                    "shop": {"reroll_cost": self.reroll_cost, "slots": self.shop_slots},
                    "progress": {"cleared_d5_count": 49, "total_characters": 50, "pending_d5": [{"id": "character_streamer", "name": "Streamer"}]},
                    "env_capabilities": self.env_capabilities,
                },
            )
        if cmd == "inspect_game":
            return self._ok(req_id, {"target": args.get("target", "scene"), "nodes": [{"name": "root", "class": "Viewport", "child_count": 3}], "truncated": False})

        # Lease management
        if cmd == "acquire_control":
            ttl_ms = max(1000, min(30000, int(args.get("ttl_ms", 10000))))
            with self._lock:
                cur = self._active_lease_unlocked()
                if cur is not None and cur["client_id"] != client_id:
                    rem = max(0, int((cur["expires_at_mono"] - time.monotonic()) * 1000))
                    return self._err(req_id, "E_LEASE_HELD", "Control lease held by another client", f"Retry in {rem}ms", {"holder": cur["client_id"], "expires_in_ms": rem})
                lid = secrets.token_hex(12)
                exp = time.monotonic() + ttl_ms / 1000.0
                self._lease = {"lease": lid, "client_id": client_id, "expires_at_mono": exp, "sock": conn}
                return self._ok(req_id, {"lease": lid, "expires_at_ms": int(time.time() * 1000) + ttl_ms})

        if cmd == "renew_control":
            ttl_ms = max(1000, min(30000, int(args.get("ttl_ms", 10000))))
            with self._lock:
                cur = self._active_lease_unlocked()
                if cur is None or cur["lease"] != lease:
                    return self._err(req_id, "E_LEASE_REQUIRED", "Valid lease required", "Call acquire_control")
                cur["expires_at_mono"] = time.monotonic() + ttl_ms / 1000.0
                return self._ok(req_id, {"lease": cur["lease"], "expires_at_ms": int(time.time() * 1000) + ttl_ms})

        if cmd == "release_control":
            with self._lock:
                cur = self._active_lease_unlocked()
                if cur and cur["lease"] == lease:
                    self._lease = None
            return self._ok(req_id, {"released": True})

        # Write commands require valid lease + client_id-scoped seq idempotency
        with self._lock:
            cur = self._active_lease_unlocked()
            if cur is None:
                return self._err(req_id, "E_LEASE_REQUIRED", "Lease required for write command", "Call acquire_control")
            if cur["lease"] != lease:
                rem = max(0, int((cur["expires_at_mono"] - time.monotonic()) * 1000))
                return self._err(req_id, "E_LEASE_HELD", "Lease held by another client", f"Holder: {cur['client_id']}", {"holder": cur["client_id"], "expires_in_ms": rem})
            # Auto-renew lease on write
            cur["expires_at_mono"] = time.monotonic() + 10.0

            if seq is None or not isinstance(seq, int):
                return self._err(req_id, "E_BAD_REQUEST", "Write command requires integer seq", "Pass monotonic seq")

            cache = self._seq_cache.setdefault(client_id, OrderedDict())
            if seq in cache:
                cached = dict(cache[seq])
                cached["id"] = req_id
                return cached
            max_seen = self._client_max_seq.get(client_id, 0)
            if seq <= max_seen:
                return self._err(req_id, "E_SEQ_STALE", f"seq {seq} is older than cache window (max={max_seen})", "Use monotonic seq")

            resp = self._execute_write(req_id, cmd, args)
            self._client_max_seq[client_id] = seq
            cache[seq] = dict(resp)
            while len(cache) > SEQ_CACHE_SIZE:
                cache.popitem(last=False)
            return resp

    def _execute_write(self, req_id: str, cmd: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if cmd == "set_threat_config":
            for k, v in args.items():
                if k in self.threat_config:
                    self.threat_config[k] = v
            return self._ok(req_id, {"policy": dict(self.threat_config)})

        if cmd == "shop_action":
            if self.phase != "shop":
                return self._err(req_id, "E_INVALID_STATE", f"Cannot run shop_action in phase={self.phase}", f"Current phase: {self.phase}")
            act = args.get("action")
            if act == "buy":
                slot = int(args.get("slot", -1))
                if not (0 <= slot < len(self.shop_slots)):
                    return self._err(req_id, "E_BAD_REQUEST", "Invalid slot", "Use slot 0..3")
                item = self.shop_slots[slot]
                if item["bought"]:
                    return self._err(req_id, "E_INVALID_STATE", "Slot already bought", "Pick another slot")
                if self.gold < item["price"]:
                    return self._err(req_id, "E_INVALID_STATE", "Not enough gold", f"gold={self.gold}, price={item['price']}", {"gold": self.gold, "price": item["price"]})
                self.gold -= item["price"]
                item["bought"] = True
                self.buy_counter += 1
            elif act == "reroll":
                if self.gold < self.reroll_cost:
                    return self._err(req_id, "E_INVALID_STATE", "Not enough gold to reroll", f"gold={self.gold}, reroll_cost={self.reroll_cost}")
                self.gold -= self.reroll_cost
            elif act in ("lock", "unlock"):
                slot = int(args.get("slot", -1))
                if 0 <= slot < len(self.shop_slots):
                    self.shop_slots[slot]["locked"] = (act == "lock")
            elif act == "next_wave":
                self.wave += 1
                self.phase = "combat"
            return self._ok(req_id, {"gold": self.gold, "reroll_cost": self.reroll_cost, "slots": self.shop_slots, "weapons": self.weapons})

        if cmd == "decide_wave_reward":
            act = args.get("action")
            if act in ("take", "recycle") and self.phase != "item_box":
                return self._err(req_id, "E_INVALID_STATE", f"Not in item_box (phase={self.phase})", f"Current phase: {self.phase}")
            if act in ("choose", "reroll") and self.phase != "upgrade":
                return self._err(req_id, "E_INVALID_STATE", f"Not in upgrade (phase={self.phase})", f"Current phase: {self.phase}")
            return self._ok(req_id, {"action": act, "phase": self.phase})

        if cmd == "run_control":
            act = args.get("action")
            if act == "start":
                if not args.get("character_id"):
                    return self._ok(req_id, {"ok": False, "error": "character_id_required"})
                self.wave = 1
                self.phase = "combat"
            elif act == "menu":
                self.phase = "main_menu"
            return self._ok(req_id, {"action": act, "phase": self.phase})

        return self._err(req_id, "E_UNKNOWN_CMD", f"Unknown command: {cmd}", "Check Protocol v1 command list")

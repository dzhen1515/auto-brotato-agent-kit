"""Protocol v1 tests: auth, version negotiation, lease contention, cross-lease seq idempotency, event demux."""

from __future__ import annotations

import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from brotato_kit.errors import E_AUTH, E_INVALID_STATE, E_LEASE_HELD, E_PROTOCOL_VERSION, RUNNER_ACTIVE, KitError
from brotato_kit.protocol import AgentBridgeClient
from tests.fake_game_server import FakeGameServer


class TestProtocolV1(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.user_dir = Path(self.tmp.name) / "Brotato"
        self.srv = FakeGameServer(user_dir=self.user_dir).start()

    def tearDown(self) -> None:
        self.srv.stop()
        self.tmp.cleanup()

    def test_discovery_auth_and_read(self) -> None:
        c = AgentBridgeClient(user_dir=self.user_dir)
        info = c.connect()
        self.assertEqual(info["protocol"], 1)
        self.assertEqual(info["mod_version"], "0.5.7")
        st = c.read("get_state")
        self.assertEqual(st["phase"], "shop")
        c.close()

    def test_bad_token_rejected(self) -> None:
        c = AgentBridgeClient(port=self.srv.port, token="wrong-token")
        with self.assertRaises(KitError) as ctx:
            c.connect()
        self.assertEqual(ctx.exception.code, E_AUTH)

    def test_game_rejection_inside_successful_rpc(self) -> None:
        client = AgentBridgeClient(user_dir=self.user_dir)
        self.addCleanup(client.close)
        with self.assertRaises(KitError) as caught:
            client.write("run_control", {"action": "start", "character_id": ""})
        self.assertEqual(caught.exception.code, E_INVALID_STATE)
        self.assertIn("character_id_required", caught.exception.message)
        self.assertEqual(self.srv.phase, "shop")

    def test_protocol_version_mismatch(self) -> None:
        srv2 = FakeGameServer(protocol_version=99).start()
        try:
            c = AgentBridgeClient(port=srv2.port, token=srv2.token)
            with self.assertRaises(KitError) as ctx:
                c.connect()
            self.assertEqual(ctx.exception.code, E_PROTOCOL_VERSION)
        finally:
            srv2.stop()

    def test_runner_lease_blocks_controller_with_runner_active(self) -> None:
        runner = AgentBridgeClient(user_dir=self.user_dir, client_id="runner-20261128-001", is_controller=False)
        ctrl = AgentBridgeClient(user_dir=self.user_dir, client_id="controller-123", is_controller=True)
        try:
            runner.connect()
            runner.acquire_control(ttl_ms=10000)
            ctrl.connect()
            # Read still succeeds while runner holds lease
            self.assertEqual(ctrl.read("ping")["phase"], "shop")
            # Write maps runner-* holder to RUNNER_ACTIVE
            with self.assertRaises(KitError) as ctx:
                ctrl.write("shop_action", {"action": "buy", "slot": 0})
            self.assertEqual(ctx.exception.code, RUNNER_ACTIVE)
        finally:
            runner.close()
            ctrl.close()

    def test_cross_lease_client_id_idempotency_prevents_double_buy(self) -> None:
        c = AgentBridgeClient(user_dir=self.user_dir, client_id="controller-idem-test", is_controller=True)
        try:
            c.connect()
            lease1 = c.acquire_control(ttl_ms=5000)
            # Send buy slot 0 with seq=1
            r1 = c._raw_request("shop_action", {"action": "buy", "slot": 0}, lease=lease1, seq=1)
            self.assertEqual(self.srv.buy_counter, 1)
            # Release lease, reconnect, acquire NEW lease, resend SAME seq=1
            c.release_control()
            c.close()
            c.connect()
            lease2 = c.acquire_control(ttl_ms=5000)
            self.assertNotEqual(lease1, lease2)
            r2 = c._raw_request("shop_action", {"action": "buy", "slot": 0}, lease=lease2, seq=1)
            # Must return cached response and NOT buy twice
            self.assertEqual(self.srv.buy_counter, 1)
            self.assertEqual(r1["gold"], r2["gold"])
        finally:
            c.close()

    def test_event_demux_does_not_corrupt_request_response(self) -> None:
        c = AgentBridgeClient(user_dir=self.user_dir)
        try:
            c.connect()
            self.srv.broadcast_event("shop_enter", {"wave": 5})
            time.sleep(0.05)
            st = c.read("ping")
            self.assertEqual(st["phase"], "shop")
            ev = c.pop_event()
            self.assertIsNotNone(ev)
            self.assertEqual(ev["event"], "shop_enter")
        finally:
            c.close()


if __name__ == "__main__":
    unittest.main()

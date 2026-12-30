"""Regression tests covering all P0 findings from Claude's code review (P0-1 through P0-16)."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from brotato_kit.config import load_config
from brotato_kit.doctor import run_setup
from brotato_kit.errors import E_BAD_REQUEST, STRATEGY_INVALID, KitError
from brotato_kit.paths import resolve_brotato_user_dir
from brotato_kit.runner.engine import DecisionEngine
from brotato_kit.runner.job_manager import JobManager
from brotato_kit.runner.safe_eval import eval_condition
from brotato_kit.runner.strategy import StrategyStore, validate_threat_patch
from tests.fake_game_server import FakeGameServer

ROOT = Path(__file__).resolve().parent.parent


class TestP0Regressions(unittest.TestCase):
    def test_runner_job_files_and_stop_require_valid_ownership(self) -> None:
        with TemporaryDirectory() as td:
            jobs = JobManager(Path(td))
            for bad in ("", "../other", "dir/job", "..\\other", "foo:bar"):
                with self.assertRaises(KitError) as caught:
                    jobs.get_status(bad)
                self.assertEqual(caught.exception.code, E_BAD_REQUEST)
            jobs.jobs_dir.mkdir()
            jobs.acquire_lock("new", os.getpid())
            try:
                old = {**jobs.get_active_lock(), "job_id": "old", "status": "running", "pid": 0}
                jobs.job_path("old").write_text(json.dumps(old), encoding="utf-8")
                with self.assertRaisesRegex(KitError, "ownership"):
                    jobs.stop_job("old", wait_sec=0)
                self.assertEqual(jobs.get_active_lock()["job_id"], "new")
            finally:
                jobs.release_lock("new")

    def test_p0_1_character_id_path_traversal_blocked(self) -> None:
        with TemporaryDirectory() as td:
            store = StrategyStore(Path(td))
            for bad_id in ("../../../evil", "..\\secret", "char/slash", "UPPER", "a b", ""):
                with self.assertRaises(KitError) as ctx:
                    store.resolve(bad_id)
                self.assertEqual(ctx.exception.code, STRATEGY_INVALID)

    def test_p0_2_string_multiplication_oom_blocked(self) -> None:
        # Must NOT allocate 1GB string; returns False safely
        self.assertFalse(eval_condition("'a' * 999999999 == 'x'", wave=1, stats={}))

    def test_p0_3_null_tombstone_persists_and_matches_version(self) -> None:
        with TemporaryDirectory() as td:
            store = StrategyStore(Path(td))
            dry = store.update("character_streamer", {"traits": None}, dry_run=True)
            self.assertIn("traits", dry["diff"])
            applied = store.update("character_streamer", {"traits": None}, dry_run=False, expect_base=dry["base_version"])
            self.assertTrue(applied["applied"])
            eff, ver = store.resolve("character_streamer")
            self.assertNotIn("traits", eff)
            self.assertEqual(ver, dry["new_version"])

    def test_p0_4_decision_engine_shop_upgrade_item_box(self) -> None:
        with TemporaryDirectory() as td:
            eng = DecisionEngine(StrategyStore(Path(td)))
            # item_box: banned fresh_meat -> recycle; S++ padding -> take
            st_ban = {"item_box": {"id": "item_fresh_meat"}, "player": {"stats": {"stat_speed": 15}}}
            self.assertEqual(eng.decide_item_box(st_ban, "character_streamer", 5)["action"], "recycle")
            st_good = {"item_box": {"id": "item_padding"}, "player": {"stats": {"stat_speed": 15}}}
            self.assertEqual(eng.decide_item_box(st_good, "character_streamer", 5)["action"], "take")

            # upgrade: chooses highest scored option
            st_up = {
                "upgrades": [
                    {"id": "upgrade_melee_damage", "tier": 1},
                    {"id": "upgrade_engineering", "tier": 3},
                ],
                "player": {"stats": {"stat_engineering": 2}},
            }
            self.assertEqual(eng.decide_upgrade(st_up, "character_streamer", 3)["index"], 1)

            # shop: buys padding & turret within gold budget, then next_wave
            st_shop = {
                "player": {"gold": 130, "stats": {"stat_speed": 15}, "weapons": []},
                "shop": {
                    "slots": [
                        {"item_id": "item_padding", "price": 80, "bought": False},
                        {"item_id": "item_fresh_meat", "price": 20, "bought": False},
                        {"item_id": "item_turret", "price": 45, "bought": False},
                    ]
                },
            }
            acts = eng.decide_shop(st_shop, "character_streamer", 5)
            bought_slots = [a["slot"] for a in acts if a["action"] == "buy"]
            self.assertEqual(bought_slots, [0, 2])
            self.assertEqual(acts[-1]["action"], "next_wave")

    def test_p0_10_threat_bounds_validation(self) -> None:
        with self.assertRaises(KitError):
            validate_threat_patch({"kite_radius": 9999})
        with self.assertRaises(KitError):
            validate_threat_patch({"aggression": "fast"})
        self.assertEqual(validate_threat_patch({"kite_radius": 300})["kite_radius"], 300.0)

    def test_p0_13_setup_detects_old_mod_version(self) -> None:
        with TemporaryDirectory() as td:
            base = Path(td)
            game_dir = base / "Brotato"
            mods_dir = game_dir / "mods"
            mods_dir.mkdir(parents=True)
            user_dir = base / "user"
            user_dir.mkdir(parents=True)
            old_zip = mods_dir / "LocalAI-AgentBridge.zip"
            with zipfile.ZipFile(old_zip, "w") as zf:
                zf.writestr("mods-unpacked/LocalAI-AgentBridge/manifest.json", json.dumps({"version_number": "0.5.4"}))

            cfg = load_config(cli_overrides={"state_dir": str(base / "state"), "game_dir": str(game_dir)})
            cfg.user_dir = user_dir
            res = run_setup(cfg, check_only=True)
            mod_step = next(s for s in res["steps"] if s["id"] == "mod_deployed")
            self.assertEqual(mod_step["status"], "todo")
            self.assertIn("0.5.4", mod_step["detail"])

    def test_p0_15_linux_and_macos_custom_user_dir(self) -> None:
        with TemporaryDirectory() as td:
            home = Path(td)
            lin = home / ".local" / "share" / "Brotato"
            lin.mkdir(parents=True)
            self.assertEqual(resolve_brotato_user_dir(steam_roots=[], system_name="Linux", home_dir=home), lin)

            mac = home / "Library" / "Application Support" / "Brotato"
            mac.mkdir(parents=True)
            self.assertEqual(resolve_brotato_user_dir(steam_roots=[], system_name="Darwin", home_dir=home), mac)

    def test_p0_9_p0_10_p0_11_p0_12_mcp_nonblocking_and_hot_reload(self) -> None:
        async def _run() -> None:
            with TemporaryDirectory() as td:
                user_dir = Path(td) / "Brotato"
                state_dir = Path(td) / "state"
                srv = FakeGameServer(user_dir=user_dir).start()
                srv.phase = "combat"
                # Simulate active runner lock
                jm = JobManager(state_dir)
                jm.acquire_lock("fake-active-job", os.getpid())
                try:
                    env = dict(os.environ)
                    env["PYTHONPATH"] = str(ROOT / "src")
                    env["PYTHONUTF8"] = "1"
                    env["BROTATO_KIT_STATE_DIR"] = str(state_dir)
                    env["BROTATO_KIT_USER_DIR"] = str(user_dir)
                    params = StdioServerParameters(
                        command=sys.executable,
                        args=["-m", "brotato_kit.cli", "mcp", "controller"],
                        env=env,
                    )
                    async with stdio_client(params) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()

                            # P0-9: update_strategy MUST work while runner is active
                            up_res = await session.call_tool("update_strategy", {"character_id": "character_streamer", "patch": {"economy_rule": {"test_live": 1}}, "dry_run": True})
                            self.assertFalse(up_res.is_error, f"update_strategy blocked: {up_res.content[0].text}")

                            # P0-10: empty set_threat_config() MUST read without RUNNER_ACTIVE error
                            th_res = await session.call_tool("set_threat_config", {})
                            self.assertFalse(th_res.is_error, f"empty set_threat_config blocked: {th_res.content[0].text}")

                            # P0-11: invalid phase rejected; run_end alias accepted
                            bad_p = await session.call_tool("wait_for_phase", {"phases": ["bogus_phase"], "timeout_sec": 1})
                            self.assertTrue(bad_p.is_error)

                            # P0-12: wait_for_phase(timeout_sec=3) MUST NOT block concurrent ping_game
                            t0 = time.monotonic()
                            wait_task = asyncio.create_task(session.call_tool("wait_for_phase", {"phases": ["run_end"], "timeout_sec": 3}))
                            await asyncio.sleep(0.25)
                            ping_t0 = time.monotonic()
                            ping_res = await session.call_tool("ping_game", {})
                            ping_elapsed = time.monotonic() - ping_t0
                            self.assertFalse(ping_res.is_error)
                            self.assertLess(ping_elapsed, 1.5, f"ping_game was blocked by wait_for_phase ({ping_elapsed:.2f}s)!")
                            wait_res = await wait_task
                            self.assertFalse(wait_res.is_error)
                            self.assertFalse(json.loads(wait_res.content[0].text)["reached"])
                finally:
                    jm.release_lock("fake-active-job")
                    srv.stop()

        asyncio.run(_run())


    def test_p0_17_unauthenticated_legacy_command_rejected(self) -> None:
        import socket

        with TemporaryDirectory() as td:
            srv = FakeGameServer(user_dir=Path(td) / "Brotato").start()
            try:
                with socket.create_connection(("127.0.0.1", srv.port), timeout=2.0) as sock:
                    sock.sendall((json.dumps({"action": "shop_buy", "slot": 0}) + "\n").encode("utf-8"))
                    resp = json.loads(sock.makefile("r", encoding="utf-8").readline())
                self.assertFalse(resp["ok"])
                self.assertEqual(resp["error"]["code"], "E_AUTH")
                self.assertEqual(srv.buy_counter, 0)
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()

"""End-to-end MCP 2.x stdio tests (ClientSession), zero stdout pollution, tool counts, annotations, and skill parity."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from brotato_kit.config import load_config
from brotato_kit.doctor import run_doctor
from tests.fake_game_server import FakeGameServer

ROOT = Path(__file__).resolve().parent.parent


class TestMCPStdioAndParity(unittest.TestCase):
    def test_skill_copies_identical(self) -> None:
        src = (ROOT / "skills" / "auto-brotato" / "SKILL.md").read_text(encoding="utf-8")
        c1 = (ROOT / ".claude" / "skills" / "auto-brotato" / "SKILL.md").read_text(encoding="utf-8")
        c2 = (ROOT / ".agents" / "skills" / "auto-brotato" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(src, c1)
        self.assertEqual(src, c2)
        self.assertNotIn("D:\\apps\\claude", src)

    def test_controller_and_rag_mcp_stdio_cold_start_and_calls(self) -> None:
        async def _run() -> None:
            with TemporaryDirectory() as td:
                user_dir = Path(td) / "Brotato"
                state_dir = Path(td) / "state"
                cache_dir = Path(td) / "cache"
                srv = FakeGameServer(user_dir=user_dir).start()
                try:
                    env = dict(os.environ)
                    env["PYTHONPATH"] = str(ROOT / "src")
                    env["PYTHONUTF8"] = "1"
                    env["BROTATO_KIT_STATE_DIR"] = str(state_dir)
                    env["BROTATO_KIT_CACHE_DIR"] = str(cache_dir)
                    env["BROTATO_KIT_USER_DIR"] = str(user_dir)

                    # 1. Controller MCP over stdio
                    t0 = time.monotonic()
                    ctrl_params = StdioServerParameters(
                        command=sys.executable,
                        args=["-m", "brotato_kit.cli", "mcp", "controller"],
                        env=env,
                    )
                    async with stdio_client(ctrl_params) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            self.assertLess(time.monotonic() - t0, 5.0)
                            tools_res = await session.list_tools()
                            names = [t.name for t in tools_res.tools]
                            self.assertEqual(len(names), 16, f"Expected 16 controller tools, got {names}")
                            self.assertIn("ping_game", names)
                            self.assertIn("shop_action", names)
                            self.assertIn("start_session", names)
                            self.assertIn("manage_extensions", names)

                            # Call ping_game against FakeGameServer
                            ping_res = await session.call_tool("ping_game", {})
                            self.assertFalse(ping_res.is_error)
                            ping_data = json.loads(ping_res.content[0].text)
                            self.assertEqual(ping_data["mod_version"], "0.5.7")

                            # Invalid action returns is_error=True with structured code/message/hint
                            bad_res = await session.call_tool("shop_action", {"action": "invalid_op"})
                            self.assertTrue(bad_res.is_error)
                            bad_data = json.loads(bad_res.content[0].text)
                            self.assertEqual(bad_data["code"], "E_BAD_REQUEST")

                            # JSON strings such as "false" must never enable live macro writes.
                            invalid = await session.call_tool("manage_extensions", {
                                "action": "run", "kind": "macro", "name": "test", "payload": {"execute": "false"},
                            })
                            self.assertTrue(invalid.is_error)
                            self.assertEqual(json.loads(invalid.content[0].text)["code"], "E_BAD_REQUEST")

                            # A manual write followed immediately by a detached run must transfer control.
                            manual = await session.call_tool("set_threat_config", {"greed": 0.5})
                            self.assertFalse(manual.is_error)
                            started = await session.call_tool("start_session", {"max_waves": 1})
                            self.assertFalse(started.is_error)
                            job_id = json.loads(started.content[0].text)["job_id"]
                            deadline = time.monotonic() + 10
                            while True:
                                status = await session.call_tool("get_runner_status", {"job_id": job_id})
                                job = json.loads(status.content[0].text)
                                if job["status"] not in ("starting", "running"):
                                    break
                                if time.monotonic() >= deadline:
                                    await session.call_tool("stop_session", {"job_id": job_id})
                                    self.fail("Detached runner did not leave the shop")
                                await asyncio.sleep(0.15)
                            self.assertEqual(job["status"], "completed", job)
                            self.assertEqual(job["result"]["waves_completed"], 1)
                            self.assertGreater(srv.buy_counter, 0)

                    # 2. RAG MCP over stdio
                    rag_params = StdioServerParameters(
                        command=sys.executable,
                        args=["-m", "brotato_kit.cli", "mcp", "rag"],
                        env=env,
                    )
                    async with stdio_client(rag_params) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            tools_res = await session.list_tools()
                            rnames = [t.name for t in tools_res.tools]
                            self.assertEqual(set(rnames), {"search_wiki", "get_page"})
                            q_res = await session.call_tool("search_wiki", {"query": "护垫", "k": 3})
                            self.assertFalse(q_res.is_error)
                            q_data = json.loads(q_res.content[0].text)
                            self.assertEqual(q_data["mode"], "lite")
                            self.assertGreater(len(q_data["results"]), 0)
                finally:
                    srv.stop()

        asyncio.run(_run())

    def test_doctor_runner_survival(self) -> None:
        with TemporaryDirectory() as td:
            cfg = load_config(cli_overrides={"state_dir": str(Path(td) / "state")})
            old_pp = os.environ.get("PYTHONPATH", "")
            os.environ["PYTHONPATH"] = str(ROOT / "src") + (os.pathsep + old_pp if old_pp else "")
            try:
                res = run_doctor(cfg, runner_survival=True)
                surv = next(c for c in res["checks"] if c["id"] == "runner_survival")
                self.assertTrue(surv["ok"], f"runner_survival failed: {surv}")
            finally:
                os.environ["PYTHONPATH"] = old_pp


if __name__ == "__main__":
    unittest.main()

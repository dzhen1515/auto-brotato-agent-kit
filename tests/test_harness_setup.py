"""Project-specific harness generation and repeatable user configuration checks."""

import io
import json
import os
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from brotato_kit.adapters import generate_harness_config, merge_user_json_mcp_config
from brotato_kit.cli import main
from brotato_kit.config import KitConfig
from brotato_kit.doctor import run_setup
from brotato_kit.errors import KitError
from brotato_kit.mod_deployer import build_and_validate_mod_zip

ROOT = Path(__file__).resolve().parent.parent


class TestHarnessSetup(unittest.TestCase):
    def test_bundled_mcp_settings_match_exports(self):
        for harness, filename, parse in (
            ("codex", ".codex/config.toml", tomllib.loads),
            ("cursor", ".cursor/mcp.json", json.loads),
            ("claude-code", ".mcp.json", json.loads),
        ):
            with self.subTest(harness=harness):
                self.assertEqual(parse((ROOT / filename).read_text(encoding="utf-8")), parse(generate_harness_config(harness)))

    def test_antigravity_setup_check_apply_and_repeat(self):
        with TemporaryDirectory() as td, patch("brotato_kit.doctor.is_brotato_running", return_value=True), \
                patch("brotato_kit.doctor.AgentBridgeClient") as client, patch("brotato_kit.doctor.LiteRAGEngine"), \
                patch("brotato_kit.doctor.detect_steam_roots", return_value=[]):
            root = Path(td).resolve()
            cfg = KitConfig(project_root=root / "kit 跨平台", game_dir=root / "game", user_dir=root)
            deployed = build_and_validate_mod_zip(cfg.game_dir / "mods" / "LocalAI-AgentBridge.zip")
            client.return_value.connect.return_value = {"mod_version": deployed["mod_version"], "protocol": 1}
            target = root / ".gemini/config/mcp_config.json"
            backup = target.with_suffix(".json.bak")
            target.parent.mkdir(parents=True)
            original = {"settings": True, "mcpServers": {
                "other": {"command": "unrelated"},
                "brotato-controller": {"env": {"BROTATO_KIT_PORT": "20000"}, "disabledTools": ["run_control"]},
            }}
            target.write_text(json.dumps(original), encoding="utf-8-sig")
            before = target.read_bytes()

            def setup(apply=False):
                with patch.object(Path, "home", return_value=root):
                    result = run_setup(cfg, harness="antigravity", check_only=not apply, yes=apply)
                step = next(s for s in result["steps"] if s["id"] == "harness_config")
                return result["ready"], step["status"], step["needs_restart"]

            self.assertEqual(setup(), (False, "todo", None))
            self.assertEqual(target.read_bytes(), before)
            self.assertFalse(backup.exists())
            self.assertEqual(setup(True), (True, "ok", "harness"))
            after = target.read_bytes()
            merged = json.loads(after)
            servers = merged["mcpServers"]
            self.assertTrue(merged["settings"])
            self.assertEqual(servers["other"], original["mcpServers"]["other"])
            self.assertEqual(servers["brotato-controller"]["disabledTools"], ["run_control"])
            self.assertEqual(servers["brotato-controller"]["env"]["BROTATO_KIT_PORT"], "20000")
            for mode in ("controller", "rag"):
                args = servers[f"brotato-{mode}"]["args"]
                self.assertEqual(args, ["run", "--directory", str(cfg.project_root), "brotato-kit", "mcp", mode])
            self.assertEqual(setup(), (True, "ok", None))
            self.assertEqual(setup(True), (True, "ok", None))
            self.assertEqual(target.read_bytes(), after)
            self.assertEqual(backup.read_bytes(), before)
            client.return_value.connect.return_value = {"mod_version": "0.5.5", "protocol": 1}
            self.assertFalse(setup()[0], "An older running bridge must not pass readiness")

    def test_setup_does_not_create_a_second_zip_for_a_workshop_install(self):
        with TemporaryDirectory() as td, patch("brotato_kit.doctor.is_brotato_running", return_value=False), \
                patch("brotato_kit.doctor.AgentBridgeClient"), patch("brotato_kit.doctor.LiteRAGEngine"):
            root = Path(td) / "steamapps"
            game = root / "common/Brotato"
            item = root / "workshop/content/1942280/12345"
            game.mkdir(parents=True)
            item.mkdir(parents=True)
            bridge = item / "LocalAI-AgentBridge.zip"
            bridge.write_bytes(b"old")
            res = run_setup(KitConfig(game_dir=game, user_dir=root), check_only=False, yes=True)
            mod = next(s for s in res["steps"] if s["id"] == "mod_deployed")
            self.assertIn("--workshop-item 12345", mod["next_action"])
            self.assertEqual(bridge.read_bytes(), b"old")
            self.assertFalse((game / "mods").exists())

    def test_invalid_config_does_not_replace_a_good_backup(self):
        with TemporaryDirectory() as td:
            target = Path(td) / "mcp_config.json"
            backup = target.with_suffix(".json.bak")
            backup.write_text("{}", encoding="utf-8")
            for broken in ('{"mcpServers":', '[]', '{"mcpServers": []}', '{"mcpServers": {"brotato-controller": null}}'):
                target.write_text(broken, encoding="utf-8")
                with self.assertRaises(KitError):
                    merge_user_json_mcp_config(target, ROOT)
                self.assertEqual(target.read_text(encoding="utf-8"), broken)
                self.assertEqual(backup.read_text(encoding="utf-8"), "{}")

    def test_deployment_validates_and_honors_configured_port(self):
        with patch.dict(os.environ, BROTATO_KIT_PORT="19990"), patch("brotato_kit.cli.deploy_mod", return_value={}) as deploy, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["deploy-mod"]), 0)
            self.assertEqual(deploy.call_args.kwargs["port"], 19990)
            self.assertEqual(main(["deploy-mod", "--port", "19991"]), 0)
            self.assertEqual(deploy.call_args.kwargs["port"], 19991)
            self.assertEqual(main(["deploy-mod", "--port", "65536"]), 1)
            self.assertEqual(deploy.call_count, 2)

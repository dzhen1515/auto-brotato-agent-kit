"""Cross-OS Steam/Proton path resolution, VDF unescaping, duplicate mod detection, and zip validation tests."""

from __future__ import annotations

import json
import subprocess
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from brotato_kit import MOD_ID, __version__
from brotato_kit.config import load_config
from brotato_kit.errors import KitError
from brotato_kit.mod_deployer import build_and_validate_mod_zip, deploy_mod, is_brotato_running, undeploy_mod
from brotato_kit.paths import (
    detect_brotato_dir,
    find_duplicate_agent_bridge_mods,
    parse_libraryfolders_vdf,
    resolve_brotato_user_dir,
)


class TestDeployerAndPaths(unittest.TestCase):
    def test_workshop_target_roundtrip_preserves_siblings_and_backup(self) -> None:
        with TemporaryDirectory() as td:
            base = Path(td) / "steamapps"
            game = base / "common/Brotato"
            folder = base / "workshop/content/1942280/12345"
            game.mkdir(parents=True)
            folder.mkdir(parents=True)
            neighbor = folder / "other.zip"
            neighbor.write_bytes(b"unrelated")
            target = folder / f"{MOD_ID}.zip"
            target.write_bytes(b"previous")
            params = dict(game_dir=game, workshop_item="12345", check_running=False)
            info = deploy_mod(**params, user_dir=base / "user")
            self.assertTrue(Path(info["zip_path"]).samefile(target))
            self.assertFalse((game / "mods").exists())
            self.assertIn("1.2.0.8", info["compatible_game_version"])
            with zipfile.ZipFile(target) as zf:
                prefix = f"mods-unpacked/{MOD_ID}/"
                self.assertEqual(json.loads(zf.read(prefix + "manifest.json"))["version_number"], __version__)
                code = zf.read(prefix + "agent_bridge.gd").decode()
                self.assertIn(f'const MOD_VERSION := "{__version__}"', code)
                self.assertNotRegex(code, r"\bvar\s+exp\b")
            with self.assertRaises(KitError):
                deploy_mod(game_dir=game, user_dir=base / "user", check_running=False)
            self.assertTrue(undeploy_mod(**params, restore_backup=True)["restored_backup"])
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertEqual(neighbor.read_bytes(), b"unrelated")

    def test_workshop_target_must_exist_in_same_library(self) -> None:
        with TemporaryDirectory() as td:
            game = Path(td) / "steamapps/common/Brotato"
            game.mkdir(parents=True)
            for item in ("", "../other", "abc", "12345", "0", "１２３", 12345):
                with self.subTest(item=item), self.assertRaises(KitError):
                    deploy_mod(game_dir=game, workshop_item=item, check_running=False)
            self.assertFalse((game.parent.parent / "workshop").exists())

    def test_port_must_match_game_range_before_writing(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            for port in (0, 1023, 65536):
                with self.subTest(port=port):
                    with self.assertRaises(KitError):
                        load_config(cli_overrides={"port": port}, cwd=root)
                    with self.assertRaises(KitError):
                        deploy_mod(game_dir=root, port=port, check_running=False)
            self.assertFalse((root / "mods").exists())
            for port in (1024, 65535):
                self.assertEqual(load_config(cli_overrides={"port": port}, cwd=root).port, port)

    def test_windows_tasklist_denied_falls_back_to_process_name(self):
        with patch("brotato_kit.mod_deployer.sys.platform", "win32"), patch("shutil.which", return_value="pwsh"), \
                patch("subprocess.check_output", side_effect=[subprocess.CalledProcessError(1, "tasklist"), b"4321\r\n"]):
            self.assertTrue(is_brotato_running())

    def test_vdf_backslash_unescape(self) -> None:
        with TemporaryDirectory() as td:
            vdf = Path(td) / "libraryfolders.vdf"
            vdf.write_text('"libraryfolders"\n{\n  "0"\n  {\n    "path"    "D:\\\\SteamLibrary"\n  }\n}\n', encoding="utf-8")
            libs = parse_libraryfolders_vdf(vdf)
            self.assertEqual(libs, [Path(r"D:\SteamLibrary")])

    def test_proton_user_dir_resolution(self) -> None:
        with TemporaryDirectory() as td:
            steam = Path(td) / ".local" / "share" / "Steam"
            proton_user = steam / "steamapps" / "compatdata" / "1942280" / "pfx" / "drive_c" / "users" / "steamuser" / "AppData" / "Roaming" / "Brotato"
            proton_user.mkdir(parents=True)
            resolved = resolve_brotato_user_dir(steam_roots=[steam], system_name="Linux", home_dir=Path(td))
            self.assertEqual(resolved, proton_user)

    def test_deploy_validate_duplicate_and_undeploy(self) -> None:
        with TemporaryDirectory() as td:
            base = Path(td)
            game_dir = base / "steamapps" / "common" / "Brotato"
            game_dir.mkdir(parents=True)
            workshop_dir = base / "steamapps" / "workshop" / "content" / "1942280" / "999999"
            workshop_dir.mkdir(parents=True)
            user_dir = base / "user_brotato"
            user_dir.mkdir(parents=True)

            res = deploy_mod(game_dir=game_dir, user_dir=user_dir, mute_game=True, check_running=False)
            self.assertEqual(res["mod_version"], "0.5.7")
            self.assertTrue((game_dir / "mods" / "LocalAI-AgentBridge.zip").exists())
            self.assertTrue((user_dir / "mod_configs" / "LocalAI-AgentBridge.json").exists())

            # Create duplicate in workshop -> must be detected
            build_and_validate_mod_zip(workshop_dir / "LocalAI-AgentBridge.zip")
            dups = find_duplicate_agent_bridge_mods(game_dir, workshop_dir.parent)
            self.assertEqual(len(dups), 2)

            # Undeploy removes mods/ zip
            u = undeploy_mod(game_dir=game_dir, check_running=False)
            self.assertTrue(u["removed"])
            self.assertFalse((game_dir / "mods" / "LocalAI-AgentBridge.zip").exists())

    def test_detect_brotato_dir_via_mock_steam(self) -> None:
        with TemporaryDirectory() as td:
            steam = Path(td) / "Steam"
            bdir = steam / "steamapps" / "common" / "Brotato"
            bdir.mkdir(parents=True)
            self.assertEqual(detect_brotato_dir(steam_roots=[steam]), bdir)


if __name__ == "__main__":
    unittest.main()

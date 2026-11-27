"""Cross-OS Steam/Proton path resolution, VDF unescaping, duplicate mod detection, and zip validation tests."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from brotato_kit.mod_deployer import build_and_validate_mod_zip, deploy_mod, undeploy_mod
from brotato_kit.paths import (
    detect_brotato_dir,
    find_duplicate_agent_bridge_mods,
    parse_libraryfolders_vdf,
    resolve_brotato_user_dir,
)


class TestDeployerAndPaths(unittest.TestCase):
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
            self.assertEqual(res["mod_version"], "0.5.5")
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

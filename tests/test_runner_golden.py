"""Golden Replay parity test + full 50-character strategy completeness & schema verification."""

from __future__ import annotations

import json
import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from brotato_kit.paths import get_assets_root
from brotato_kit.runner.engine import DecisionEngine
from brotato_kit.runner.strategy import StrategyStore

ORIGINAL_THREE = {"character_streamer", "character_pacifist", "character_entrepreneur"}


class TestRunnerGoldenParity(unittest.TestCase):
    def setUp(self) -> None:
        self.golden = json.loads((Path(__file__).parent / "fixtures" / "golden_replay.json").read_text(encoding="utf-8"))

    def test_combat_policy_golden_100_percent_for_original_blueprints(self) -> None:
        with TemporaryDirectory() as td:
            eng = DecisionEngine(
                StrategyStore(Path(td)),
                capabilities={"max_weapons": 6, "dlc_ids": []},
                free_reroll=False,
                rng=random.Random(self.golden["seed"]),
                clock=lambda: 1000.0,
            )
            for case in self.golden["policy_cases"]:
                if case["char_id"] not in ORIGINAL_THREE:
                    continue
                actual = eng.compute_combat_policy(case["char_id"], case["wave"], case["stats"])
                self.assertEqual(actual, case["expected"], f"Policy mismatch on {case['char_id']} W{case['wave']}")

    def test_item_tier_and_take_golden_100_percent(self) -> None:
        with TemporaryDirectory() as td:
            eng = DecisionEngine(
                StrategyStore(Path(td)),
                capabilities={"max_weapons": 6, "dlc_ids": []},
                free_reroll=False,
                rng=random.Random(self.golden["seed"]),
                clock=lambda: 1000.0,
            )
            for case in self.golden["item_cases"]:
                actual_tier = eng.item_priority_tier(case["item_id"], case["char_id"], case["wave"], case["stats"])
                actual_take = eng.should_take_item(case["item_id"], case["char_id"], case["stats"], case["wave"])
                self.assertEqual(actual_tier, case["expected_tier"], f"Tier mismatch on {case}")
                self.assertEqual(actual_take, case["expected_take"], f"Take mismatch on {case}")

    def test_all_50_base_strategies_valid_and_executable(self) -> None:
        base_dir = get_assets_root() / "strategies" / "base"
        files = sorted(base_dir.glob("character_*.json"))
        self.assertEqual(len(files), 50, f"Expected 50 character strategies, found {len(files)}")
        with TemporaryDirectory() as td:
            store = StrategyStore(Path(td))
            eng = DecisionEngine(store)
            self.assertEqual(len(store.load_profiles()), 50)
            sample_stats = {"stat_max_hp": 50, "stat_armor": 10, "stat_speed": 15, "stat_dodge": 25, "stat_hp_regeneration": 10}
            for f in files:
                cid = f.stem
                eff, ver = store.resolve(cid)
                self.assertEqual(eff["character_id"], cid)
                self.assertEqual(len(ver), 12)
                pol = eng.compute_combat_policy(cid, 10, sample_stats)
                self.assertIn("kite_radius", pol)
                self.assertIn("small_mob_ignore", pol)


if __name__ == "__main__":
    unittest.main()

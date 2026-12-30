"""Offline regressions from Danger 5 sessions, without any player save data."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from brotato_kit.errors import KitError
from brotato_kit.runner.engine import DecisionEngine, weapon_capacity
from brotato_kit.runner.strategy import StrategyStore, validate_strategy_schema


MULTI = "character_multitasker"
STICK = "weapon_stick_1"
NEXT = {"action": "next_wave"}
ROLL = {"action": "reroll"}


class TestShopDecisions(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = StrategyStore(Path(tmp.name))
        self.engine = DecisionEngine(self.store)
        self.player = {"gold": 18, "wave": 3, "weapons": [{"id": STICK}] * 6}
        self.offer = {"slot": 1, "id": STICK, "price": 16, "can_buy": True}
        self.shop = {"slots": [self.offer], "reroll_price": 3}
        self.state = {"player": self.player, "shop": self.shop}

    def decide(self, char=MULTI, wave=3):
        return self.engine.decide_shop(self.state, char, wave)

    def test_seventh_stick_on_both_bridge_versions(self):
        for capacity in (None, 12):
            self.player["max_weapons"] = capacity
            self.assertEqual(self.decide(), [{"action": "buy", "slot": 1}, NEXT])
        self.assertEqual(self.player["gold"], 18)
        self.assertEqual(len(self.player["weapons"]), 6)

    def test_player_slot_limit_overrides_handshake(self):
        self.assertEqual(weapon_capacity({}, {}, "character_one_arm"), 1)
        self.assertEqual(weapon_capacity({}, {"max_weapons": 8}, MULTI), 8)
        self.assertEqual(weapon_capacity({"max_weapons": 0}, {"max_weapons": 8}, MULTI), 0)
        self.assertEqual(weapon_capacity({"max_weapons": 6}, {}, MULTI), 6)
        self.assertEqual(weapon_capacity({}, {}, "character_streamer"), 6)

    def test_matching_is_by_family(self):
        for other in ("weapon_fighting_stick_1", "weapon_sticky_grenade_1", "weapon_rock_1"):
            self.offer["id"] = other
            self.assertEqual(self.decide(), [NEXT])
        self.player["weapons"] = []
        self.offer["id"] = "weapon_double_barrel_shotgun_2"
        self.assertEqual(self.decide("character_soldier")[0]["action"], "buy")

    def test_knight_starts_with_a_tier_two_sword_and_saves_for_weapons(self):
        knight = "character_knight"
        strategy = self.engine.resolve_strategy(knight)[0]
        start = strategy["weapon_priority_by_wave"]["starting_weapon"]
        self.assertEqual(start, "weapon_sword_2")
        self.assertIn(start, self.engine.get_profile(knight)["start_weapons"])
        self.player.update(weapons=[{"id": start}], max_weapons=6, gold=50, wave=1, stats={"stat_speed": 12})
        self.shop["slots"] = [
            {"id": "item_helmet", "price": 26, "slot": 0},
            {"id": start, "price": 28, "slot": 1},
        ]
        self.assertEqual(self.decide(knight, 1), [{"action": "buy", "slot": 1}, NEXT])

    def test_armor_does_not_trade_away_low_speed(self):
        self.shop.update(slots=[{"id": "item_helmet", "price": 17, "slot": 0}], reroll_price=None)
        self.player["stats"] = {"stat_speed": -4}
        self.assertEqual(self.decide("character_knight", 7), [NEXT])
        self.player["stats"]["stat_speed"] = 12
        self.assertEqual(self.decide("character_knight", 7), [{"action": "buy", "slot": 0}, NEXT])

    def test_knight_only_rerolls_an_unusable_upgrade_panel_once_per_wave(self):
        panel = {"options": [{"id": "upgrade_ranged_damage_3", "index": 2, "tier": 3}]}
        state = {"player": {"gold": 60}, "upgrades": panel}
        choose = {"action": "choose", "index": 2}
        for price in (None, 25, 21, -1):
            panel["reroll_price"] = price
            self.assertEqual(self.engine.decide_upgrade(state, "character_knight", 14), choose)
        panel["reroll_price"] = 14
        self.assertEqual(self.engine.decide_upgrade(state, "character_knight", 14), ROLL)
        self.assertEqual(self.engine.decide_upgrade(state, "character_knight", 14), choose)
        panel["options"][0]["id"] = "upgrade_armor_3"
        self.assertEqual(self.engine.decide_upgrade(state, "character_knight", 15), choose)

    def test_merge_requires_same_tier_and_available_copy(self):
        self.player["weapons"] = [{"id": STICK}] + [{"id": "weapon_stick_4"}] * 11
        self.player["gold"] = 32
        self.shop["slots"].append(dict(self.offer, slot=2))
        self.assertEqual(self.decide(), [{"action": "buy", "slot": 2}, NEXT])
        self.shop["slots"].pop()
        self.shop["reroll_price"] = None
        for change in ({"can_buy": False}, {"can_combine": False}, {"id": "weapon_stick_2"},
                       {"id": "weapon_stick_4"}, {"price": 33}, {"price": None}, {"price": -1}):
            with self.subTest(**change):
                self.shop["slots"] = [dict(self.offer, **change)]
                self.assertEqual(self.decide(), [NEXT])

    def test_budget_rejects_unknown_excessive_and_unaffordable_prices(self):
        self.shop["slots"] = []
        for price in (None, -1, 3, 13):
            self.shop["reroll_price"] = price
            self.assertEqual(self.decide(), [NEXT])
        self.player["gold"] = 150
        self.assertEqual(self.decide(), [NEXT])
        self.shop["reroll_price"] = 0
        self.assertEqual([self.decide()[-1] for _ in range(6)], [ROLL] * 5 + [NEXT])
        self.assertEqual(self.decide(wave=4), [ROLL])

    def test_budget_respects_custom_reroll_policy(self):
        self.engine.ext_mgr.upsert_extension("behavior", "limits", {"hooks": {
            "shop_reroll_rule": [{"when": "gold > 1000", "max_rerolls": 1}],
        }}, dry_run=False, expect_base="none")
        self.shop.update(slots=[], reroll_price=0)
        self.assertEqual(self.decide(), [NEXT])

    def test_invalid_budgets_rejected_before_decision(self):
        for bands in ([], {"W1-2": {"reserve": -1}}, {"W2-1": {}}, {"W1-2": {}, "W2-3": {}},
                      {"W1-4": {"weapons_first": 1}}, {"W1-3": {"max_rerolls": True}}):
            with self.subTest(bands=bands), self.assertRaises(KitError):
                validate_strategy_schema({"economy_rule": {"shop_budget_by_wave": bands}})

    def test_strategy_resolution_once_per_decision(self):
        self.shop["slots"] = [{"slot": i, "id": name, "price": 5} for i, name in enumerate(
            ("item_cake", "item_plant", "item_tree", "item_coffee")
        )]
        with patch.object(self.store, "resolve", wraps=self.store.resolve) as resolve:
            self.decide()
            self.assertEqual(resolve.call_count, 1)
            self.decide()
            self.assertEqual(resolve.call_count, 2)

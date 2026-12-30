"""Replay the nested dictionaries exported by agent_bridge.gd, including transient UI states."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch

from brotato_kit.errors import E_INVALID_STATE, KitError
from brotato_kit.macros import MacroRunner
from brotato_kit.runner.engine import AutonomousRunner, DecisionEngine
from brotato_kit.runner.strategy import StrategyStore

CHAR = "character_streamer"


class TestBridgeSnapshots(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.engine = DecisionEngine(StrategyStore(self.root))
        self.player = {
            "wave": 3, "gold": 100, "character": {"id": CHAR}, "stats": {"stat_engineering": 2},
            "items": [{"id": "item_padding", "name": "Padding", "count": 2}],
            "weapons": [{"id": "weapon_wrench_1", "weapon_index": 0}],
        }
        self.upgrade = {
            "phase": "upgrade", "player": self.player,
            "upgrades": {"reroll_price": 5, "options": [
                {"index": 0, "id": "upgrade_melee_damage", "tier": 1},
                {"index": 2, "id": "upgrade_engineering", "tier": 3},
            ]},
        }

    def hooks(self, **rules):
        self.engine.ext_mgr.upsert_extension("behavior", "replay", {"hooks": rules}, dry_run=False, expect_base="none")

    def run_replay(self, *states):
        client = Mock(_lease_id=None)
        client.connect.return_value = {}
        client.read.side_effect = states
        runner = AutonomousRunner(job_id="replay", state_dir=self.root, client=client, params={"character_id": CHAR})
        code = runner.run()
        job = runner.jobs.get_status("replay")
        self.assertEqual(code, 0, job)
        self.assertEqual(job["status"], "completed")
        self.assertIsNone(runner.jobs.get_active_lock())
        return client.write.call_args_list, job["result"], runner.telemetry.recent_deaths()

    def test_upgrade_shop_and_death(self):
        self.hooks(death_diagnosis=[{"when": "count_item('item_padding') == 2 and wave == 4", "tag": "review"}])
        feedback = {
            "killed_by": "projectile", "is_bullet_hell": True,
            "combat_snapshot": {"hp": 1, "projectile_count": 23}, "policy_at_death": {"greed": 0.25},
        }
        writes, result, deaths = self.run_replay(
            {"phase": "upgrade", "upgrades": {"options": []}},
            self.upgrade,
            {"phase": "shop", "player": self.player, "shop": {"reroll_price": 8, "slots": [
                {"slot": 2, "id": "item_padding", "price": 80, "can_buy": True},
            ]}},
            {"phase": "game_over", "player": self.player, "run_result": {
                "run_won": False, "wave_reached": 4, "danger": 5, "zone_id": "zone_1", "death_feedback": feedback,
            }},
        )
        self.assertEqual(writes[0], call("decide_wave_reward", {"action": "choose", "index": 2}))
        self.assertEqual(writes[1].args[0], "set_threat_config")
        self.assertEqual(writes[2:], [call("shop_action", {"action": "buy", "slot": 2}), call("shop_action", {"action": "next_wave"})])
        self.assertEqual(result["wave_reached"], 4)
        self.assertIs(result["run_won"], False)
        self.assertEqual(len(deaths), 1)
        self.assertEqual(deaths[0]["death_feedback"], feedback)
        self.assertEqual(deaths[0]["diagnosis"][0]["tag"], "review")
        self.assertEqual(deaths[0]["items"], {"item_padding": 2})
        self.assertEqual(deaths[0]["danger"], 5)

    def test_win_and_unknown_outcome_do_not_record_death(self):
        for result in ({"run_won": True, "wave_reached": 20}, {}):
            with self.subTest(result=result):
                writes, outcome, deaths = self.run_replay({"phase": "game_over", "run_result": result})
                self.assertEqual((writes, deaths), ([], []))
                self.assertIs(outcome["run_won"], result.get("run_won"))

    def test_wave_20_can_end_without_a_shop(self):
        for won in (True, False, None):
            with self.subTest(won=won):
                shops = [{"phase": "shop", "player": {"wave": w}} for w in range(1, 20)]
                writes, result, _ = self.run_replay(
                    *shops, shops[-1], {"phase": "game_over", "run_result": {
                        "run_won": won, "wave_reached": 20, "is_retry_wave_screen": won is False,
                    }},
                )
                self.assertEqual(result["waves_completed"], 20 if won else 19)
                self.assertIs(result["run_won"], won)
                self.assertEqual(writes.count(call("shop_action", {"action": "next_wave"})), 19)

    def test_retry_screen_cannot_award_a_win(self):
        _, result, deaths = self.run_replay({"phase": "game_over", "run_result": {
            "run_won": True, "wave_reached": 15, "is_retry_wave_screen": True,
        }})
        self.assertIs(result["run_won"], False)
        self.assertTrue(result["is_retry_wave_screen"])
        self.assertEqual(result["waves_completed"], 0)
        self.assertEqual(len(deaths), 1)

    @patch("brotato_kit.runner.engine.time.sleep")
    def test_consecutive_rewards_recheck_disabled_buttons_and_stale_cards(self, _sleep):
        client = Mock(_lease_id=None)
        runner = AutonomousRunner(job_id="awards", state_dir=self.root, client=client, params={})
        first = {"action": "choose", "index": 2}
        second = {"action": "choose", "index": 3}
        changed = dict(self.upgrade, upgrades={"options": [{"index": 3, "id": "upgrade_lifesteal_2"}]})
        client.write.side_effect = [None, KitError(E_INVALID_STATE, "upgrade_button_unavailable"), None]
        runner._submit_reward(self.upgrade, first)
        runner._submit_reward(self.upgrade, first)
        runner._submit_reward(changed, second)
        runner._submit_reward(changed, second)
        self.assertEqual(client.write.call_args_list, [
            call("decide_wave_reward", first), call("decide_wave_reward", second), call("decide_wave_reward", second),
        ])
        client.write.side_effect = KitError(E_INVALID_STATE, "invalid_upgrade_index")
        with self.assertRaises(KitError):
            runner._submit_reward(self.upgrade, first)

    @patch("brotato_kit.runner.engine.time.sleep")
    def test_empty_box_and_duplicate_box_are_not_accepted_twice(self, _sleep):
        box = {"phase": "item_box", "player": self.player, "item_box": {"id": "item_padding"}}
        writes, _, _ = self.run_replay(
            {"phase": "item_box", "item_box": {"empty": True}}, box, box, {"phase": "game_over"},
        )
        self.assertEqual(writes, [call("decide_wave_reward", {"action": "take"})])

    def test_shop_reserves_gold_and_does_not_lock_a_planned_purchase(self):
        self.hooks(
            shop_lock_rule=[{"when": "gold < 30", "item_ids": ["item_padding", "item_turret"]}],
            shop_reroll_rule=[{"when": "has_item('item_padding')", "max_rerolls": 1, "min_gold_after": 10}],
        )
        shop = {"slots": [
            {"slot": 2, "id": "item_padding", "price": 80, "can_buy": True},
            {"slot": 3, "id": "item_turret", "price": 1, "can_buy": False},
            {"slot": 1, "empty": True},
        ]}
        state = {"player": self.player, "shop": shop}
        plan = [{"action": "buy", "slot": 2}, {"action": "lock", "slot": 3}]
        for price, action in ((None, "next_wave"), (11, "next_wave"), (10, "reroll"), (0, "next_wave")):
            if price is not None:
                shop["reroll_price"] = price
            self.assertEqual(self.engine.decide_shop(state, CHAR, 3), plan + [{"action": action}])

    def test_shop_respects_last_weapon_slot(self):
        self.engine.capabilities = {"max_weapons": 2}
        state = {"player": self.player, "shop": {"slots": [
            {"slot": 3, "id": "weapon_wrench_1", "price": 30},
            {"slot": 0, "id": "weapon_screwdriver_1", "price": 20},
        ]}}
        self.assertEqual(self.engine.decide_shop(state, CHAR, 3), [{"action": "buy", "slot": 0}, {"action": "next_wave"}])

    @patch("brotato_kit.runner.engine.time.sleep")
    def test_shop_waits_for_inventory_before_next_write(self, _sleep):
        client = Mock(_lease_id=None)
        runner = AutonomousRunner(job_id="purchases", state_dir=self.root, client=client, params={})
        slots = [{"slot": 0, "id": "item_bag", "price": 35}, {"slot": 1, "id": "item_metal_plate", "price": 80}]

        def snapshot(gold, remaining):
            return {"phase": "shop", "player": {"wave": 9, "gold": gold},
                    "shop": {"gold": gold, "slots": remaining}}

        start = snapshot(422, slots)
        bought = snapshot(387, slots[1:])
        client.read.side_effect = [start, bought, snapshot(307, [])]
        a, b, roll = {"action": "buy", "slot": 0}, {"action": "buy", "slot": 1}, {"action": "reroll"}
        runner._execute_shop(start, [a, b, roll])
        self.assertEqual(client.method_calls, [
            call.write("shop_action", a), call.read("get_state"), call.read("get_state"),
            call.write("shop_action", b), call.read("get_state"), call.write("shop_action", roll),
        ])
        client.reset_mock()
        client.read.side_effect = [snapshot(387, [{"slot": 1, "id": "item_mouse"}])]
        runner._execute_shop(start, [a, b])
        client.write.assert_called_once_with("shop_action", a)

    def test_failed_reload_uses_one_previous_snapshot_for_whole_shop(self):
        state = {"phase": "shop", "player": self.player, "shop": {
            "slots": [{"slot": 1, "id": "item_padding", "price": 40}],
        }}
        initial = self.engine.resolve_strategy(CHAR)
        with patch.object(StrategyStore, "resolve", side_effect=[initial, ValueError("bad override")]) as resolve:
            writes, result, _ = self.run_replay(state, {"phase": "game_over"})
        self.assertEqual(resolve.call_count, 2)
        self.assertEqual(result["strategy_version"], initial[1])
        self.assertIn(call("shop_action", {"action": "buy", "slot": 1}), writes)

    @patch("brotato_kit.runner.engine.time.sleep")
    def test_unconfirmed_purchase_does_not_resend_or_leave_shop(self, _sleep):
        client = Mock(_lease_id=None)
        runner = AutonomousRunner(job_id="pending", state_dir=self.root, client=client, params={})
        st = {"phase": "shop", "player": {"gold": 100}, "shop": {
            "gold": 100, "slots": [{"slot": 0, "id": "item_cake", "price": 35}],
        }}
        client.read.return_value = st
        buy = {"action": "buy", "slot": 0}
        with self.assertRaises(KitError):
            runner._execute_shop(st, [buy, {"action": "next_wave"}])
        client.write.assert_called_once_with("shop_action", buy)

    def test_macro_and_behavior_use_bridge_inventory_and_combat_hp(self):
        self.hooks(item_box_override=[{
            "when": "items_count == 2 and has_item('item_padding')", "item_ids": ["item_fresh_meat"], "action": "take",
        }])
        state = {"player": self.player, "combat": {"hp": 7, "max_hp": 40}, "item_box": {"id": "item_fresh_meat"}}
        macro = {"steps": [{"op": "decide_item_box", "when": "hp == 7 and count_item('item_padding') == 2"}]}
        plan = MacroRunner(self.engine, char_id=CHAR).run(macro, state)
        self.assertEqual(plan["trace"][0]["result"], {"action": "take"})
        self.assertNotIn("hp", self.player)
        self.assertIsInstance(self.player["items"], list)

    def test_empty_upgrade_never_chooses_a_missing_card(self):
        with self.assertRaises(KitError) as caught:
            self.engine.decide_upgrade({"upgrades": {"options": []}}, CHAR, 3)
        self.assertEqual(caught.exception.code, E_INVALID_STATE)

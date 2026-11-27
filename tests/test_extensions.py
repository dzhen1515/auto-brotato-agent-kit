"""Tests for AI runtime extensibility (`ExtensionManager` + dynamic `DecisionEngine` behavior hooks)."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from brotato_kit.errors import STRATEGY_INVALID, KitError
from brotato_kit.extensions import ExtensionManager
from brotato_kit.runner.engine import DecisionEngine
from brotato_kit.runner.strategy import StrategyStore


class TestAIExtensions(unittest.TestCase):
    def test_behavior_extension_modifies_combat_shop_upgrade_and_box(self) -> None:
        with TemporaryDirectory() as td:
            sd = Path(td)
            ext = ExtensionManager(sd)
            beh_payload = {
                "schema": 1,
                "enabled": True,
                "priority": 100,
                "hooks": {
                    "combat_policy": [
                        {"when": "wave >= 11 and armor < 10", "set": {"kite_radius": 420.0, "greed": 0.12}}
                    ],
                    "shop_item_bonus": [
                        {"when": "wave <= 5", "item_ids": ["item_custom_boost"], "bonus_tier": 3}
                    ],
                    "upgrade_bonus": [
                        {"when": "wave >= 8 and max_hp < 50", "stat": "stat_max_hp", "bonus_score": 15.0}
                    ],
                    "item_box_override": [
                        {"when": "wave >= 10", "item_ids": ["item_fresh_meat"], "action": "take"}
                    ],
                },
            }

            dry = ext.upsert_extension("behavior", "ai_defense_hook", beh_payload, dry_run=True)
            self.assertFalse(dry["applied"])
            applied = ext.upsert_extension("behavior", "ai_defense_hook", beh_payload, dry_run=False, expect_base=dry["base_version"])
            self.assertTrue(applied["applied"])

            eng = DecisionEngine(StrategyStore(sd))
            # 1. combat_policy hook triggered when wave >= 11 and armor < 10
            pol = eng.compute_combat_policy("character_streamer", 12, {"stat_armor": 4, "stat_max_hp": 40})
            self.assertEqual(pol["kite_radius"], 420.0)
            self.assertEqual(pol["greed"], 0.12)

            # 2. shop_item_bonus boosts unknown/low item above buy threshold
            st_shop = {
                "player": {"gold": 100, "stats": {"stat_speed": 15}, "weapons": []},
                "shop": {"slots": [{"item_id": "item_custom_boost", "price": 50, "bought": False}]},
            }
            acts = eng.decide_shop(st_shop, "character_streamer", 3)
            self.assertEqual([a["slot"] for a in acts if a["action"] == "buy"], [0])

            # 3. upgrade_bonus forces stat_max_hp selection
            st_up = {
                "upgrades": [
                    {"id": "upgrade_engineering", "tier": 4},
                    {"id": "upgrade_max_hp", "tier": 1},
                ],
                "player": {"stats": {"stat_max_hp": 35}},
            }
            self.assertEqual(eng.decide_upgrade(st_up, "character_streamer", 10)["index"], 1)

            # 4. item_box_override overrides normally banned item_fresh_meat -> take
            st_box = {"item_box": {"id": "item_fresh_meat"}, "player": {"stats": {}}}
            self.assertEqual(eng.decide_item_box(st_box, "character_streamer", 12)["action"], "take")

            # Rollback removes the behavior extension cleanly
            ext.rollback_extension("behavior", "ai_defense_hook", steps=1)
            self.assertEqual(eng.decide_item_box(st_box, "character_streamer", 12)["action"], "recycle")

    def test_custom_patch_and_profile_extensions(self) -> None:
        with TemporaryDirectory() as td:
            sd = Path(td)
            ext = ExtensionManager(sd)
            ext.upsert_extension(
                "profile",
                "character_dlc_captain",
                {"archetype": "melee", "start_weapons": ["weapon_cutlass_1"], "shop_weapons": ["cutlass", "sword"]},
                dry_run=False,
                expect_base="none",
            )
            ext.upsert_extension(
                "patch",
                "99_abyss_dlc_boost",
                {"when": {"dlc": "abyssal_terrors"}, "set": {"economy_rule": {"dlc_active": True}}},
                dry_run=False,
                expect_base="none",
            )
            store = StrategyStore(sd)
            self.assertIn("character_dlc_captain", store.load_profiles())
            eff, ver_before = store.resolve("character_streamer", capabilities={"max_weapons": 6, "dlc_ids": ["abyssal_terrors"]})
            self.assertTrue(eff["economy_rule"]["dlc_active"])

            # Pass A P0-1 regression: update() MUST include extension patches so returned new_version == resolve()
            dry_u = store.update("character_streamer", {"economy_rule": {"note": "x"}}, dry_run=True, capabilities={"max_weapons": 6, "dlc_ids": ["abyssal_terrors"]})
            app_u = store.update("character_streamer", {"economy_rule": {"note": "x"}}, dry_run=False, expect_base=dry_u["base_version"], capabilities={"max_weapons": 6, "dlc_ids": ["abyssal_terrors"]})
            _, ver_after = store.resolve("character_streamer", capabilities={"max_weapons": 6, "dlc_ids": ["abyssal_terrors"]})
            self.assertEqual(app_u["new_version"], ver_after)

    def test_security_rejects_traversal_bad_patch_and_bad_behavior(self) -> None:
        with TemporaryDirectory() as td:
            ext = ExtensionManager(Path(td))
            with self.assertRaises(KitError) as ctx:
                ext.upsert_extension("behavior", "../escape", {"hooks": {}}, dry_run=False, expect_base="none")
            self.assertEqual(ctx.exception.code, STRATEGY_INVALID)

            # Pass A P0-2 regression: out-of-bounds patch MUST be rejected at upsert time
            with self.assertRaises(KitError) as ctx_p:
                ext.upsert_extension("patch", "bad_patch", {"set": {"combat_policy_by_wave": {"W1-20": {"greed": 9}}}}, dry_run=False, expect_base="none")
            self.assertEqual(ctx_p.exception.code, STRATEGY_INVALID)

            # Pass A P0-3 regression: string priority and empty stat_ MUST be rejected
            with self.assertRaises(KitError) as ctx_pr:
                ext.upsert_extension("behavior", "bad_prio", {"priority": "high", "hooks": {}}, dry_run=False, expect_base="none")
            self.assertEqual(ctx_pr.exception.code, STRATEGY_INVALID)

            with self.assertRaises(KitError) as ctx_st:
                ext.upsert_extension("behavior", "bad_stat", {"hooks": {"upgrade_bonus": [{"when": "always", "stat": "stat_", "bonus_score": 1.0}]}}, dry_run=False, expect_base="none")
            self.assertEqual(ctx_st.exception.code, STRATEGY_INVALID)

            with self.assertRaises(KitError) as ctx2:
                ext.upsert_extension(
                    "behavior",
                    "bad_ast",
                    {"hooks": {"combat_policy": [{"when": "__import__('os').system('calc')", "set": {"greed": 0.1}}]}},
                    dry_run=False,
                    expect_base="none",
                )
            self.assertEqual(ctx2.exception.code, STRATEGY_INVALID)


class TestExtensibilityUpgrade(unittest.TestCase):
    def _apply(self, ext, kind, name, payload):
        dry = ext.upsert_extension(kind, name, payload, dry_run=True)
        return ext.upsert_extension(kind, name, payload, dry_run=False, expect_base=dry["base_version"])

    def test_schema_self_description_is_complete_and_templates_validate(self) -> None:
        from brotato_kit.ext_schema import describe_schema
        from brotato_kit.extensions import BEHAVIOR_HOOKS, VALID_KINDS

        sc = describe_schema()
        self.assertEqual(set(sc["kinds"]), VALID_KINDS)
        self.assertEqual(set(sc["behavior_hooks"]), set(BEHAVIOR_HOOKS))
        self.assertIn("gold", sc["condition_language"]["variables"])
        self.assertIn("shop_action", sc["macro"]["ops"])
        with TemporaryDirectory() as td:
            ext = ExtensionManager(Path(td))
            # Every advertised template must pass the real validator (docs can't drift from code)
            for kind in ("behavior", "patch", "profile", "macro"):
                self.assertTrue(ext.validate_extension(kind, sc["templates"][kind])["valid"], kind)
            all_hooks = {"hooks": {h: [v["template"]] for h, v in sc["behavior_hooks"].items()}}
            self.assertTrue(ext.validate_extension("behavior", all_hooks)["valid"])
        self.assertEqual(describe_schema("macro")["kind"], "macro")

    def test_shop_reroll_lock_and_death_diagnosis_hooks(self) -> None:
        with TemporaryDirectory() as td:
            sd = Path(td)
            ext = ExtensionManager(sd)
            self._apply(ext, "behavior", "eco", {
                "hooks": {
                    "shop_reroll_rule": [{"when": "wave <= 8 and gold >= 30", "max_rerolls": 2, "min_gold_after": 10}],
                    "shop_lock_rule": [{"when": "always", "item_ids": ["item_gentle_alien"]}],
                    "death_diagnosis": [{"when": "armor < 5 and wave >= 10", "tag": "low_armor", "advice": "armor 8+"}],
                },
            })
            eng = DecisionEngine(StrategyStore(sd))
            st = {
                "player": {"gold": 100, "stats": {}, "weapons": []},
                "shop": {"reroll_cost": 5, "slots": [
                    {"item_id": "item_gentle_alien", "price": 999, "bought": False},
                    {"item_id": "item_gentle_alien", "price": 999, "locked": True},
                ]},
            }
            a1 = eng.decide_shop(st, "character_streamer", 3)
            self.assertIn({"action": "lock", "slot": 0}, a1)
            self.assertNotIn({"action": "lock", "slot": 1}, a1)
            self.assertEqual(a1[-1], {"action": "reroll"})
            self.assertEqual(eng.decide_shop(st, "character_streamer", 3)[-1], {"action": "reroll"})
            # max_rerolls=2 per wave -> third call must end the shop
            self.assertEqual(eng.decide_shop(st, "character_streamer", 3)[-1], {"action": "next_wave"})
            # late wave -> condition false
            self.assertEqual(eng.decide_shop(st, "character_streamer", 12)[-1], {"action": "next_wave"})

            diag = eng.diagnose_death({"wave_reached": 12, "stats_at_death": {"stat_armor": 2}})
            self.assertEqual(diag, [{"tag": "low_armor", "advice": "armor 8+"}])
            self.assertEqual(eng.diagnose_death({"wave_reached": 12, "stats_at_death": {"stat_armor": 9}}), [])

    def test_new_hook_validation_rejects_bad_values(self) -> None:
        with TemporaryDirectory() as td:
            ext = ExtensionManager(Path(td))
            bad = [
                {"hooks": {"shop_reroll_rule": [{"max_rerolls": 999}]}},
                {"hooks": {"shop_reroll_rule": [{"max_rerolls": True}]}},
                {"hooks": {"shop_lock_rule": [{"item_ids": []}]}},
                {"hooks": {"death_diagnosis": [{"tag": "../x"}]}},
                {"hooks": {"death_diagnosis": [{"tag": "ok", "when": "open('x')"}]}},
            ]
            for p in bad:
                with self.assertRaises(KitError, msg=str(p)):
                    ext.validate_extension("behavior", p)

    def test_macro_plan_execute_conditions_and_limits(self) -> None:
        from brotato_kit.macros import MacroRunner

        with TemporaryDirectory() as td:
            sd = Path(td)
            ext = ExtensionManager(sd)
            macro = {
                "description": "policy + shop",
                "max_steps": 6,
                "steps": [
                    {"op": "get_state"},
                    {"op": "compute_combat_policy", "save_as": "pol"},
                    {"op": "set_threat_config", "from": "pol"},
                    {"op": "decide_shop", "save_as": "plan", "when": "gold > 0"},
                    {"op": "shop_action", "from": "plan", "stop_if": "wave >= 1"},
                    {"op": "note", "args": {"text": "unreachable"}},
                ],
            }
            self._apply(ext, "macro", "policy_and_shop", macro)
            self.assertEqual(ext.list_extensions("macro")["items"], ["policy_and_shop"])
            eng = DecisionEngine(StrategyStore(sd))
            state = {"player": {"wave": 3, "gold": 0, "stats": {}, "weapons": []}, "shop": {"slots": []}}

            # Plan mode: no writer, mutating steps only planned; `when` skips decide_shop
            plan = MacroRunner(eng, char_id="character_streamer").run(ext.load_macro("policy_and_shop"), state)
            self.assertFalse(plan["executed"])
            self.assertEqual(plan["trace"][2]["result"]["planned"][0]["tool"], "set_threat_config")
            self.assertTrue(plan["trace"][3]["skipped"])
            self.assertEqual(plan["trace"][4]["result"]["planned"], [])

            # Execute mode with fake game client
            writes = []
            live = {"player": {"wave": 3, "gold": 50, "stats": {}, "weapons": []}, "shop": {"slots": []}}
            res = MacroRunner(eng, char_id="character_streamer", read_state=lambda: live,
                              write=lambda op, a: writes.append((op, a)) or {"ok": True}).run(macro, {}, execute=True)
            self.assertEqual([w[0] for w in writes], ["set_threat_config", "shop_action"])
            self.assertEqual(writes[-1][1], {"action": "next_wave"})
            self.assertEqual(res["stopped"], "stop_if@4")
            self.assertEqual(res["steps_run"], 5)

            # max_steps budget cuts execution
            short = dict(macro, max_steps=2)
            self.assertEqual(MacroRunner(eng, char_id="character_streamer").run(short, state)["stopped"], "max_steps")

    def test_macro_security_validation(self) -> None:
        with TemporaryDirectory() as td:
            ext = ExtensionManager(Path(td))
            bad = [
                {"steps": []},
                {"steps": [{"op": "exec_python", "args": {"code": "x"}}]},
                {"steps": [{"op": "run_macro", "args": {"name": "self"}}]},
                {"steps": [{"op": "note"}] * 33},
                {"steps": [{"op": "shop_action", "args": {"action": "rm -rf"}}]},
                {"steps": [{"op": "set_threat_config", "args": {"greed": 99}}]},
                {"steps": [{"op": "shop_action", "from": "later"}, {"op": "decide_shop", "save_as": "later"}]},
                {"steps": [{"op": "note", "when": "__import__('os')"}]},
                {"steps": [{"op": "note", "evil": 1}]},
            ]
            for p in bad:
                with self.assertRaises(KitError, msg=str(p)[:80]):
                    ext.validate_extension("macro", p)
            with self.assertRaises(KitError):
                ext.load_macro("missing")

    def test_plugins_are_opt_in_and_fault_tolerant(self) -> None:
        from brotato_kit import plugins

        self.assertEqual(plugins.load_plugins(plugins.GROUP_RUNNER_HOOKS, env={}), [])
        self.assertEqual(plugins.enabled_names({"BROTATO_KIT_PLUGINS": " a, b ,"}), ["a", "b"])

        class Hook:
            def on_shop_actions(self, state, actions, ctx):
                return [{"action": "next_wave"}]

            def on_death(self, report, ctx):
                raise RuntimeError("boom")

        acts = plugins.apply_shop_hooks([Hook()], {}, [{"action": "buy", "slot": 0}, {"action": "next_wave"}], {})
        self.assertEqual(acts, [{"action": "next_wave"}])
        self.assertEqual(plugins.apply_death_hooks([Hook()], {"w": 1}, {}), {"w": 1})


if __name__ == "__main__":
    unittest.main()


class TestExtensibilityUpgrade(unittest.TestCase):
    def test_schema_self_discovery(self) -> None:
        from brotato_kit.ext_schema import describe_schema

        s = describe_schema()
        self.assertIn("macro", s["kinds"])
        for h in ("shop_reroll_rule", "shop_lock_rule", "death_diagnosis"):
            self.assertIn(h, s["behavior_hooks"])
            self.assertIn("template", s["behavior_hooks"][h])
        self.assertIn("wave", s["condition_language"]["variables"])
        self.assertTrue(s["condition_language"]["allowed_functions"])

    def test_new_behavior_hooks(self) -> None:
        with TemporaryDirectory() as td:
            sd = Path(td)
            ext = ExtensionManager(sd)
            payload = {
                "schema": 1, "enabled": True, "priority": 10,
                "hooks": {
                    "shop_lock_rule": [{"when": "always", "item_ids": ["item_lockme"]}],
                    "shop_reroll_rule": [{"when": "wave <= 5", "max_rerolls": 1, "min_gold_after": 10}],
                    "death_diagnosis": [{"when": "wave >= 1", "tag": "low_armor", "advice": "buy armor"}],
                },
            }
            base = ext.upsert_extension("behavior", "new_hooks", payload, dry_run=True)["base_version"]
            ext.upsert_extension("behavior", "new_hooks", payload, dry_run=False, expect_base=base)
            eng = DecisionEngine(StrategyStore(sd))
            st = {
                "player": {"gold": 100, "stats": {}, "weapons": []},
                "shop": {"reroll_cost": 5, "slots": [{"item_id": "item_lockme", "price": 999, "bought": False}]},
            }
            acts = eng.decide_shop(st, "character_streamer", 3)
            self.assertIn({"action": "lock", "slot": 0}, acts)
            self.assertEqual(sum(1 for a in acts if a["action"] == "reroll"), 1)
            # max_rerolls=1 per wave is enforced
            acts2 = eng.decide_shop(st, "character_streamer", 3)
            self.assertEqual(sum(1 for a in acts2 if a["action"] == "reroll"), 0)
            diag = eng.diagnose_death({"wave_reached": 4, "stats_at_death": {"stat_armor": 0}})
            self.assertEqual(diag[0]["tag"], "low_armor")

    def test_macro_validation_and_dry_run(self) -> None:
        from brotato_kit.macros import MAX_MACRO_STEPS, MacroRunner, validate_macro_extension

        self.assertLessEqual(MAX_MACRO_STEPS, 20)
        with self.assertRaises(KitError):
            validate_macro_extension({"steps": [{"op": "note"}] * 21})
        with self.assertRaises(KitError):
            validate_macro_extension({"steps": [{"op": "exec_python"}]})
        with self.assertRaises(KitError):
            validate_macro_extension({"steps": [{"op": "note", "when": "__import__('os')"}]})
        with TemporaryDirectory() as td:
            sd = Path(td)
            ext = ExtensionManager(sd)
            macro = {"steps": [
                {"op": "note", "args": {"text": "start"}},
                {"op": "decide_shop", "save_as": "plan", "when": "wave >= 1"},
                {"op": "shop_action", "from": "plan", "stop_if": "always"},
                {"op": "note", "args": {"text": "never"}},
            ]}
            base = ext.upsert_extension("macro", "shop_once", macro, dry_run=True)["base_version"]
            ext.upsert_extension("macro", "shop_once", macro, dry_run=False, expect_base=base)
            loaded = ext.load_macro("shop_once")
            runner = MacroRunner(DecisionEngine(StrategyStore(sd)), char_id="character_streamer")
            st = {"wave": 2, "player": {"gold": 10, "stats": {}, "weapons": []}, "shop": {"slots": []}}
            res = runner.run(loaded, state=st, execute=False)
            self.assertFalse(res["executed"])
            self.assertEqual(res["steps_run"], 3)
            self.assertTrue(res["stopped"].startswith("stop_if"))
            with self.assertRaises(KitError):
                runner.run(loaded, state=st, execute=True)

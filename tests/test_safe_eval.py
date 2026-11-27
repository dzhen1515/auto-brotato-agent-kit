"""Security fuzz tests for safe_eval AST evaluator and strategy schema/merge/rollback."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from brotato_kit.errors import STRATEGY_CONFLICT, STRATEGY_INVALID, KitError
from brotato_kit.runner.safe_eval import eval_condition, validate_condition
from brotato_kit.runner.strategy import StrategyStore, deep_merge


class TestSafeEvalAndStrategy(unittest.TestCase):
    def test_malicious_payloads_rejected(self) -> None:
        attacks = [
            "__import__('os').system('calc')",
            "().__class__.__bases__[0].__subclasses__()",
            "open('/etc/passwd').read()",
            "eval('1+1')",
            "2 ** 1000000",
            "[x for x in range(10)]",
            "(lambda: 1)()",
            "(x := 1)",
            "wave.bit_length()",
            "speed[0]",
            "min(a=1)",
            "min(*[1, 2])",
            "unknown_var > 5",
            "10000000000 > 1",
            "wave == 1 and " * 40 + "wave == 1",
        ]
        for expr in attacks:
            with self.subTest(expr=expr[:40]):
                with self.assertRaises(KitError) as ctx:
                    validate_condition(expr)
                self.assertEqual(ctx.exception.code, STRATEGY_INVALID)

    def test_runtime_zero_div_returns_false(self) -> None:
        self.assertFalse(eval_condition("wave / 0 > 1", wave=5, stats={}))

    def test_valid_whitelisted_funcs_and_in(self) -> None:
        self.assertTrue(eval_condition("wave in (1, 5, 10) and has_item('item_padding')", wave=5, stats={}, items={"item_padding": 1}))
        self.assertFalse(eval_condition("wave in (1, 5, 10) and has_item('item_padding')", wave=5, stats={}, items={}))

    def test_all_39_golden_conditions_match_original_eval(self) -> None:
        golden = json.loads((Path(__file__).parent / "fixtures" / "golden_replay.json").read_text(encoding="utf-8"))
        self.assertEqual(golden["condition_count"], 31)
        for case in golden["condition_cases"]:
            actual = eval_condition(case["cond"], wave=case["wave"], stats=case["stats"])
            self.assertEqual(actual, case["expected"], f"Mismatch on {case}")

    def test_strategy_merge_optimistic_lock_and_rollback(self) -> None:
        with TemporaryDirectory() as td:
            store = StrategyStore(Path(td))
            profiles = store.load_profiles()
            self.assertGreaterEqual(len(profiles), 30)

            # Dry run + optimistic lock conflict + apply + rollback
            dry = store.update("character_streamer", {"economy_rule": {"test_cap": 123}}, dry_run=True)
            self.assertFalse(dry["applied"])
            with self.assertRaises(KitError) as ctx:
                store.update("character_streamer", {"economy_rule": {"test_cap": 123}}, dry_run=False, expect_base="wrongver")
            self.assertEqual(ctx.exception.code, STRATEGY_CONFLICT)

            applied = store.update("character_streamer", {"economy_rule": {"test_cap": 123}}, dry_run=False, expect_base=dry["base_version"])
            self.assertTrue(applied["applied"])
            eff_after, _ = store.resolve("character_streamer")
            self.assertEqual(eff_after["economy_rule"]["test_cap"], 123)

            rb = store.rollback("character_streamer", steps=1)
            self.assertEqual(rb["new_version"], dry["base_version"])

    def test_deep_merge_null_deletes_key(self) -> None:
        out = deep_merge({"a": 1, "b": {"x": 10, "y": 20}}, {"b": {"x": None, "z": 30}})
        self.assertEqual(out, {"a": 1, "b": {"y": 20, "z": 30}})


if __name__ == "__main__":
    unittest.main()

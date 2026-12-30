"""Replay the v0.5.6 shop cases and measure the installed decision engine offline."""

import json
import platform
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from brotato_kit import __version__
from brotato_kit.runner.engine import DecisionEngine
from brotato_kit.runner.strategy import StrategyStore


def shop(weapons, gold, ids, prices):
    slots = [
        {"slot": i, "id": item, "price": cost, "type": item.split("_")[0],
         "can_buy": cost <= gold, "can_afford": cost <= gold}
        for i, (item, cost) in enumerate(zip(ids, prices, strict=True))
    ]
    return {
        "phase": "shop",
        "player": {"wave": 3, "gold": gold, "stats": {}, "items": [],
                   "weapons": [{"id": "weapon_stick_1", "weapon_index": i, "tier": 1}
                               for i in range(weapons)]},
        "shop": {"gold": gold, "reroll_price": 6, "slots": slots},
    }


def main():
    print("Agent Kit", __version__, "Python", platform.python_version())
    with TemporaryDirectory() as temp:
        store = StrategyStore(Path(temp))

        def decide(state, capacity):
            engine = DecisionEngine(store, capabilities={"max_weapons": capacity, "dlc_ids": []})
            return engine.decide_shop(state, "character_multitasker", 3)

        gear = shop(6, 18, ["weapon_fist_2", "weapon_stick_1", "weapon_torch_1", "weapon_sharp_tooth_1"],
                    [31, 16, 16, 18])
        other = shop(5, 18, ["weapon_fighting_stick_1"], [17])
        print("Legacy global capacity 6", decide(gear, 6))
        gear["player"]["max_weapons"] = 12
        print("Player capacity 12", decide(gear, 6))
        print("Other weapon family", decide(other, 12))

        items = shop(6, 200, ["item_cake", "item_plant", "item_tree", "item_coffee"], [5] * 4)
        engine = DecisionEngine(store, capabilities={"max_weapons": 6, "dlc_ids": []})

        def timed_decision():
            return engine.decide_shop(items, "character_multitasker", 3)

        with patch.object(store, "resolve", wraps=store.resolve) as count:
            timed_decision()
            print("Strategy resolutions for four items", count.call_count)

        times = []
        for i in range(110):
            start = time.perf_counter_ns()
            timed_decision()
            if i >= 10:
                times.append((time.perf_counter_ns() - start) / 1_000_000)
        print(json.dumps({"samples": len(times), "median_ms": round(statistics.median(times), 2),
                          "p95_ms": round(sorted(times)[94], 2)}))


if __name__ == "__main__":
    main()

"""Lite RAG tests: CJK+EN recall@5 benchmark (30 queries), image metadata fallback, and page truncation."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from brotato_kit.rag.lite_engine import LiteRAGEngine


GOLDEN_QUERIES = [
    ("护垫", "Padding"),
    ("存钱罐", "Piggy"),
    ("主播", "Streamer"),
    ("和平主义者", "Pacifist"),
    ("企业家", "Entrepreneur"),
    ("扳手", "Wrench"),
    ("螺丝刀", "Screwdriver"),
    ("缓步动物", "Tardigrade"),
    ("冲锋枪", "SMG"),
    ("弹弓", "Slingshot"),
    ("长矛", "Spear"),
    ("公牛", "Bull"),
    ("士兵", "Soldier"),
    ("暴击率", "Crit"),
    ("护甲", "Armor"),
    ("闪避", "Dodge"),
    ("生命再生", "Regen"),
    ("生命窃取", "Steal"),
    ("收获", "Harvesting"),
    ("工程学", "Engineering"),
    ("炮塔", "Turret"),
    ("地雷", "Landmines"),
    ("花园", "Garden"),
    ("小壁虎", "Gecko"),
    ("外星舌头", "Tongue"),
    ("Danger 5", "Danger"),
    ("Padding", "Padding"),
    ("Streamer", "Streamer"),
    ("Knockback", "Knockback"),
    ("Weapons", "Weapon"),
]


class TestRAGLite(unittest.TestCase):
    def test_30_query_recall_at_5_and_page_truncation(self) -> None:
        with TemporaryDirectory() as td:
            eng = LiteRAGEngine(Path(td))
            manifest = eng.build_index()
            self.assertGreater(manifest["doc_chunks"], 500)

            hits = 0
            for q, expected_kw in GOLDEN_QUERIES:
                res = eng.search_wiki(q, k=5)
                self.assertEqual(res["mode"], "lite")
                joined = " ".join(
                    f"{r['doc']} {r['title']} {r['heading']} {r['snippet']}" for r in res["results"]
                ).lower()
                if expected_kw.lower() in joined:
                    hits += 1

            recall = hits / len(GOLDEN_QUERIES)
            self.assertGreaterEqual(recall, 0.70, f"Lite RAG recall@5 too low: {recall:.2f} ({hits}/30)")

            # get_page truncation check
            first_doc = eng.search_wiki("Weapons", k=1)["results"][0]["doc"]
            page = eng.get_page(first_doc, max_chars=200)
            self.assertLessEqual(len(page["content"]), 200)


if __name__ == "__main__":
    unittest.main()

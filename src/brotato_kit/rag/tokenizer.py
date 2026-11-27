"""CJK unigram+bigram + English tokenizer and longest-match EN/ZH Brotato glossary expander."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..paths import get_assets_root

_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]+")
_EN_WORD_RE = re.compile(r"[a-z0-9]+")


def _stem_en(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 3 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize_text(text: str) -> List[str]:
    """
    Tokenize mixed Chinese/English text for SQLite FTS5 (`unicode61`) or Python BM25:
    - CJK runs -> unigrams + bigrams (handles 2-char queries like 暴击 / 护甲 cleanly)
    - English/digits -> lowercased words + simple stem
    """
    tokens: List[str] = []
    lower = text.lower()

    for m in _EN_WORD_RE.finditer(lower):
        w = m.group(0)
        tokens.append(w)
        st = _stem_en(w)
        if st != w:
            tokens.append(st)

    for m in _CJK_RUN_RE.finditer(text):
        run = m.group(0)
        for ch in run:
            tokens.append(ch)
        for i in range(len(run) - 1):
            tokens.append(run[i : i + 2])

    return tokens


def tokenize_for_fts(text: str) -> str:
    """Join tokens with spaces for insertion into FTS5 `unicode61` column."""
    return " ".join(tokenize_text(text))


class GlossaryExpander:
    """Longest-match CJK -> English term expander using _assets/glossary_zh_en.json."""

    def __init__(self, glossary_path: Optional[Path] = None) -> None:
        p = glossary_path or (get_assets_root() / "glossary_zh_en.json")
        self._zh_to_en: List[Tuple[str, str]] = []
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            pairs: List[Tuple[str, str]] = []
            for entry in data.get("entries", []):
                en = str(entry.get("en", "")).strip()
                for zh in entry.get("zh", []):
                    z = str(zh).strip()
                    if z and en:
                        pairs.append((z, en))
            # Longest match first
            pairs.sort(key=lambda x: len(x[0]), reverse=True)
            self._zh_to_en = pairs

    def expand(self, query: str) -> Tuple[str, List[str]]:
        """Expand CJK terms to English equivalents (only when query contains CJK)."""
        if not _CJK_RE.search(query):
            return query, []

        expanded: List[str] = []
        remaining = query
        for zh, en in self._zh_to_en:
            if zh in remaining:
                if en not in expanded:
                    expanded.append(en)
                remaining = remaining.replace(zh, " ")
        if not expanded:
            return query, []
        return f"{query} {' '.join(expanded)}", expanded

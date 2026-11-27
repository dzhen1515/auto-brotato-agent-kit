"""Zero-GPU offline text RAG engine: SQLite FTS5 bm25() (with pure-Python BM25 fallback) + EN/ZH glossary."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import sqlite3
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..paths import get_assets_root
from .tokenizer import GlossaryExpander, tokenize_for_fts, tokenize_text

CHUNK_MAX_CHARS = 1200
SNIPPET_MAX_CHARS = 400


def _has_fts5() -> bool:
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE _t USING fts5(x)")
        conn.close()
        return True
    except sqlite3.OperationalError:
        return False


def compute_corpus_sha256(wiki_root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(wiki_root.rglob("*.md")):
        if p.is_file():
            rel = p.relative_to(wiki_root).as_posix()
            st = p.stat()
            h.update(f"{rel}:{st.st_size}:{int(st.st_mtime)}\n".encode("utf-8"))
    return h.hexdigest()[:24]


def _chunk_markdown(text: str, max_chars: int = CHUNK_MAX_CHARS) -> List[Dict[str, str]]:
    sections = re.split(r"(?m)^(?=#{1,4}\s)", text)
    chunks: List[Dict[str, str]] = []
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        lines = sec.splitlines()
        heading = lines[0].lstrip("#").strip() if lines and lines[0].startswith("#") else ""
        if len(sec) <= max_chars:
            chunks.append({"heading": heading, "text": sec})
        else:
            step = max(200, max_chars - 150)
            for i in range(0, len(sec), step):
                part = sec[i : i + max_chars].strip()
                if part:
                    chunks.append({"heading": heading, "text": part})
    return chunks


class LiteRAGEngine:
    """Fast, zero-dependency text search engine backed by SQLite FTS5 (or pure-Python BM25 fallback)."""

    def __init__(self, cache_dir: Path, wiki_root: Optional[Path] = None) -> None:
        self.wiki_root = (wiki_root or (get_assets_root() / "wiki")).resolve()
        self.index_dir = cache_dir / "rag" / "lite"
        self.db_path = self.index_dir / "lite.sqlite3"
        self.manifest_path = self.index_dir / "index_manifest.json"
        self.expander = GlossaryExpander()
        self.fts5_available = _has_fts5()
        self._build_lock = threading.Lock()

    def _expected_manifest(self) -> Dict[str, Any]:
        return {
            "schema": 2,
            "engine": "lite_fts5" if self.fts5_available else "lite_pybm25",
            "corpus_sha256": compute_corpus_sha256(self.wiki_root),
            "chunk_cfg": {"max_chars": CHUNK_MAX_CHARS},
        }

    def is_index_valid(self) -> bool:
        if not self.manifest_path.exists() or not self.db_path.exists():
            return False
        try:
            cur = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            exp = self._expected_manifest()
            return (
                cur.get("schema") == exp["schema"]
                and cur.get("engine") == exp["engine"]
                and cur.get("corpus_sha256") == exp["corpus_sha256"]
                and cur.get("chunk_cfg") == exp["chunk_cfg"]
            )
        except Exception:
            return False

    def build_index(self, *, force: bool = False) -> Dict[str, Any]:
        if not force and self.is_index_valid():
            return json.loads(self.manifest_path.read_text(encoding="utf-8"))

        self.index_dir.mkdir(parents=True, exist_ok=True)
        tmp_db = self.index_dir / f"lite.{os.getpid()}.{secrets.token_hex(4)}.sqlite3.tmp"
        tmp_db.unlink(missing_ok=True)

        conn = sqlite3.connect(str(tmp_db))
        try:
            conn.execute("CREATE TABLE docs (id INTEGER PRIMARY KEY, doc TEXT, title TEXT, heading TEXT, body TEXT, tokens TEXT)")
            if self.fts5_available:
                conn.execute("CREATE VIRTUAL TABLE docs_fts USING fts5(tokens, content='docs', content_rowid='id', tokenize='unicode61')")

            doc_count = 0
            for md_path in sorted(self.wiki_root.rglob("*.md")):
                rel = md_path.relative_to(self.wiki_root).as_posix()
                raw = md_path.read_text(encoding="utf-8", errors="ignore")
                title = md_path.stem
                for ln in raw.splitlines()[:5]:
                    if ln.startswith("# "):
                        title = ln[2:].strip()
                        break

                for ch in _chunk_markdown(raw):
                    tok_str = tokenize_for_fts(f"{title} {ch['heading']} {ch['text']}")
                    cur = conn.execute(
                        "INSERT INTO docs (doc, title, heading, body, tokens) VALUES (?, ?, ?, ?, ?)",
                        (rel, title, ch["heading"], ch["text"], tok_str),
                    )
                    if self.fts5_available:
                        conn.execute("INSERT INTO docs_fts (rowid, tokens) VALUES (?, ?)", (cur.lastrowid, tok_str))
                    doc_count += 1

            conn.commit()
        finally:
            conn.close()

        os.replace(tmp_db, self.db_path)
        manifest = self._expected_manifest()
        manifest["built_at"] = datetime.now(timezone.utc).isoformat()
        manifest["doc_chunks"] = doc_count
        tmp_man = self.index_dir / f"manifest.{os.getpid()}.{secrets.token_hex(4)}.tmp"
        tmp_man.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp_man, self.manifest_path)
        return manifest

    def _ensure_ready(self) -> None:
        if not self.is_index_valid():
            with self._build_lock:
                if not self.is_index_valid():
                    self.build_index()

    def search_wiki(self, query: str, k: int = 5) -> Dict[str, Any]:
        self._ensure_ready()
        k = max(1, min(20, int(k)))
        expanded_q, expanded_terms = self.expander.expand(query)
        q_tokens = list(dict.fromkeys(tokenize_text(expanded_q)))
        if not q_tokens:
            return {"mode": "lite", "query": query, "expanded_terms": expanded_terms, "results": []}

        conn = sqlite3.connect(str(self.db_path))
        try:
            results: List[Dict[str, Any]] = []
            if self.fts5_available:
                fts_q = " OR ".join(f'"{t.replace(chr(34), "")}"' for t in q_tokens[:24])
                rows = conn.execute(
                    """
                    SELECT d.doc, d.title, d.heading, d.body, bm25(docs_fts) AS rank
                    FROM docs_fts
                    JOIN docs d ON d.id = docs_fts.rowid
                    WHERE docs_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (fts_q, k),
                ).fetchall()
                for doc, title, heading, body, rank in rows:
                    results.append(
                        {
                            "doc": doc,
                            "title": title,
                            "heading": heading,
                            "snippet": body[:SNIPPET_MAX_CHARS],
                            "score": round(float(-rank), 4),
                        }
                    )
            else:
                rows = conn.execute("SELECT doc, title, heading, body, tokens FROM docs").fetchall()
                q_set = set(q_tokens)
                scored = []
                for doc, title, heading, body, tok_str in rows:
                    cnt = Counter(tok_str.split())
                    score = sum(math.log1p(cnt[t]) for t in q_set if t in cnt)
                    if score > 0:
                        scored.append((score, doc, title, heading, body))
                scored.sort(key=lambda x: x[0], reverse=True)
                for score, doc, title, heading, body in scored[:k]:
                    results.append(
                        {
                            "doc": doc,
                            "title": title,
                            "heading": heading,
                            "snippet": body[:SNIPPET_MAX_CHARS],
                            "score": round(float(score), 4),
                        }
                    )
            return {"mode": "lite", "query": query, "expanded_terms": expanded_terms, "results": results}
        finally:
            conn.close()

    def get_page(self, doc: str, heading: Optional[str] = None, max_chars: int = 8000) -> Dict[str, Any]:
        target = (self.wiki_root / doc).resolve()
        if not target.is_relative_to(self.wiki_root) or not target.is_file() or target.suffix.lower() != ".md":
            raise FileNotFoundError(f"Wiki page not found: {doc}")
        raw = target.read_text(encoding="utf-8", errors="ignore")
        if heading:
            for ch in _chunk_markdown(raw, max_chars=max_chars):
                if heading.lower() in ch["heading"].lower():
                    raw = ch["text"]
                    break
        truncated = len(raw) > max_chars
        return {"doc": doc, "heading": heading, "content": raw[:max_chars], "truncated": truncated}

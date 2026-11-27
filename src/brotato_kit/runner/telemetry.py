"""Structured death telemetry recording and retrieval under state_dir."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class TelemetryStore:
    def __init__(self, state_dir: Path) -> None:
        self.path = state_dir / "death_reports.jsonl"

    def record_death(self, report: Dict[str, Any]) -> Dict[str, Any]:
        entry = dict(report)
        entry.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def recent_deaths(self, limit: int = 5) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = [ln for ln in self.path.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
        out: List[Dict[str, Any]] = []
        for ln in lines[-max(1, min(limit, 50)):]:
            try:
                out.append(json.loads(ln))
            except Exception:
                continue
        return list(reversed(out))

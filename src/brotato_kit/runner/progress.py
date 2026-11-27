"""Progress synchronization to state_dir/progress.md and state_dir/progress.json."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class ProgressStore:
    def __init__(self, state_dir: Path) -> None:
        self.state_dir = state_dir
        self.md_path = state_dir / "progress.md"
        self.json_path = state_dir / "progress.json"

    def sync(self, progress_data: Dict[str, Any], recent_notes: List[str] | None = None) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        summary = progress_data.get("summary") or {}
        cleared = progress_data.get("cleared_d5") or []
        pending = progress_data.get("pending_d5") or []

        payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "summary": summary,
            "cleared_d5": cleared,
            "pending_d5": pending,
            "recent_notes": recent_notes or [],
        }
        tmp_j = self.json_path.with_suffix(".json.tmp")
        tmp_j.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp_j, self.json_path)

        lines = [
            "# Brotato Autonomous Clear Progress",
            "",
            f"- Updated: {payload['updated_at']}",
            f"- Cleared: {summary.get('cleared_d5_count', len(cleared))} / {summary.get('total_characters', len(cleared) + len(pending))}",
            f"- Remaining unlocked: {len(pending)}",
            "",
        ]
        if recent_notes:
            lines.append("## Recent Runs")
            lines.extend(recent_notes)
            lines.append("")
        tmp_m = self.md_path.with_suffix(".md.tmp")
        tmp_m.write_text("\n".join(lines), encoding="utf-8")
        os.replace(tmp_m, self.md_path)

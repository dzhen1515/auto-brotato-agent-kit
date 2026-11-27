"""Single-template Harness adapter generator (Claude Code, Cursor, Antigravity, Codex CLI) + safe config merger."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Optional

VERIFIED_VERSIONS = {
    "claude-code": "Claude Code CLI (2025/2026, .mcp.json)",
    "cursor": "Cursor IDE (.cursor/mcp.json with ${workspaceFolder})",
    "antigravity": "Google Antigravity (user-level ~/.gemini/config/mcp_config.json)",
    "codex": "OpenAI Codex CLI (.codex/config.toml / ~/.codex/config.toml, tool_timeout_sec=90)",
}


def generate_harness_config(
    harness: str,
    *,
    project_root: Optional[Path] = None,
    use_uv: bool = True,
) -> str:
    """Render harness-specific MCP configuration from a single unified definition."""
    h = harness.strip().lower()
    proj = str(project_root.resolve()) if project_root else "."

    def _entry(server_name: str, mode: str) -> Dict[str, Any]:
        if use_uv:
            if h == "cursor":
                p_arg = "${workspaceFolder}"
            elif h == "claude-code" and project_root is None:
                p_arg = "."
            else:
                p_arg = proj
            return {
                "command": "uv",
                "args": ["run", "--project", p_arg, "brotato-kit", "mcp", mode],
                "env": {"PYTHONUTF8": "1"},
            }
        return {
            "command": sys.executable,
            "args": ["-m", "brotato_kit.cli", "mcp", mode],
            "env": {"PYTHONUTF8": "1"},
        }

    if h in {"claude-code", "cursor", "antigravity"}:
        payload = {
            "mcpServers": {
                "brotato-controller": _entry("brotato-controller", "controller"),
                "brotato-rag": _entry("brotato-rag", "rag"),
            }
        }
        return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    if h == "codex":
        ctrl = _entry("brotato-controller", "controller")
        rag = _entry("brotato-rag", "rag")
        lines = [
            f"# Generated for {VERIFIED_VERSIONS['codex']}",
            "[mcp_servers.brotato-controller]",
            f'command = {json.dumps(ctrl["command"])}',
            f'args = {json.dumps(ctrl["args"])}',
            "tool_timeout_sec = 90",
            'env = { PYTHONUTF8 = "1" }',
            "",
            "[mcp_servers.brotato-rag]",
            f'command = {json.dumps(rag["command"])}',
            f'args = {json.dumps(rag["args"])}',
            "tool_timeout_sec = 90",
            'env = { PYTHONUTF8 = "1" }',
            "",
        ]
        return "\n".join(lines)

    raise ValueError(f"Unsupported harness: {harness}. Choose from: {list(VERIFIED_VERSIONS)}")


def merge_user_json_mcp_config(target_path: Path, project_root: Path, *, use_uv: bool = True) -> Dict[str, Any]:
    """
    Safely merge ONLY `brotato-controller` and `brotato-rag` keys into an existing user-level
    mcp_config.json (e.g., Antigravity). Creates a .bak backup first and NEVER touches other servers.
    """
    existing: Dict[str, Any] = {}
    if target_path.exists():
        shutil.copy2(target_path, target_path.with_suffix(".json.bak"))
        existing = json.loads(target_path.read_text(encoding="utf-8"))
    servers = existing.setdefault("mcpServers", {})
    generated = json.loads(generate_harness_config("antigravity", project_root=project_root, use_uv=use_uv))
    servers["brotato-controller"] = generated["mcpServers"]["brotato-controller"]
    servers["brotato-rag"] = generated["mcpServers"]["brotato-rag"]

    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = target_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target_path)
    return {"updated": str(target_path), "backup": str(target_path.with_suffix(".json.bak"))}

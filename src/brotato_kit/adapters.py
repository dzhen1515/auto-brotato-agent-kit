"""Single-template Harness adapter generator (Claude Code, Cursor, Antigravity, Codex CLI) + safe config merger."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from .errors import CONFIG_INVALID, KitError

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
                "args": ["run", "--directory", p_arg, "brotato-kit", "mcp", mode],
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
            "startup_timeout_sec = 60",
            "tool_timeout_sec = 90",
            'env = { PYTHONUTF8 = "1" }',
            "",
            "[mcp_servers.brotato-rag]",
            f'command = {json.dumps(rag["command"])}',
            f'args = {json.dumps(rag["args"])}',
            "startup_timeout_sec = 60",
            "tool_timeout_sec = 90",
            'env = { PYTHONUTF8 = "1" }',
            "",
        ]
        return "\n".join(lines)

    raise ValueError(f"Unsupported harness: {harness}. Choose from: {list(VERIFIED_VERSIONS)}")


def merge_user_json_mcp_config(
    target_path: Path, project_root: Path, *, use_uv: bool = True, check_only: bool = False
) -> Dict[str, Any]:
    """Compare or merge the two managed MCP entries. Preserve user options and the last real backup."""
    try:
        exists = target_path.exists()
        existing = json.loads(target_path.read_text(encoding="utf-8-sig")) if exists else {}
    except (OSError, ValueError) as exc:
        raise KitError(CONFIG_INVALID, f"Cannot read {target_path}: {exc}", "Check file access and JSON syntax.") from exc
    if not isinstance(existing, dict) or not isinstance(existing.get("mcpServers", {}), dict):
        raise KitError(CONFIG_INVALID, f"Expected a JSON object with an mcpServers object in {target_path}")
    servers = existing.setdefault("mcpServers", {})
    generated = json.loads(generate_harness_config("antigravity", project_root=project_root, use_uv=use_uv))
    changed = False
    for name, entry in generated["mcpServers"].items():
        previous = servers.get(name, {})
        if not isinstance(previous, dict) or not isinstance(previous.get("env", {}), dict):
            raise KitError(CONFIG_INVALID, f"Invalid {name} entry or env in {target_path}")
        merged = {**previous, **entry, "env": {**previous.get("env", {}), **entry["env"]}}
        if merged != previous:
            changed = True
            servers[name] = merged

    if check_only or not changed:
        return {"changed": changed, "updated": None, "backup": None}
    target_path.parent.mkdir(parents=True, exist_ok=True)
    backup = target_path.with_suffix(".json.bak") if exists else None
    f = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target_path.parent, delete=False)
    tmp = Path(f.name)
    try:
        with f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
            f.write("\n")
        if backup:
            shutil.copy2(target_path, backup)
        tmp.replace(target_path)
    finally:
        tmp.unlink(missing_ok=True)
    return {"changed": True, "updated": str(target_path), "backup": str(backup) if backup else None}

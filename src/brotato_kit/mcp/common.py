"""Shared MCP 2.x stdio utilities: UTF-8 discipline, stderr-only logging, structured CallToolResult envelopes."""

from __future__ import annotations

import json
import logging
import sys
from typing import Any, Dict

from mcp import types

from ..errors import KitError


def configure_mcp_stdio() -> None:
    """Enforce UTF-8 on stdin/stdout (prevent cp950 crashes on Windows) and route all logs to stderr."""
    for stream_name in ("stdin", "stdout"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="[%(levelname)s] %(name)s: %(message)s",
        force=True,
    )


def ok_result(payload: Dict[str, Any]) -> types.CallToolResult:
    """Return structured success CallToolResult with matching JSON text content."""
    text = json.dumps(payload, ensure_ascii=False)
    return types.CallToolResult(
        is_error=False,
        structured_content=payload,
        content=[types.TextContent(type="text", text=text)],
    )


def err_result(err: KitError | Exception, default_code: str = "E_INTERNAL") -> types.CallToolResult:
    """Return structured error CallToolResult with is_error=True and {code, message, hint}."""
    if isinstance(err, KitError):
        payload = err.to_dict()
    else:
        payload = {"code": default_code, "message": str(err), "hint": ""}
    text = json.dumps(payload, ensure_ascii=False)
    return types.CallToolResult(
        is_error=True,
        structured_content=payload,
        content=[types.TextContent(type="text", text=text)],
    )

"""brotato-rag MCP server (2 read-only async text tools over fixed offline SQLite FTS5 + EN/ZH glossary)."""

from __future__ import annotations

from typing import Optional

import anyio
from mcp import types
from mcp.server.mcpserver import MCPServer

from ..config import KitConfig, load_config
from ..errors import E_BAD_REQUEST, KitError
from ..rag.lite_engine import LiteRAGEngine
from .common import configure_mcp_stdio, err_result, ok_result


def create_rag_server(cfg: Optional[KitConfig] = None) -> MCPServer:
    conf = cfg or load_config()
    mcp = MCPServer("brotato-rag")
    engine = LiteRAGEngine(conf.cache_dir)
    READ_ONLY = types.ToolAnnotations(read_only_hint=True, destructive_hint=False)

    @mcp.tool(annotations=READ_ONLY)
    async def search_wiki(query: str, k: int = 5) -> types.CallToolResult:
        """Search fixed offline Brotato Wiki & Mod text docs via SQLite FTS5 + CJK/EN glossary expansion."""
        def _do():
            if not query.strip():
                raise KitError(E_BAD_REQUEST, "Query cannot be empty", "Provide search keywords.")
            return engine.search_wiki(query, k=k)

        try:
            return ok_result(await anyio.to_thread.run_sync(_do))
        except Exception as exc:
            return err_result(exc)

    @mcp.tool(annotations=READ_ONLY)
    async def get_page(doc: str, heading: Optional[str] = None) -> types.CallToolResult:
        """Read a Wiki page (relative POSIX path from search_wiki) up to 8000 chars with truncated flag."""
        try:
            res = await anyio.to_thread.run_sync(lambda: engine.get_page(doc, heading=heading, max_chars=8000))
            return ok_result(res)
        except FileNotFoundError as exc:
            return err_result(KitError(E_BAD_REQUEST, str(exc), "Use a `doc` path returned by `search_wiki`."))
        except Exception as exc:
            return err_result(exc)

    return mcp


def run_rag_stdio(cfg: Optional[KitConfig] = None) -> None:
    configure_mcp_stdio()
    server = create_rag_server(cfg)
    server.run(transport="stdio")

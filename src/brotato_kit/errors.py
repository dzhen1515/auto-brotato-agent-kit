"""Canonical error codes and structured exception types for brotato-agent-kit."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


# Mod-side error codes (AgentBridge Protocol v1)
E_AUTH = "E_AUTH"
E_PROTOCOL_VERSION = "E_PROTOCOL_VERSION"
E_TOO_LARGE = "E_TOO_LARGE"
E_BUSY = "E_BUSY"
E_BAD_REQUEST = "E_BAD_REQUEST"
E_UNKNOWN_CMD = "E_UNKNOWN_CMD"
E_LEASE_REQUIRED = "E_LEASE_REQUIRED"
E_LEASE_HELD = "E_LEASE_HELD"
E_SEQ_STALE = "E_SEQ_STALE"
E_INVALID_STATE = "E_INVALID_STATE"
E_INTERNAL = "E_INTERNAL"

# Python / MCP-side error codes
GAME_NOT_RUNNING = "GAME_NOT_RUNNING"
GAME_UNREACHABLE = "GAME_UNREACHABLE"
SETUP_REQUIRED = "SETUP_REQUIRED"
RUNNER_ACTIVE = "RUNNER_ACTIVE"
JOB_NOT_FOUND = "JOB_NOT_FOUND"
STRATEGY_INVALID = "STRATEGY_INVALID"
STRATEGY_CONFLICT = "STRATEGY_CONFLICT"
CONFIG_INVALID = "CONFIG_INVALID"
DEPLOY_GAME_RUNNING = "DEPLOY_GAME_RUNNING"


@dataclass
class KitError(Exception):
    """Structured error carrying canonical code, human message, and actionable hint."""

    code: str
    message: str
    hint: str = ""
    details: dict[str, Any] | None = None

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "hint": self.hint,
        }
        if self.details:
            payload["details"] = self.details
        return payload

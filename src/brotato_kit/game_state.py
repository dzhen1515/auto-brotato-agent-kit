"""Read AgentBridge v1 snapshots and older flat replay fixtures without modifying either."""

from __future__ import annotations

from typing import Any


def player_snapshot(state: dict[str, Any]) -> dict[str, Any]:
    player = dict(state.get("player") or {})
    combat = state.get("combat") or {}
    for key in ("hp", "max_hp"):
        if player.get(key) is None and key in combat:
            player[key] = combat[key]
    # _get_p0_items emits one {id, name, count} per item. Rules expect {id: count}.
    items = player.get("items") or {}
    if isinstance(items, list):
        items = {row["id"]: int(row.get("count", 1)) for row in items if row.get("id")}
    player["items"] = items
    return player


def condition_vars(player: dict[str, Any], gold: int | None = None) -> dict[str, Any]:
    return {
        "hp": float(player.get("hp") or 0),
        "gold": float((player.get("gold") or 0) if gold is None else gold),
        "weapons_count": len(player.get("weapons") or []),
        "items_count": sum(int(v) for v in (player.get("items") or {}).values()),
    }


def upgrade_options(state: dict[str, Any]) -> list[dict[str, Any]]:
    upgrades = state.get("upgrades") or []
    if isinstance(upgrades, dict):
        return upgrades.get("options") or []
    return upgrades


def reroll_price(shop: dict[str, Any]) -> int | None:
    price = shop.get("reroll_price", shop.get("reroll_cost"))
    return int(price) if price is not None else None


def death_report(state: dict[str, Any], character_id: str) -> dict[str, Any]:
    player = player_snapshot(state)
    result = state.get("run_result") or {}
    character = player.get("character")
    return {
        **result,
        "character_id": (character.get("id") if isinstance(character, dict) else character) or character_id,
        "wave_reached": result.get("wave_reached", player.get("wave", 0)),
        "stats_at_death": player.get("stats") or {},
        "items": player["items"],
        "weapons": player.get("weapons") or [],
        "gold": player.get("gold", 0),
    }

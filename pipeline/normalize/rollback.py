"""Pure helpers for detecting GRID feed sessions, game rollbacks, and `!` reversal events."""

from __future__ import annotations

from typing import Any


def is_reversal_event(event_type: str) -> bool:
    """Return True if a GRID event type carries the `!` reversal prefix on its action."""
    parts = event_type.split("-")
    return len(parts) >= 2 and parts[1].startswith("!")


def reversed_base_type(event_type: str) -> str | None:
    """Map `actor-!action-target` back to `actor-action-target`, or None if not a reversal."""
    parts = event_type.split("-", 2)
    if len(parts) == 3 and parts[1].startswith("!"):
        return f"{parts[0]}-{parts[1][1:]}-{parts[2]}"
    return None


def extract_rolled_back_game_id(event: dict[str, Any]) -> str | None:
    """Extract the rolled-back `game_id` from a `series-!started-game` event."""
    if event.get("type") != "series-!started-game":
        return None
    target = event.get("target")
    if isinstance(target, dict) and isinstance(target.get("id"), str):
        return str(target["id"])
    delta = event.get("seriesStateDelta")
    if isinstance(delta, dict):
        games = delta.get("games")
        if isinstance(games, list) and games and isinstance(games[0], dict):
            gid = games[0].get("id")
            if isinstance(gid, str):
                return gid
    return None

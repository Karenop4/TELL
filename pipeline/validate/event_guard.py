"""Security and schema guards for untrusted JSONL streams and file paths."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Full-state GRID envelopes in long VALORANT games reach ~3 MiB; 8 MiB caps memory safely.
DEFAULT_MAX_LINE_BYTES: int = 8 * 1024 * 1024
DEFAULT_MAX_JSON_DEPTH: int = 32


class InputValidationError(ValueError):
    """Raised when an untrusted input file, path, or JSON payload violates safety limits."""


@dataclass(frozen=True)
class GuardLimits:
    """Explicit safety limits for streaming untrusted JSONL feeds."""

    max_line_bytes: int = DEFAULT_MAX_LINE_BYTES
    max_json_depth: int = DEFAULT_MAX_JSON_DEPTH


def resolve_within_root(root: Path, relative_or_child: Path | str) -> Path:
    """Resolve a path and enforce that it stays strictly inside `root`."""
    resolved_root = root.resolve(strict=False)
    candidate = Path(relative_or_child)
    if candidate.is_absolute():
        resolved_candidate = candidate.resolve(strict=False)
    else:
        resolved_candidate = (resolved_root / candidate).resolve(strict=False)
    try:
        resolved_candidate.relative_to(resolved_root)
    except ValueError as exc:
        msg = f"Path escapes allowed root: {relative_or_child!r}"
        raise InputValidationError(msg) from exc
    return resolved_candidate


def check_json_depth(value: object, max_depth: int = DEFAULT_MAX_JSON_DEPTH) -> None:
    """Iteratively verify that a parsed JSON structure does not exceed `max_depth`."""
    stack: list[tuple[object, int]] = [(value, 1)]
    while stack:
        current, depth = stack.pop()
        if depth > max_depth:
            msg = f"JSON nesting depth exceeds limit of {max_depth}"
            raise InputValidationError(msg)
        if isinstance(current, dict):
            next_depth = depth + 1
            for v in current.values():
                if isinstance(v, (dict, list)):
                    stack.append((v, next_depth))
        elif isinstance(current, list):
            next_depth = depth + 1
            for item in current:
                if isinstance(item, (dict, list)):
                    stack.append((item, next_depth))


def parse_json_line_guarded(raw_line: bytes, limits: GuardLimits | None = None) -> dict[str, Any]:
    """Decode and parse one JSONL line with strict byte-length, depth, and object checks."""
    active_limits = limits if limits is not None else GuardLimits()
    if len(raw_line) > active_limits.max_line_bytes:
        msg = (
            f"JSONL line length {len(raw_line)} bytes exceeds limit "
            f"of {active_limits.max_line_bytes} bytes"
        )
        raise InputValidationError(msg)
    try:
        text = raw_line.decode("utf-8")
        parsed = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        msg = f"Malformed UTF-8/JSON line: {exc}"
        raise InputValidationError(msg) from exc
    if not isinstance(parsed, dict):
        msg = f"Expected JSON object per line, got {type(parsed).__name__}"
        raise InputValidationError(msg)
    check_json_depth(parsed, max_depth=active_limits.max_json_depth)
    return parsed


def validate_grid_envelope(envelope: dict[str, Any]) -> dict[str, Any]:
    """Validate required top-level keys of a GRID event envelope."""
    required_str_keys = ("id", "occurredAt", "seriesId")
    for key in required_str_keys:
        if not isinstance(envelope.get(key), str):
            msg = f"GRID envelope missing string key {key!r}"
            raise InputValidationError(msg)
    if not isinstance(envelope.get("sequenceNumber"), int):
        msg = "GRID envelope missing integer key 'sequenceNumber'"
        raise InputValidationError(msg)
    events = envelope.get("events")
    if not isinstance(events, list):
        msg = "GRID envelope missing list key 'events'"
        raise InputValidationError(msg)
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            msg = "GRID event must be an object with string 'type'"
            raise InputValidationError(msg)
    return envelope


def validate_supplement_record(record: dict[str, Any]) -> dict[str, Any]:
    """Validate required fields of a VALORANT ability supplement record."""
    for key in ("series_id", "game_id", "occurred_at", "player_id", "quality"):
        if not isinstance(record.get(key), str):
            msg = f"Ability supplement missing string key {key!r}"
            raise InputValidationError(msg)
    if not isinstance(record.get("in_grid"), bool):
        msg = "Ability supplement missing boolean key 'in_grid'"
        raise InputValidationError(msg)
    return record

"""Streaming .jsonl.zst reader using Python 3.14 standard library zstd."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from compression import zstd
from pathlib import Path
from typing import Any

from pipeline.validate.event_guard import (
    GuardLimits,
    InputValidationError,
    parse_json_line_guarded,
    resolve_within_root,
    validate_grid_envelope,
    validate_supplement_record,
)


def compute_file_sha256(path: Path, root: Path | None = None) -> str:
    """Compute SHA-256 hex digest of a file via chunked streaming."""
    target = resolve_within_root(root, path) if root is not None else path.resolve()
    digest = hashlib.sha256()
    with target.open("rb") as handle:
        while chunk := handle.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def _stream_zst_raw_lines(
    path: Path,
    limits: GuardLimits,
) -> Iterator[bytes]:
    """Yield raw UTF-8 lines from a .jsonl.zst file without decompressing to disk."""
    max_read = limits.max_line_bytes + 1
    with zstd.open(path, "rb") as handle:
        while True:
            raw_line = handle.readline(max_read)
            if not raw_line:
                break
            if len(raw_line) > limits.max_line_bytes and not raw_line.endswith(b"\n"):
                msg = f"JSONL line in {path.name} exceeds limit of {limits.max_line_bytes} bytes"
                raise InputValidationError(msg)
            stripped = raw_line.strip()
            if stripped:
                yield stripped


def stream_grid_envelopes(
    data_root: Path,
    relative_feed_path: str | Path,
    limits: GuardLimits | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream and validate GRID JSONL envelopes from a `.jsonl.zst` file."""
    active_limits = limits if limits is not None else GuardLimits()
    feed_path = resolve_within_root(data_root, relative_feed_path)
    for raw_line in _stream_zst_raw_lines(feed_path, active_limits):
        parsed = parse_json_line_guarded(raw_line, active_limits)
        yield validate_grid_envelope(parsed)


def stream_ability_supplement(
    data_root: Path,
    relative_supplement_path: str | Path,
    limits: GuardLimits | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream and validate VALORANT ability supplement cast records."""
    active_limits = limits if limits is not None else GuardLimits()
    supp_path = resolve_within_root(data_root, relative_supplement_path)
    for raw_line in _stream_zst_raw_lines(supp_path, active_limits):
        parsed = parse_json_line_guarded(raw_line, active_limits)
        yield validate_supplement_record(parsed)

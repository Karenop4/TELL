"""Unit tests for untrusted input security guards."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline.cache.feature_store import FeatureMatrixCache
from pipeline.export.csv_safe import neutralize_csv_cell, render_safe_csv
from pipeline.validate.event_guard import (
    GuardLimits,
    InputValidationError,
    check_json_depth,
    parse_json_line_guarded,
    resolve_within_root,
    validate_grid_envelope,
)


def test_line_size_cap_rejects_oversized_line() -> None:
    limits = GuardLimits(max_line_bytes=64, max_json_depth=16)
    oversized = b'{"a": "' + (b"x" * 100) + b'"}'
    with pytest.raises(InputValidationError, match="exceeds limit"):
        parse_json_line_guarded(oversized, limits=limits)


def test_json_depth_cap_rejects_deeply_nested_payload() -> None:
    nested: dict[str, object] = {}
    cur = nested
    for _ in range(40):
        nxt: dict[str, object] = {}
        cur["k"] = nxt
        cur = nxt
    with pytest.raises(InputValidationError, match="nesting depth"):
        check_json_depth(nested, max_depth=32)

    raw = json.dumps(nested).encode("utf-8")
    with pytest.raises(InputValidationError, match="nesting depth"):
        parse_json_line_guarded(raw, limits=GuardLimits(max_line_bytes=65536, max_json_depth=10))


def test_non_object_json_line_rejected() -> None:
    with pytest.raises(InputValidationError, match="Expected JSON object"):
        parse_json_line_guarded(b"[1, 2, 3]")


def test_path_containment_blocks_traversal(tmp_path: Path) -> None:
    root = tmp_path / "allowed"
    root.mkdir()
    inside = resolve_within_root(root, "sub/file.json")
    assert inside == (root / "sub/file.json").resolve(strict=False)

    with pytest.raises(InputValidationError, match="escapes allowed root"):
        resolve_within_root(root, "../outside.json")

    with pytest.raises(InputValidationError, match="escapes allowed root"):
        resolve_within_root(root, "/etc/passwd")


def test_validate_grid_envelope_rejects_missing_fields() -> None:
    with pytest.raises(InputValidationError, match="missing string key"):
        validate_grid_envelope({"occurredAt": "2025-01-01T00:00:00Z", "seriesId": "1"})

    with pytest.raises(InputValidationError, match="missing list key"):
        validate_grid_envelope(
            {
                "id": "e1",
                "occurredAt": "2025-01-01T00:00:00Z",
                "seriesId": "1",
                "sequenceNumber": 1,
            }
        )


def test_cache_rejects_unsafe_tokens(tmp_path: Path) -> None:
    cache = FeatureMatrixCache(tmp_path / "cache")
    with pytest.raises(InputValidationError, match="Unsafe cache key token"):
        cache.get("../evil", "abcdef1234567890", "0.1.0", "1234567890abcdef")


def test_csv_formula_injection_neutralization() -> None:
    assert neutralize_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert neutralize_csv_cell("+1+1") == "'+1+1"
    assert neutralize_csv_cell("-2+3") == "'-2+3"
    assert neutralize_csv_cell("@SUM(A1:A2)") == "'@SUM(A1:A2)"
    assert neutralize_csv_cell("Cloud9") == "Cloud9"
    csv_out = render_safe_csv(["team", "note"], [["=EVIL()", "safe"]])
    assert "'=EVIL(),safe" in csv_out

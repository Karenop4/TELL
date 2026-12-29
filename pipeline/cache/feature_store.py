"""Canonical JSON per-series Feature Matrix Cache with strict path containment."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

from pipeline.normalize.rounds import Side
from pipeline.registry.base import BehaviorObservation, FeatureRow, SeriesFeatureMatrix
from pipeline.validate.event_guard import InputValidationError, resolve_within_root

_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _require_safe_token(value: str, label: str) -> str:
    if not value or not _SAFE_TOKEN_RE.match(value):
        msg = f"Unsafe cache key token for {label}: {value!r}"
        raise InputValidationError(msg)
    return value


def _serialize_matrix(matrix: SeriesFeatureMatrix) -> dict[str, Any]:
    rows_out: list[dict[str, Any]] = []
    for row in matrix.rows:
        beh_serialized: dict[str, dict[str, Any] | None] = {}
        for bid, obs in sorted(row.behaviors.items()):
            if obs is None:
                beh_serialized[bid] = None
            else:
                beh_serialized[bid] = {
                    "occurred": obs.occurred,
                    "norm_x": obs.norm_x,
                    "norm_y": obs.norm_y,
                    "zone_id": obs.zone_id,
                    "point_kind": obs.point_kind,
                }
        rows_out.append(
            {
                "series_id": row.series_id,
                "series_date": row.series_date,
                "game_id": row.game_id,
                "map_id": row.map_id,
                "round_number": row.round_number,
                "team_id": row.team_id,
                "side": row.side,
                "conditions": {k: row.conditions[k] for k in sorted(row.conditions)},
                "behaviors": beh_serialized,
            }
        )
    return {
        "series_id": matrix.series_id,
        "series_date": matrix.series_date,
        "file_sha256": matrix.file_sha256,
        "pipeline_version": matrix.pipeline_version,
        "registry_hash": matrix.registry_hash,
        "map_bounds_by_map": matrix.map_bounds_by_map,
        "rows": rows_out,
    }


def _deserialize_matrix(raw: dict[str, Any]) -> SeriesFeatureMatrix:
    rows: list[FeatureRow] = []
    for item in raw.get("rows", []):
        behaviors: dict[str, BehaviorObservation | None] = {}
        for bid, bval in item.get("behaviors", {}).items():
            if bval is None:
                behaviors[bid] = None
            else:
                behaviors[bid] = BehaviorObservation(
                    occurred=bool(bval["occurred"]),
                    norm_x=float(bval["norm_x"]) if bval.get("norm_x") is not None else None,
                    norm_y=float(bval["norm_y"]) if bval.get("norm_y") is not None else None,
                    zone_id=str(bval["zone_id"]) if bval.get("zone_id") is not None else None,
                    point_kind=(
                        str(bval["point_kind"]) if bval.get("point_kind") is not None else None
                    ),
                )
        side_raw = str(item["side"])
        if side_raw not in ("attack", "defense"):
            msg = f"Invalid side in cache: {side_raw!r}"
            raise InputValidationError(msg)
        rows.append(
            FeatureRow(
                series_id=str(item["series_id"]),
                series_date=str(item["series_date"]),
                game_id=str(item["game_id"]),
                map_id=str(item["map_id"]),
                round_number=int(item["round_number"]),
                team_id=str(item["team_id"]),
                side=cast(Side, side_raw),
                conditions={
                    str(k): (bool(v) if v is not None else None)
                    for k, v in item.get("conditions", {}).items()
                },
                behaviors=behaviors,
            )
        )
    return SeriesFeatureMatrix(
        series_id=str(raw["series_id"]),
        series_date=str(raw["series_date"]),
        file_sha256=str(raw["file_sha256"]),
        pipeline_version=str(raw["pipeline_version"]),
        registry_hash=str(raw["registry_hash"]),
        map_bounds_by_map={
            str(m): {str(k): float(v) for k, v in b.items()}
            for m, b in raw.get("map_bounds_by_map", {}).items()
        },
        rows=tuple(rows),
    )


class FeatureMatrixCache:
    """Disk-backed JSON cache keyed by `(file_sha256, pipeline_version, registry_hash)`."""

    def __init__(self, cache_root: Path) -> None:
        self._root = cache_root.resolve(strict=False)
        self._root.mkdir(parents=True, exist_ok=True)

    def _entry_path(
        self,
        series_id: str,
        file_sha256: str,
        pipeline_version: str,
        registry_hash: str,
    ) -> Path:
        sid = _require_safe_token(series_id, "series_id")
        fhash = _require_safe_token(file_sha256[:16], "file_sha256")
        pver = _require_safe_token(pipeline_version, "pipeline_version")
        rhash = _require_safe_token(registry_hash, "registry_hash")
        filename = f"{sid}_{fhash}_{pver}_{rhash}.json"
        return resolve_within_root(self._root, filename)

    def get(
        self,
        series_id: str,
        file_sha256: str,
        pipeline_version: str,
        registry_hash: str,
    ) -> SeriesFeatureMatrix | None:
        """Load a cached feature matrix if present and matching all key fields."""
        path = self._entry_path(series_id, file_sha256, pipeline_version, registry_hash)
        if not path.is_file():
            return None
        with path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        if not isinstance(raw, dict):
            return None
        if (
            raw.get("file_sha256") != file_sha256
            or raw.get("pipeline_version") != pipeline_version
            or raw.get("registry_hash") != registry_hash
        ):
            return None
        return _deserialize_matrix(raw)

    def put(self, matrix: SeriesFeatureMatrix) -> Path:
        """Persist a feature matrix deterministically as sorted-key JSON."""
        path = self._entry_path(
            matrix.series_id,
            matrix.file_sha256,
            matrix.pipeline_version,
            matrix.registry_hash,
        )
        canonical = json.dumps(_serialize_matrix(matrix), sort_keys=True, indent=2) + "\n"
        path.write_text(canonical, encoding="utf-8")
        return path

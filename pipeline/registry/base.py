"""Protocols, immutable feature-matrix models, and deterministic registry hashing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Literal, Protocol

from pipeline.normalize.rounds import RoundSnapshot, Side

PositionSemantics = Literal["cast_position", "contact_or_plant", "player_position"]


@dataclass(frozen=True)
class BehaviorObservation:
    """Pure evaluation output of a behavior module on a single round."""

    occurred: bool
    norm_x: float | None = None
    norm_y: float | None = None
    zone_id: str | None = None
    point_kind: str | None = None


class ConditionModule(Protocol):
    """Pure condition extractor: returns True/False if observable, or None if not applicable."""

    @property
    def id(self) -> str: ...
    @property
    def version(self) -> str: ...
    @property
    def label(self) -> str: ...
    @property
    def applicable_sides(self) -> tuple[Side, ...]: ...

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None: ...


class BehaviorModule(Protocol):
    """Pure behavior extractor: returns BehaviorObservation or None if unobservable."""

    @property
    def id(self) -> str: ...
    @property
    def version(self) -> str: ...
    @property
    def label(self) -> str: ...
    @property
    def applicable_sides(self) -> tuple[Side, ...]: ...
    @property
    def position_semantics(self) -> PositionSemantics: ...

    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None: ...


@dataclass(frozen=True)
class FeatureRow:
    """Extracted condition and behavior values for one team-round."""

    series_id: str
    series_date: str
    game_id: str
    map_id: str
    round_number: int
    team_id: str
    side: Side
    conditions: dict[str, bool | None]
    behaviors: dict[str, BehaviorObservation | None]


@dataclass(frozen=True)
class SeriesFeatureMatrix:
    """Cacheable per-series feature matrix keyed by file hash, pipeline version, and registry."""

    series_id: str
    series_date: str
    file_sha256: str
    pipeline_version: str
    registry_hash: str
    map_bounds_by_map: dict[str, dict[str, float]]
    rows: tuple[FeatureRow, ...]


class HabitRegistry:
    """Deterministic registry of condition and behavior modules."""

    def __init__(
        self,
        conditions: tuple[ConditionModule, ...],
        behaviors: tuple[BehaviorModule, ...],
    ) -> None:
        self._conditions: tuple[ConditionModule, ...] = tuple(
            sorted(conditions, key=lambda c: c.id)
        )
        self._behaviors: tuple[BehaviorModule, ...] = tuple(sorted(behaviors, key=lambda b: b.id))
        cond_ids = [c.id for c in self._conditions]
        beh_ids = [b.id for b in self._behaviors]
        if len(cond_ids) != len(set(cond_ids)):
            msg = "Duplicate condition module IDs in registry"
            raise ValueError(msg)
        if len(beh_ids) != len(set(beh_ids)):
            msg = "Duplicate behavior module IDs in registry"
            raise ValueError(msg)

    @property
    def conditions(self) -> tuple[ConditionModule, ...]:
        return self._conditions

    @property
    def behaviors(self) -> tuple[BehaviorModule, ...]:
        return self._behaviors

    def registry_hash(self) -> str:
        """Compute deterministic SHA-256 hash over all registered module IDs and versions."""
        payload = {
            "conditions": [
                {"id": c.id, "version": c.version, "sides": list(c.applicable_sides)}
                for c in self._conditions
            ],
            "behaviors": [
                {
                    "id": b.id,
                    "version": b.version,
                    "sides": list(b.applicable_sides),
                    "position_semantics": b.position_semantics,
                }
                for b in self._behaviors
            ],
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()[:16]

    def extract_series_features(
        self,
        series_id: str,
        series_date: str,
        file_sha256: str,
        pipeline_version: str,
        rounds: tuple[RoundSnapshot, ...],
    ) -> SeriesFeatureMatrix:
        """Evaluate every registered condition and behavior on each round snapshot."""
        rows: list[FeatureRow] = []
        bounds_by_map: dict[str, dict[str, float]] = {}
        for snap in rounds:
            if snap.map_id and snap.map_id not in bounds_by_map:
                bounds_by_map[snap.map_id] = {
                    "min_x": snap.map_bounds.min_x,
                    "max_x": snap.map_bounds.max_x,
                    "min_y": snap.map_bounds.min_y,
                    "max_y": snap.map_bounds.max_y,
                }
            cond_vals: dict[str, bool | None] = {}
            for cond in self._conditions:
                if snap.side in cond.applicable_sides:
                    cond_vals[cond.id] = cond.evaluate(snap)
            beh_vals: dict[str, BehaviorObservation | None] = {}
            for beh in self._behaviors:
                if snap.side in beh.applicable_sides:
                    beh_vals[beh.id] = beh.evaluate(snap)
            rows.append(
                FeatureRow(
                    series_id=snap.series_id,
                    series_date=snap.series_date,
                    game_id=snap.game_id,
                    map_id=snap.map_id,
                    round_number=snap.round_number,
                    team_id=snap.team_id,
                    side=snap.side,
                    conditions=cond_vals,
                    behaviors=beh_vals,
                )
            )
        return SeriesFeatureMatrix(
            series_id=series_id,
            series_date=series_date,
            file_sha256=file_sha256,
            pipeline_version=pipeline_version,
            registry_hash=self.registry_hash(),
            map_bounds_by_map=bounds_by_map,
            rows=tuple(rows),
        )

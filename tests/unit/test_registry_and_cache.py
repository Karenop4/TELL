"""Unit tests for HabitRegistry hashing and FeatureMatrixCache hit/miss determinism."""

from __future__ import annotations

from pathlib import Path

from pipeline.cache.feature_store import FeatureMatrixCache
from pipeline.normalize.rounds import DataQualityFlags, MapBounds, RoundSnapshot, Side
from pipeline.registry.base import BehaviorObservation, HabitRegistry, PositionSemantics


class _DummyCondition:
    id = "cond_prev_loss"
    version = "1.0.0"
    label = "Previous round lost"
    applicable_sides: tuple[Side, ...] = ("attack", "defense")

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        return (not round_snap.prev_round_won) if round_snap.prev_round_won is not None else None


class _DummyBehavior:
    id = "beh_contact_west"
    version = "1.0.0"
    label = "Contact in West half"
    applicable_sides: tuple[Side, ...] = ("attack",)
    position_semantics: PositionSemantics = "contact_or_plant"

    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None:
        if round_snap.first_contact_pos is None:
            return None
        nx, ny = round_snap.map_bounds.normalize(*round_snap.first_contact_pos)
        return BehaviorObservation(
            occurred=nx < 0.5,
            norm_x=round(nx, 4),
            norm_y=round(ny, 4),
            zone_id="nw_sector",
            point_kind="contact",
        )


def _sample_round() -> RoundSnapshot:
    return RoundSnapshot(
        series_id="S100",
        series_date="2025-05-01T10:00:00Z",
        session=1,
        game_id="G1",
        map_id="lotus",
        map_bounds=MapBounds(0.0, 1000.0, 0.0, 1000.0),
        round_number=2,
        team_id="T1",
        opponent_team_id="T2",
        side="attack",
        team_score_before=0,
        opponent_score_before=1,
        won_round=True,
        prev_round_won=False,
        team_loadout_value=18000,
        opponent_loadout_value=21000,
        team_money_start=3200,
        has_operator=False,
        prev_round_lost_operator=False,
        first_contact_pos=(250.0, 750.0),
        plant_pos=None,
        defender_positions_at_t=(),
        operator_position=None,
        early_ability_casts=(),
        data_quality=DataQualityFlags(True, True, False, 2),
    )


def test_registry_hash_changes_on_version_bump_and_cache_invalidates(tmp_path: Path) -> None:
    c1 = _DummyCondition()
    b1 = _DummyBehavior()
    reg_v1 = HabitRegistry(conditions=(c1,), behaviors=(b1,))
    h1 = reg_v1.registry_hash()

    b2 = _DummyBehavior()
    b2.version = "1.1.0"
    reg_v2 = HabitRegistry(conditions=(c1,), behaviors=(b2,))
    h2 = reg_v2.registry_hash()
    assert h1 != h2

    cache = FeatureMatrixCache(tmp_path / "cache")
    mat = reg_v1.extract_series_features(
        series_id="S100",
        series_date="2025-05-01T10:00:00Z",
        file_sha256="a" * 64,
        pipeline_version="0.1.0",
        rounds=(_sample_round(),),
    )
    assert cache.get("S100", "a" * 64, "0.1.0", h1) is None

    p1 = cache.put(mat)
    bytes_first = p1.read_bytes()
    p2 = cache.put(mat)
    assert bytes_first == p2.read_bytes()  # deterministic canonical JSON

    loaded = cache.get("S100", "a" * 64, "0.1.0", h1)
    assert loaded == mat
    # Different registry hash must miss cache
    assert cache.get("S100", "a" * 64, "0.1.0", h2) is None

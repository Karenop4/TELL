"""Unit tests for Wilson 95% CI, lift, chronological splitting, and full backtest determinism."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from pipeline.backtest.engine import run_chronological_backtest
from pipeline.detect.stats import (
    classify_tell_status,
    compute_lift,
    load_thresholds,
    split_series_chronologically,
    wilson_95_interval,
)
from pipeline.export.static_json import write_static_dataset
from pipeline.normalize.rounds import DataQualityFlags, MapBounds, RoundSnapshot
from pipeline.registry.base import HabitRegistry
from pipeline.registry.behaviors.core import default_behaviors
from pipeline.registry.conditions.core import default_conditions


def test_wilson_95_interval_hand_verified_cases() -> None:
    empty = wilson_95_interval(0, 0)
    assert empty.rate is None and empty.ci_low is None and empty.ci_high is None

    half = wilson_95_interval(5, 10)
    assert half.rate == 0.5
    assert half.ci_low is not None and 0.23 < half.ci_low < 0.24
    assert half.ci_high is not None and 0.76 < half.ci_high < 0.77

    perfect = wilson_95_interval(10, 10)
    assert perfect.rate == 1.0
    assert perfect.ci_high == 1.0
    assert perfect.ci_low is not None and 0.72 < perfect.ci_low < 0.73


def test_chronological_split_has_zero_series_overlap_and_respects_order() -> None:
    series = [
        ("2025-03-01T00:00:00Z", "S3"),
        ("2025-01-01T00:00:00Z", "S1"),
        ("2025-05-01T00:00:00Z", "S5"),
        ("2025-02-01T00:00:00Z", "S2"),
        ("2025-04-01T00:00:00Z", "S4"),
    ]
    disc, held = split_series_chronologically(series, 0.6)
    assert disc == {"S1", "S2", "S3"}
    assert held == {"S4", "S5"}
    assert disc.isdisjoint(held)


def test_classify_tell_status() -> None:
    cfg = load_thresholds(Path("pipeline/config/thresholds.json"))
    assert classify_tell_status(10, 0.20, 8, 0.12, cfg) == "held"
    assert classify_tell_status(10, 0.20, 8, -0.05, cfg) == "broke"
    assert classify_tell_status(4, 0.20, 8, 0.12, cfg) == "insufficient_data"
    assert compute_lift(wilson_95_interval(4, 10), wilson_95_interval(7, 10)) == 0.3


def _build_synthetic_rounds_for_series(
    series_id: str, series_date: str
) -> tuple[RoundSnapshot, ...]:
    """Create 12 attack rounds where prev_round_lost strongly triggers West-half plants."""
    rounds: list[RoundSnapshot] = []
    for rnum in range(1, 13):
        prev_lost = rnum % 2 == 0
        # When prev_lost is True -> plant at x=200 (West); else -> plant at x=800 (East)
        pos = (200.0, 700.0) if prev_lost else (800.0, 300.0)
        rounds.append(
            RoundSnapshot(
                series_id=series_id,
                series_date=series_date,
                session=1,
                game_id=f"G_{series_id}",
                map_id="lotus",
                map_bounds=MapBounds(0.0, 1000.0, 0.0, 1000.0),
                round_number=rnum,
                team_id="79",
                opponent_team_id="99",
                side="attack",
                team_score_before=rnum // 2,
                opponent_score_before=(rnum + 1) // 2,
                won_round=not prev_lost,
                prev_round_won=None if rnum == 1 else (not prev_lost),
                team_loadout_value=20000,
                opponent_loadout_value=20000,
                team_money_start=4000,
                has_operator=False,
                prev_round_lost_operator=False,
                first_contact_pos=pos,
                plant_pos=pos,
                defender_positions_at_t=(),
                operator_position=None,
                early_ability_casts=(),
                data_quality=DataQualityFlags(True, True, False, 2),
            )
        )
    return tuple(rounds)


def test_full_backtest_detects_held_tell_matches_schema_and_is_deterministic(
    tmp_path: Path,
) -> None:
    cfg = load_thresholds(Path("pipeline/config/thresholds.json"))
    reg = HabitRegistry(conditions=default_conditions(), behaviors=default_behaviors())

    matrices = [
        reg.extract_series_features(
            series_id=f"S{i}",
            series_date=f"2025-0{i}-01T12:00:00Z",
            file_sha256=f"{i}" * 64,
            pipeline_version="0.1.0",
            rounds=_build_synthetic_rounds_for_series(f"S{i}", f"2025-0{i}-01T12:00:00Z"),
        )
        for i in range(1, 6)
    ]

    manifest, payloads = run_chronological_backtest(
        matrices=matrices,
        registry=reg,
        thresholds=cfg,
        team_names={"79": "Cloud9"},
    )

    # Verify byte-identical export across two runs
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    f1 = write_static_dataset(out1, manifest, payloads)
    f2 = write_static_dataset(out2, manifest, payloads)
    for p1, p2 in zip(f1, f2, strict=True):
        assert p1.read_bytes() == p2.read_bytes()

    # Validate against contracts/v1 JSON Schemas
    schema_reg: Registry = Registry()
    contracts_dir = Path("contracts/v1")
    for sf in sorted(contracts_dir.glob("*.schema.json")):
        sc = json.loads(sf.read_text(encoding="utf-8"))
        res = Resource.from_contents(sc)
        schema_reg = schema_reg.with_resource(sc["$id"], res).with_resource(sf.name, res)

    man_schema = json.loads((contracts_dir / "manifest.schema.json").read_text(encoding="utf-8"))
    team_schema = json.loads((contracts_dir / "team-tells.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(man_schema, registry=schema_reg).validate(manifest)
    Draft202012Validator(team_schema, registry=schema_reg).validate(payloads["79"])

    tells = payloads["79"]["views"][0]["tells"]
    assert len(tells) <= 5
    held_ids = {t["tell_id"] for t in tells if t["status"] == "held"}
    assert "79_lotus_attack_prev_round_lost__first_contact_or_plant_west" in held_ids
    # Ensure no series_id overlap between discovery and heldout
    top = tells[0]
    assert set(top["discovery"]["series_ids"]).isdisjoint(set(top["heldout"]["series_ids"]))

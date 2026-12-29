"""Unit tests for Wilson CI, 3-way split, permutation test, BH-FDR, ranking, and null rate."""

from __future__ import annotations

import json
import random
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from pipeline.backtest.engine import run_chronological_backtest
from pipeline.detect.stats import (
    benjamini_hochberg,
    classify_tell_status,
    compute_lift,
    load_thresholds,
    split_series_chronologically,
    split_series_three_way,
    wilson_95_interval,
    within_series_permutation_p_value,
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


def test_chronological_splits_have_zero_overlap_and_preserve_order() -> None:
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

    d3, h3, l3 = split_series_three_way(series, 0.5, 0.3, 0.2)
    assert d3 == {"S1", "S2"}
    assert h3 == {"S3", "S4"}
    assert l3 == {"S5"}
    assert d3.isdisjoint(h3) and d3.isdisjoint(l3) and h3.isdisjoint(l3)


def test_benjamini_hochberg_and_classify_tell_status() -> None:
    cfg = load_thresholds(Path("pipeline/config/thresholds.json"))
    q = benjamini_hochberg({"h1": 0.002, "h2": 0.04, "h3": 0.50, "h4": 0.80})
    assert q["h1"] == 0.008
    assert q["h2"] == 0.08
    assert q["h3"] == 0.666667
    assert q["h4"] == 0.8

    assert classify_tell_status(10, 0.20, 8, 0.12, cfg, q_value=0.05) == "held"
    # Fails BH-FDR even with positive lift -> must be broke
    assert classify_tell_status(10, 0.20, 8, 0.12, cfg, q_value=0.25) == "broke"
    assert classify_tell_status(10, 0.20, 8, -0.05, cfg, q_value=0.90) == "broke"
    assert classify_tell_status(4, 0.20, 8, 0.12, cfg, q_value=0.01) == "insufficient_data"
    assert compute_lift(wilson_95_interval(4, 10), wilson_95_interval(7, 10)) == 0.3


def test_within_series_permutation_p_value_detects_strong_signal() -> None:
    # 3 series, 10 rounds each: behavior == condition in every round -> observed lift = +0.50
    obs = [([i < 5 for i in range(10)], [i < 5 for i in range(10)]) for _ in range(3)]
    p_val = within_series_permutation_p_value(obs, 0.5, num_permutations=300, seed_key="strong")
    assert p_val is not None and p_val < 0.01


def _build_synthetic_rounds_for_series(
    series_id: str, series_date: str
) -> tuple[RoundSnapshot, ...]:
    """Create 12 attack rounds where prev_round_lost strongly triggers West-half plants."""
    rounds: list[RoundSnapshot] = []
    for rnum in range(1, 13):
        prev_lost = rnum % 2 == 0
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


def test_full_backtest_detects_held_tell_ranks_by_discovery_and_is_deterministic(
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
        for i in range(1, 7)
    ]

    manifest, payloads = run_chronological_backtest(
        matrices=matrices,
        registry=reg,
        thresholds=cfg,
        team_names={"79": "Cloud9"},
    )

    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    f1 = write_static_dataset(out1, manifest, payloads)
    f2 = write_static_dataset(out2, manifest, payloads)
    for p1, p2 in zip(f1, f2, strict=True):
        assert p1.read_bytes() == p2.read_bytes()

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

    # Ranking must be strictly by discovery lift (non-increasing)
    disc_lifts = [
        t["discovery"]["lift"]
        for t in tells
        if t["discovery"]["conditional"]["n"] >= cfg.min_discovery_n
    ]
    assert disc_lifts == sorted(disc_lifts, reverse=True)

    # Zero series_id overlap across discovery, heldout, and lockbox
    top = tells[0]
    d_ids = set(top["discovery"]["series_ids"])
    h_ids = set(top["heldout"]["series_ids"])
    l_ids = set(top["lockbox"]["series_ids"])
    assert d_ids and h_ids and l_ids
    assert d_ids.isdisjoint(h_ids) and d_ids.isdisjoint(l_ids) and h_ids.isdisjoint(l_ids)


def test_null_random_data_yields_almost_no_held_tells() -> None:
    """Pure independent random data (zero true habits) must yield ~0% false-positive held tells."""
    cfg = load_thresholds(Path("pipeline/config/thresholds.json"))
    reg = HabitRegistry(conditions=default_conditions(), behaviors=default_behaviors())
    rng = random.Random(20260112)  # noqa: S311

    matrices = []
    team_names: dict[str, str] = {}
    for team_idx in range(1, 9):
        tid = f"null_team_{team_idx}"
        team_names[tid] = f"Null Team {team_idx}"
        for s_idx in range(1, 11):
            sid = f"NULL_{team_idx}_{s_idx:02d}"
            sdate = f"2025-01-{s_idx:02d}T12:00:00Z"
            rounds: list[RoundSnapshot] = []
            for rnum in range(1, 13):
                # Independent random positions & round states: zero true conditional lift
                x = rng.uniform(50.0, 950.0)
                y = rng.uniform(50.0, 950.0)
                prev_won = None if rnum == 1 else rng.choice([True, False])
                loadout = rng.choice([11000, 21000])
                score_a = rng.randint(0, 11)
                score_b = rng.randint(0, 11)
                rounds.append(
                    RoundSnapshot(
                        series_id=sid,
                        series_date=sdate,
                        session=1,
                        game_id=f"G_{sid}",
                        map_id="lotus",
                        map_bounds=MapBounds(0.0, 1000.0, 0.0, 1000.0),
                        round_number=rnum,
                        team_id=tid,
                        opponent_team_id="opp",
                        side="attack",
                        team_score_before=score_a,
                        opponent_score_before=score_b,
                        won_round=rng.choice([True, False]),
                        prev_round_won=prev_won,
                        team_loadout_value=loadout,
                        opponent_loadout_value=20000,
                        team_money_start=4000,
                        has_operator=rng.random() < 0.25,
                        prev_round_lost_operator=rng.random() < 0.15,
                        first_contact_pos=(x, y),
                        plant_pos=(x, y),
                        defender_positions_at_t=(),
                        operator_position=(x, y),
                        early_ability_casts=(),
                        data_quality=DataQualityFlags(True, True, False, 2),
                    )
                )
            matrices.append(
                reg.extract_series_features(
                    series_id=sid,
                    series_date=sdate,
                    file_sha256=f"{team_idx:02d}{s_idx:02d}" * 16,
                    pipeline_version="0.1.0",
                    rounds=tuple(rounds),
                )
            )

    manifest, payloads = run_chronological_backtest(
        matrices=matrices,
        registry=reg,
        thresholds=cfg,
        team_names=team_names,
    )
    total_held = sum(
        1
        for payload in payloads.values()
        for view in payload["views"]
        for tell in view["tells"]
        if tell["status"] == "held"
    )
    total_hypotheses = int(manifest["hypotheses_tested"])
    assert total_hypotheses >= 200
    # Under pure noise with within-series permutation + BH-FDR, false-positive rate stays near 0%
    assert total_held <= 1, f"Expected <= 1 false-positive held tell under null, got {total_held}"

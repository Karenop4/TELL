"""Deterministic generator for the clearly labeled Synthetic Demo Dataset.

Never reads or touches `STL_DATA_DIR`. Produces schema-valid `manifest.json` and
`teams/<team_id>.json` files demonstrating `held`, `broke`, and `insufficient_data`
tells across Opponent and Mirror (Cloud9 / Cloud9 GC) views, covering all listed
maps and both sides so judges never hit an unpopulated demo view.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from pipeline import PIPELINE_VERSION
from pipeline.detect.stats import (
    ThresholdConfig,
    classify_tell_status,
    compute_lift,
    load_thresholds,
    wilson_95_interval,
)
from pipeline.normalize.zones import zones_for_map_as_dicts
from pipeline.validate.event_guard import resolve_within_root


def _pt(x: float, y: float, split: str, zone_id: str, kind: str) -> dict[str, Any]:
    return {"x": x, "y": y, "split": split, "zone_id": zone_id, "kind": kind}


def _map_entry(
    map_id: str, display_name: str, bounds: tuple[float, float, float, float]
) -> dict[str, Any]:
    min_x, max_x, min_y, max_y = bounds
    return {
        "map_id": map_id,
        "display_name": display_name,
        "coordinate_bounds": {"min_x": min_x, "max_x": max_x, "min_y": min_y, "max_y": max_y},
        "zones": zones_for_map_as_dicts(map_id),
    }


def _build_tell(
    *,
    tell_id: str,
    condition_id: str,
    condition_label: str,
    behavior_id: str,
    behavior_label: str,
    position_semantics: str,
    disc_base: tuple[int, int],
    disc_cond: tuple[int, int],
    held_base: tuple[int, int],
    held_cond: tuple[int, int],
    disc_series: list[str],
    held_series: list[str],
    points: list[dict[str, Any]],
    thresholds: ThresholdConfig,
    p_value: float | None = None,
    q_value: float | None = None,
) -> dict[str, Any]:
    db = wilson_95_interval(*disc_base)
    dc = wilson_95_interval(*disc_cond)
    hb = wilson_95_interval(*held_base)
    hc = wilson_95_interval(*held_cond)
    d_lift = compute_lift(db, dc)
    h_lift = compute_lift(hb, hc)

    # Derive realistic synthetic p/q values consistent with observed lift if omitted
    if p_value is None and dc.n >= thresholds.min_discovery_n and hc.n >= thresholds.min_heldout_n:
        if (
            d_lift is not None
            and h_lift is not None
            and d_lift >= thresholds.min_discovery_lift
            and h_lift >= thresholds.min_heldout_lift
        ):
            p_value = 0.012
            q_value = 0.036
        else:
            p_value = 0.62
            q_value = 0.84

    status = classify_tell_status(dc.n, d_lift, hc.n, h_lift, thresholds, q_value=q_value)
    lb_base = wilson_95_interval(max(0, held_base[0] // 2), max(1, held_base[1] // 2))
    lb_cond = wilson_95_interval(max(0, held_cond[0] // 2), max(1, held_cond[1] // 2))
    lb_lift = compute_lift(lb_base, lb_cond)
    return {
        "tell_id": tell_id,
        "condition_id": condition_id,
        "condition_label": condition_label,
        "behavior_id": behavior_id,
        "behavior_label": behavior_label,
        "position_semantics": position_semantics,
        "status": status,
        "p_value": p_value,
        "q_value": q_value,
        "discovery": {
            "baseline": asdict(db),
            "conditional": asdict(dc),
            "lift": d_lift,
            "series_ids": disc_series,
        },
        "heldout": {
            "baseline": asdict(hb),
            "conditional": asdict(hc),
            "lift": h_lift,
            "series_ids": held_series,
        },
        "lockbox": {
            "baseline": asdict(lb_base),
            "conditional": asdict(lb_cond),
            "lift": lb_lift,
            "series_ids": [f"{held_series[-1]}-LB"] if held_series else [],
        },
        "evidence_points": points,
    }


def _team_payload(
    team_id: str,
    display_name: str,
    hypotheses_tested: int,
    views: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "dataset_kind": "synthetic",
        "team_id": team_id,
        "display_name": display_name,
        "hypotheses_tested": hypotheses_tested,
        "views": views,
    }


def build_synthetic_dataset(
    thresholds: ThresholdConfig,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Build deterministic in-memory `(manifest, team_payloads_by_id)` for the synthetic demo."""
    maps = [
        _map_entry("lotus", "Lotus", (-5000.0, 11000.0, -7000.0, 9000.0)),
        _map_entry("haven", "Haven", (-4000.0, 8000.0, -11000.0, 2000.0)),
        _map_entry("ascent", "Ascent", (-4500.0, 7500.0, -11000.0, 1500.0)),
    ]
    hypotheses_tested = 180

    teams_meta = [
        {
            "team_id": "syn_rival_alpha",
            "display_name": "Apex Vanguard (Synthetic)",
            "series_count": 14,
            "maps_played": ["lotus", "haven", "ascent"],
            "data_file": "teams/syn_rival_alpha.json",
        },
        {
            "team_id": "syn_cloud9",
            "display_name": "Cloud9 (Synthetic Demo)",
            "series_count": 12,
            "maps_played": ["lotus", "haven"],
            "data_file": "teams/syn_cloud9.json",
        },
        {
            "team_id": "syn_cloud9_gc",
            "display_name": "Cloud9 GC (Synthetic Demo)",
            "series_count": 10,
            "maps_played": ["lotus", "haven"],
            "data_file": "teams/syn_cloud9_gc.json",
        },
    ]

    manifest: dict[str, Any] = {
        "schema_version": "1.0.0",
        "pipeline_version": PIPELINE_VERSION,
        "dataset_kind": "synthetic",
        "dataset_label": "Synthetic Demo Dataset (Not Real Match Data)",
        "hypotheses_tested": hypotheses_tested,
        "thresholds": asdict(thresholds),
        "mirror_team_ids": {"cloud9": "syn_cloud9", "cloud9_gc": "syn_cloud9_gc"},
        "maps": maps,
        "teams": teams_meta,
    }

    a_d = ["SYN-1001", "SYN-1002", "SYN-1003", "SYN-1004"]
    a_h = ["SYN-1005", "SYN-1006", "SYN-1007"]
    c9_d, c9_h = ["SYN-2001", "SYN-2002", "SYN-2003"], ["SYN-2004", "SYN-2005"]
    gc_d, gc_h = ["SYN-3001", "SYN-3002", "SYN-3003"], ["SYN-3004", "SYN-3005"]

    alpha_views = [
        {
            "map_id": "lotus",
            "side": "attack",
            "tells": [
                _build_tell(
                    tell_id="syn_alpha_lotus_atk_1",
                    condition_id="prev_round_lost",
                    condition_label="After losing the previous round",
                    behavior_id="first_contact_or_plant_west",
                    behavior_label="First contact or plant hits West half",
                    position_semantics="contact_or_plant",
                    disc_base=(24, 60),
                    disc_cond=(19, 26),
                    held_base=(16, 40),
                    held_cond=(12, 18),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.22, 0.71, "discovery", "nw_wing", "plant"),
                        _pt(0.26, 0.66, "discovery", "nw_wing", "contact"),
                        _pt(0.19, 0.62, "heldout", "nw_wing", "plant"),
                        _pt(0.28, 0.74, "heldout", "nw_wing", "plant"),
                    ],
                    thresholds=thresholds,
                ),
                _build_tell(
                    tell_id="syn_alpha_lotus_atk_2",
                    condition_id="economy_low_buy",
                    condition_label="On low-economy buy (loadout < 15,000)",
                    behavior_id="early_utility_cast_east",
                    behavior_label="Early utility cast from East half (cast position, < 15s)",
                    position_semantics="cast_position",
                    disc_base=(20, 60),
                    disc_cond=(10, 16),
                    held_base=(14, 40),
                    held_cond=(6, 10),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.78, 0.34, "discovery", "se_wing", "ability_cast"),
                        _pt(0.72, 0.41, "discovery", "se_wing", "ability_cast"),
                        _pt(0.81, 0.38, "heldout", "se_wing", "ability_cast"),
                    ],
                    thresholds=thresholds,
                ),
                _build_tell(
                    tell_id="syn_alpha_lotus_atk_3",
                    condition_id="score_trailing",
                    condition_label="When trailing in round score",
                    behavior_id="first_contact_or_plant_north",
                    behavior_label="First contact or plant hits North half",
                    position_semantics="contact_or_plant",
                    disc_base=(28, 60),
                    disc_cond=(16, 24),
                    held_base=(20, 40),
                    held_cond=(7, 16),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.44, 0.78, "discovery", "n_center", "contact"),
                        _pt(0.56, 0.28, "heldout", "s_center", "contact"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "lotus",
            "side": "defense",
            "tells": [
                _build_tell(
                    tell_id="syn_alpha_lotus_def_1",
                    condition_id="operator_owned",
                    condition_label="When holding an Operator",
                    behavior_id="operator_zone_east",
                    behavior_label="Operator player anchors East half",
                    position_semantics="player_position",
                    disc_base=(18, 54),
                    disc_cond=(11, 14),
                    held_base=(12, 36),
                    held_cond=(7, 9),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.76, 0.77, "discovery", "ne_wing", "operator"),
                        _pt(0.79, 0.72, "discovery", "ne_wing", "operator"),
                        _pt(0.73, 0.82, "heldout", "ne_wing", "operator"),
                    ],
                    thresholds=thresholds,
                ),
                _build_tell(
                    tell_id="syn_alpha_lotus_def_2",
                    condition_id="pistol_won_aftermath",
                    condition_label="Round immediately after winning pistol",
                    behavior_id="defender_heavy_west_t15",
                    behavior_label="3+ defenders positioned in West half at t=15s",
                    position_semantics="player_position",
                    disc_base=(19, 54),
                    disc_cond=(4, 5),
                    held_base=(13, 36),
                    held_cond=(2, 3),
                    disc_series=["SYN-1001", "SYN-1002"],
                    held_series=["SYN-1005", "SYN-1006"],
                    points=[
                        _pt(0.25, 0.65, "discovery", "nw_wing", "defender"),
                        _pt(0.29, 0.58, "heldout", "nw_wing", "defender"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "haven",
            "side": "attack",
            "tells": [
                _build_tell(
                    tell_id="syn_alpha_haven_atk_1",
                    condition_id="economy_full_buy",
                    condition_label="On full buy (loadout >= 18,000)",
                    behavior_id="early_utility_ultra_fast_cast",
                    behavior_label="2+ abilities cast in first 5s (cast position)",
                    position_semantics="cast_position",
                    disc_base=(22, 56),
                    disc_cond=(16, 26),
                    held_base=(15, 38),
                    held_cond=(10, 17),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.48, 0.34, "discovery", "s_center", "ability_cast"),
                        _pt(0.52, 0.37, "heldout", "s_center", "ability_cast"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "haven",
            "side": "defense",
            "tells": [
                _build_tell(
                    tell_id="syn_alpha_haven_def_1",
                    condition_id="operator_owned",
                    condition_label="When holding an Operator",
                    behavior_id="operator_zone_west",
                    behavior_label="Operator player anchors West half",
                    position_semantics="player_position",
                    disc_base=(16, 48),
                    disc_cond=(9, 13),
                    held_base=(11, 32),
                    held_cond=(6, 9),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.18, 0.74, "discovery", "nw_wing", "operator"),
                        _pt(0.21, 0.71, "heldout", "nw_wing", "operator"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "ascent",
            "side": "attack",
            "tells": [
                _build_tell(
                    tell_id="syn_alpha_ascent_atk_1",
                    condition_id="prev_round_won",
                    condition_label="After winning the previous round",
                    behavior_id="early_utility_cast_west",
                    behavior_label="Early utility cast from West half (cast position, < 15s)",
                    position_semantics="cast_position",
                    disc_base=(19, 50),
                    disc_cond=(15, 24),
                    held_base=(13, 34),
                    held_cond=(9, 15),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.27, 0.42, "discovery", "sw_sector", "ability_cast"),
                        _pt(0.31, 0.46, "heldout", "sw_sector", "ability_cast"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "ascent",
            "side": "defense",
            "tells": [
                _build_tell(
                    tell_id="syn_alpha_ascent_def_1",
                    condition_id="operator_lost_prev",
                    condition_label="Round immediately after losing an Operator",
                    behavior_id="defender_heavy_east_t15",
                    behavior_label="3+ defenders positioned in East half at t=15s",
                    position_semantics="player_position",
                    disc_base=(20, 50),
                    disc_cond=(7, 10),
                    held_base=(14, 34),
                    held_cond=(3, 7),
                    disc_series=a_d,
                    held_series=a_h,
                    points=[
                        _pt(0.76, 0.68, "discovery", "ne_sector", "defender"),
                        _pt(0.71, 0.61, "heldout", "ne_sector", "defender"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
    ]

    c9_views = [
        {
            "map_id": "lotus",
            "side": "attack",
            "tells": [
                _build_tell(
                    tell_id="syn_c9_lotus_atk_1",
                    condition_id="prev_round_won",
                    condition_label="After winning the previous round",
                    behavior_id="early_utility_cast_west",
                    behavior_label="Early utility cast from West half (cast position, < 15s)",
                    position_semantics="cast_position",
                    disc_base=(22, 55),
                    disc_cond=(18, 25),
                    held_base=(15, 38),
                    held_cond=(11, 16),
                    disc_series=c9_d,
                    held_series=c9_h,
                    points=[
                        _pt(0.24, 0.68, "discovery", "nw_wing", "ability_cast"),
                        _pt(0.21, 0.61, "heldout", "nw_wing", "ability_cast"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "lotus",
            "side": "defense",
            "tells": [
                _build_tell(
                    tell_id="syn_c9_lotus_def_1",
                    condition_id="operator_owned",
                    condition_label="When holding an Operator",
                    behavior_id="operator_zone_west",
                    behavior_label="Operator player anchors West half",
                    position_semantics="player_position",
                    disc_base=(19, 52),
                    disc_cond=(10, 14),
                    held_base=(12, 34),
                    held_cond=(6, 9),
                    disc_series=c9_d,
                    held_series=c9_h,
                    points=[
                        _pt(0.22, 0.72, "discovery", "nw_wing", "operator"),
                        _pt(0.19, 0.69, "heldout", "nw_wing", "operator"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "haven",
            "side": "attack",
            "tells": [
                _build_tell(
                    tell_id="syn_c9_haven_atk_1",
                    condition_id="score_trailing",
                    condition_label="When trailing in round score",
                    behavior_id="first_contact_or_plant_east",
                    behavior_label="First contact or plant hits East half",
                    position_semantics="contact_or_plant",
                    disc_base=(20, 48),
                    disc_cond=(13, 19),
                    held_base=(14, 34),
                    held_cond=(9, 14),
                    disc_series=c9_d,
                    held_series=c9_h,
                    points=[
                        _pt(0.79, 0.66, "discovery", "ne_wing", "plant"),
                        _pt(0.75, 0.62, "heldout", "ne_wing", "plant"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "haven",
            "side": "defense",
            "tells": [
                _build_tell(
                    tell_id="syn_c9_haven_def_1",
                    condition_id="economy_full_buy",
                    condition_label="On full buy (loadout >= 18,000)",
                    behavior_id="defender_heavy_north_t15",
                    behavior_label="3+ defenders positioned in North half at t=15s",
                    position_semantics="player_position",
                    disc_base=(21, 50),
                    disc_cond=(15, 24),
                    held_base=(13, 32),
                    held_cond=(7, 15),
                    disc_series=c9_d,
                    held_series=c9_h,
                    points=[
                        _pt(0.51, 0.72, "discovery", "n_center", "defender"),
                        _pt(0.48, 0.67, "heldout", "n_center", "defender"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
    ]

    c9gc_views = [
        {
            "map_id": "lotus",
            "side": "attack",
            "tells": [
                _build_tell(
                    tell_id="syn_c9gc_lotus_atk_1",
                    condition_id="economy_low_buy",
                    condition_label="On low-economy buy (loadout < 15,000)",
                    behavior_id="early_utility_ultra_fast_cast",
                    behavior_label="2+ abilities cast in first 5s (cast position)",
                    position_semantics="cast_position",
                    disc_base=(16, 46),
                    disc_cond=(9, 14),
                    held_base=(11, 30),
                    held_cond=(6, 10),
                    disc_series=gc_d,
                    held_series=gc_h,
                    points=[
                        _pt(0.31, 0.36, "discovery", "sw_wing", "ability_cast"),
                        _pt(0.28, 0.41, "heldout", "sw_wing", "ability_cast"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "lotus",
            "side": "defense",
            "tells": [
                _build_tell(
                    tell_id="syn_c9gc_lotus_def_1",
                    condition_id="operator_owned",
                    condition_label="When holding an Operator",
                    behavior_id="operator_zone_east",
                    behavior_label="Operator player anchors East half",
                    position_semantics="player_position",
                    disc_base=(15, 44),
                    disc_cond=(8, 11),
                    held_base=(10, 28),
                    held_cond=(5, 7),
                    disc_series=gc_d,
                    held_series=gc_h,
                    points=[
                        _pt(0.77, 0.73, "discovery", "ne_wing", "operator"),
                        _pt(0.74, 0.69, "heldout", "ne_wing", "operator"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "haven",
            "side": "attack",
            "tells": [
                _build_tell(
                    tell_id="syn_c9gc_haven_atk_1",
                    condition_id="prev_round_lost",
                    condition_label="After losing the previous round",
                    behavior_id="first_contact_or_plant_west",
                    behavior_label="First contact or plant hits West half",
                    position_semantics="contact_or_plant",
                    disc_base=(18, 46),
                    disc_cond=(12, 18),
                    held_base=(12, 30),
                    held_cond=(8, 13),
                    disc_series=gc_d,
                    held_series=gc_h,
                    points=[
                        _pt(0.21, 0.68, "discovery", "nw_wing", "contact"),
                        _pt(0.25, 0.72, "heldout", "nw_wing", "plant"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
        {
            "map_id": "haven",
            "side": "defense",
            "tells": [
                _build_tell(
                    tell_id="syn_c9gc_haven_def_1",
                    condition_id="economy_full_buy",
                    condition_label="On full buy (loadout >= 18,000)",
                    behavior_id="defender_heavy_east_t15",
                    behavior_label="3+ defenders positioned in East half at t=15s",
                    position_semantics="player_position",
                    disc_base=(18, 48),
                    disc_cond=(17, 26),
                    held_base=(12, 32),
                    held_cond=(10, 16),
                    disc_series=gc_d,
                    held_series=gc_h,
                    points=[
                        _pt(0.77, 0.64, "discovery", "ne_wing", "defender"),
                        _pt(0.74, 0.59, "heldout", "ne_wing", "defender"),
                    ],
                    thresholds=thresholds,
                ),
            ],
        },
    ]

    return (
        manifest,
        {
            "syn_rival_alpha": _team_payload(
                "syn_rival_alpha", "Apex Vanguard (Synthetic)", hypotheses_tested, alpha_views
            ),
            "syn_cloud9": _team_payload(
                "syn_cloud9", "Cloud9 (Synthetic Demo)", hypotheses_tested, c9_views
            ),
            "syn_cloud9_gc": _team_payload(
                "syn_cloud9_gc", "Cloud9 GC (Synthetic Demo)", hypotheses_tested, c9gc_views
            ),
        },
    )


def export_synthetic_dataset(output_dir: Path, thresholds_path: Path) -> list[Path]:
    """Write deterministic synthetic `manifest.json` and `teams/<team_id>.json` files."""
    thresholds = load_thresholds(thresholds_path)
    manifest, team_payloads = build_synthetic_dataset(thresholds)

    resolved_out = output_dir.resolve(strict=False)
    teams_dir = resolve_within_root(resolved_out, "teams")
    teams_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    manifest_path = resolve_within_root(resolved_out, "manifest.json")
    manifest_path.write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    written.append(manifest_path)

    for team_id in sorted(team_payloads.keys()):
        tpath = resolve_within_root(resolved_out, f"teams/{team_id}.json")
        tpath.write_text(
            json.dumps(team_payloads[team_id], sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        written.append(tpath)

    return written

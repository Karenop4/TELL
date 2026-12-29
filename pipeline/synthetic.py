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
) -> dict[str, Any]:
    db = wilson_95_interval(*disc_base)
    dc = wilson_95_interval(*disc_cond)
    hb = wilson_95_interval(*held_base)
    hc = wilson_95_interval(*held_cond)
    d_lift = compute_lift(db, dc)
    h_lift = compute_lift(hb, hc)
    status = classify_tell_status(dc.n, d_lift, hc.n, h_lift, thresholds)
    return {
        "tell_id": tell_id,
        "condition_id": condition_id,
        "condition_label": condition_label,
        "behavior_id": behavior_id,
        "behavior_label": behavior_label,
        "position_semantics": position_semantics,
        "status": status,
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
        "evidence_points": points,
    }


def build_synthetic_dataset(
    thresholds: ThresholdConfig,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Build deterministic in-memory `(manifest, team_payloads_by_id)` for the synthetic demo."""
    maps = [
        {
            "map_id": "lotus",
            "display_name": "Lotus",
            "coordinate_bounds": {
                "min_x": -5000.0,
                "max_x": 11000.0,
                "min_y": -7000.0,
                "max_y": 9000.0,
            },
            "zones": zones_for_map_as_dicts("lotus"),
        },
        {
            "map_id": "haven",
            "display_name": "Haven",
            "coordinate_bounds": {
                "min_x": -4000.0,
                "max_x": 8000.0,
                "min_y": -11000.0,
                "max_y": 2000.0,
            },
            "zones": zones_for_map_as_dicts("haven"),
        },
        {
            "map_id": "ascent",
            "display_name": "Ascent",
            "coordinate_bounds": {
                "min_x": -4500.0,
                "max_x": 7500.0,
                "min_y": -11000.0,
                "max_y": 1500.0,
            },
            "zones": zones_for_map_as_dicts("ascent"),
        },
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
        "mirror_team_ids": {
            "cloud9": "syn_cloud9",
            "cloud9_gc": "syn_cloud9_gc",
        },
        "maps": maps,
        "teams": teams_meta,
    }

    alpha_disc = ["SYN-1001", "SYN-1002", "SYN-1003", "SYN-1004"]
    alpha_held = ["SYN-1005", "SYN-1006", "SYN-1007"]

    alpha_payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "dataset_kind": "synthetic",
        "team_id": "syn_rival_alpha",
        "display_name": "Apex Vanguard (Synthetic)",
        "hypotheses_tested": hypotheses_tested,
        "views": [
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.22,
                                "y": 0.71,
                                "split": "discovery",
                                "zone_id": "nw_wing",
                                "kind": "plant",
                            },
                            {
                                "x": 0.26,
                                "y": 0.66,
                                "split": "discovery",
                                "zone_id": "nw_wing",
                                "kind": "contact",
                            },
                            {
                                "x": 0.19,
                                "y": 0.62,
                                "split": "heldout",
                                "zone_id": "nw_wing",
                                "kind": "plant",
                            },
                            {
                                "x": 0.28,
                                "y": 0.74,
                                "split": "heldout",
                                "zone_id": "nw_wing",
                                "kind": "plant",
                            },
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.78,
                                "y": 0.34,
                                "split": "discovery",
                                "zone_id": "se_wing",
                                "kind": "ability_cast",
                            },
                            {
                                "x": 0.72,
                                "y": 0.41,
                                "split": "discovery",
                                "zone_id": "se_wing",
                                "kind": "ability_cast",
                            },
                            {
                                "x": 0.81,
                                "y": 0.38,
                                "split": "heldout",
                                "zone_id": "se_wing",
                                "kind": "ability_cast",
                            },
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.44,
                                "y": 0.78,
                                "split": "discovery",
                                "zone_id": "n_center",
                                "kind": "contact",
                            },
                            {
                                "x": 0.56,
                                "y": 0.28,
                                "split": "heldout",
                                "zone_id": "s_center",
                                "kind": "contact",
                            },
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.76,
                                "y": 0.77,
                                "split": "discovery",
                                "zone_id": "ne_wing",
                                "kind": "operator",
                            },
                            {
                                "x": 0.79,
                                "y": 0.72,
                                "split": "discovery",
                                "zone_id": "ne_wing",
                                "kind": "operator",
                            },
                            {
                                "x": 0.73,
                                "y": 0.82,
                                "split": "heldout",
                                "zone_id": "ne_wing",
                                "kind": "operator",
                            },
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
                            {
                                "x": 0.25,
                                "y": 0.65,
                                "split": "discovery",
                                "zone_id": "nw_wing",
                                "kind": "defender",
                            },
                            {
                                "x": 0.29,
                                "y": 0.58,
                                "split": "heldout",
                                "zone_id": "nw_wing",
                                "kind": "defender",
                            },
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.48,
                                "y": 0.34,
                                "split": "discovery",
                                "zone_id": "s_center",
                                "kind": "ability_cast",
                            },
                            {
                                "x": 0.52,
                                "y": 0.37,
                                "split": "heldout",
                                "zone_id": "s_center",
                                "kind": "ability_cast",
                            },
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.18,
                                "y": 0.74,
                                "split": "discovery",
                                "zone_id": "nw_wing",
                                "kind": "operator",
                            },
                            {
                                "x": 0.21,
                                "y": 0.71,
                                "split": "heldout",
                                "zone_id": "nw_wing",
                                "kind": "operator",
                            },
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.27,
                                "y": 0.42,
                                "split": "discovery",
                                "zone_id": "sw_sector",
                                "kind": "ability_cast",
                            },
                            {
                                "x": 0.31,
                                "y": 0.46,
                                "split": "heldout",
                                "zone_id": "sw_sector",
                                "kind": "ability_cast",
                            },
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
                        disc_series=alpha_disc,
                        held_series=alpha_held,
                        points=[
                            {
                                "x": 0.76,
                                "y": 0.68,
                                "split": "discovery",
                                "zone_id": "ne_sector",
                                "kind": "defender",
                            },
                            {
                                "x": 0.71,
                                "y": 0.61,
                                "split": "heldout",
                                "zone_id": "ne_sector",
                                "kind": "defender",
                            },
                        ],
                        thresholds=thresholds,
                    ),
                ],
            },
        ],
    }

    c9_disc = ["SYN-2001", "SYN-2002", "SYN-2003"]
    c9_held = ["SYN-2004", "SYN-2005"]

    c9_payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "dataset_kind": "synthetic",
        "team_id": "syn_cloud9",
        "display_name": "Cloud9 (Synthetic Demo)",
        "hypotheses_tested": hypotheses_tested,
        "views": [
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
                        disc_series=c9_disc,
                        held_series=c9_held,
                        points=[
                            {
                                "x": 0.24,
                                "y": 0.68,
                                "split": "discovery",
                                "zone_id": "nw_wing",
                                "kind": "ability_cast",
                            },
                            {
                                "x": 0.21,
                                "y": 0.61,
                                "split": "heldout",
                                "zone_id": "nw_wing",
                                "kind": "ability_cast",
                            },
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
                        disc_series=c9_disc,
                        held_series=c9_held,
                        points=[
                            {
                                "x": 0.22,
                                "y": 0.72,
                                "split": "discovery",
                                "zone_id": "nw_wing",
                                "kind": "operator",
                            },
                            {
                                "x": 0.19,
                                "y": 0.69,
                                "split": "heldout",
                                "zone_id": "nw_wing",
                                "kind": "operator",
                            },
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
                        disc_series=c9_disc,
                        held_series=c9_held,
                        points=[
                            {
                                "x": 0.79,
                                "y": 0.66,
                                "split": "discovery",
                                "zone_id": "ne_wing",
                                "kind": "plant",
                            },
                            {
                                "x": 0.75,
                                "y": 0.62,
                                "split": "heldout",
                                "zone_id": "ne_wing",
                                "kind": "plant",
                            },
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
                        disc_series=c9_disc,
                        held_series=c9_held,
                        points=[
                            {
                                "x": 0.51,
                                "y": 0.72,
                                "split": "discovery",
                                "zone_id": "n_center",
                                "kind": "defender",
                            },
                            {
                                "x": 0.48,
                                "y": 0.67,
                                "split": "heldout",
                                "zone_id": "n_center",
                                "kind": "defender",
                            },
                        ],
                        thresholds=thresholds,
                    ),
                ],
            },
        ],
    }

    c9gc_disc = ["SYN-3001", "SYN-3002", "SYN-3003"]
    c9gc_held = ["SYN-3004", "SYN-3005"]

    c9gc_payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "dataset_kind": "synthetic",
        "team_id": "syn_cloud9_gc",
        "display_name": "Cloud9 GC (Synthetic Demo)",
        "hypotheses_tested": hypotheses_tested,
        "views": [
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
                        disc_series=c9gc_disc,
                        held_series=c9gc_held,
                        points=[
                            {
                                "x": 0.31,
                                "y": 0.36,
                                "split": "discovery",
                                "zone_id": "sw_wing",
                                "kind": "ability_cast",
                            },
                            {
                                "x": 0.28,
                                "y": 0.41,
                                "split": "heldout",
                                "zone_id": "sw_wing",
                                "kind": "ability_cast",
                            },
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
                        disc_series=c9gc_disc,
                        held_series=c9gc_held,
                        points=[
                            {
                                "x": 0.77,
                                "y": 0.73,
                                "split": "discovery",
                                "zone_id": "ne_wing",
                                "kind": "operator",
                            },
                            {
                                "x": 0.74,
                                "y": 0.69,
                                "split": "heldout",
                                "zone_id": "ne_wing",
                                "kind": "operator",
                            },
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
                        disc_series=c9gc_disc,
                        held_series=c9gc_held,
                        points=[
                            {
                                "x": 0.21,
                                "y": 0.68,
                                "split": "discovery",
                                "zone_id": "nw_wing",
                                "kind": "contact",
                            },
                            {
                                "x": 0.25,
                                "y": 0.72,
                                "split": "heldout",
                                "zone_id": "nw_wing",
                                "kind": "plant",
                            },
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
                        disc_series=c9gc_disc,
                        held_series=c9gc_held,
                        points=[
                            {
                                "x": 0.77,
                                "y": 0.64,
                                "split": "discovery",
                                "zone_id": "ne_wing",
                                "kind": "defender",
                            },
                            {
                                "x": 0.74,
                                "y": 0.59,
                                "split": "heldout",
                                "zone_id": "ne_wing",
                                "kind": "defender",
                            },
                        ],
                        thresholds=thresholds,
                    ),
                ],
            },
        ],
    }

    return (
        manifest,
        {
            "syn_rival_alpha": alpha_payload,
            "syn_cloud9": c9_payload,
            "syn_cloud9_gc": c9gc_payload,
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

"""Pure chronological backtest engine turning feature matrices into ranked Tell payloads."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from typing import Any

from pipeline import PIPELINE_VERSION
from pipeline.detect.stats import (
    ThresholdConfig,
    benjamini_hochberg,
    classify_tell_status,
    compute_lift,
    split_series_three_way,
    wilson_95_interval,
    within_series_permutation_p_value,
)
from pipeline.normalize.zones import zones_for_map_as_dicts
from pipeline.registry.base import FeatureRow, HabitRegistry, SeriesFeatureMatrix

_MAX_EVIDENCE_POINTS = 40


def _display_map_name(map_id: str) -> str:
    return map_id.replace("_", " ").title() if map_id else "Unknown"


def _accumulate_split(
    rows: list[FeatureRow],
    cond_id: str,
    beh_id: str,
    split_name: str,
    max_points: int,
) -> tuple[int, int, int, int, list[dict[str, Any]], list[tuple[list[bool], list[bool]]]]:
    bk = bn = ck = cn = 0
    points: list[dict[str, Any]] = []
    by_series: dict[str, tuple[list[bool], list[bool]]] = defaultdict(lambda: ([], []))
    for r in rows:
        obs = r.behaviors.get(beh_id)
        if obs is None:
            continue
        cond_val = r.conditions.get(cond_id) is True
        s_conds, s_behs = by_series[r.series_id]
        s_conds.append(cond_val)
        s_behs.append(obs.occurred)

        bn += 1
        if obs.occurred:
            bk += 1
        if cond_val:
            cn += 1
            if obs.occurred:
                ck += 1
                if (
                    len(points) < max_points
                    and obs.norm_x is not None
                    and obs.norm_y is not None
                    and obs.zone_id is not None
                    and obs.point_kind is not None
                ):
                    points.append(
                        {
                            "x": obs.norm_x,
                            "y": obs.norm_y,
                            "split": split_name,
                            "zone_id": obs.zone_id,
                            "kind": obs.point_kind,
                        }
                    )
    series_obs = [by_series[sid] for sid in sorted(by_series.keys())]
    return (bk, bn, ck, cn, points, series_obs)


def _discovery_sort_key(
    tell: dict[str, Any], min_discovery_n: int
) -> tuple[int, float, int, str]:
    """Rank strictly by Discovery evidence only — zero peeking at held-out or lockbox."""
    disc_cond = tell["discovery"]["conditional"]
    disc_n = int(disc_cond["n"])
    disc_lift = tell["discovery"]["lift"]
    meets_min_n = 0 if disc_n >= min_discovery_n else 1
    lift_val = float(disc_lift) if disc_lift is not None else -2.0
    return (meets_min_n, -lift_val, -disc_n, str(tell["tell_id"]))


def run_chronological_backtest(
    matrices: list[SeriesFeatureMatrix],
    registry: HabitRegistry,
    thresholds: ThresholdConfig,
    team_names: dict[str, str],
    *,
    dataset_kind: str = "aggregate",
    dataset_label: str = "Aggregate Match Tells (Derived from Local GRID Feeds)",
    cloud9_team_id: str | None = "79",
    cloud9_gc_team_id: str | None = "3429",
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Run deterministic chronological backtesting with permutation testing & BH-FDR."""
    all_rows: list[FeatureRow] = []
    map_bounds: dict[str, dict[str, float]] = {}
    team_series_ids: dict[str, set[str]] = defaultdict(set)
    team_maps: dict[str, set[str]] = defaultdict(set)

    for matrix in sorted(matrices, key=lambda m: (m.series_date, m.series_id)):
        for mid, bounds in matrix.map_bounds_by_map.items():
            if mid and mid not in map_bounds:
                map_bounds[mid] = bounds
        for row in matrix.rows:
            all_rows.append(row)
            team_series_ids[row.team_id].add(row.series_id)
            if row.map_id:
                team_maps[row.team_id].add(row.map_id)

    grouped: dict[tuple[str, str, str], list[FeatureRow]] = defaultdict(list)
    for row in all_rows:
        grouped[(row.team_id, row.map_id, row.side)].append(row)

    total_hypotheses_tested = 0
    hypotheses_by_team: dict[str, int] = defaultdict(int)
    candidates_by_view: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    screened_p_values: dict[str, float] = {}

    for (team_id, map_id, side), rows in sorted(grouped.items()):
        series_dates = [(r.series_date, r.series_id) for r in rows]
        disc_sids, held_sids, lock_sids = split_series_three_way(
            series_dates,
            thresholds.discovery_split_ratio,
            thresholds.heldout_split_ratio,
            thresholds.lockbox_split_ratio,
        )
        disc_rows = [r for r in rows if r.series_id in disc_sids]
        held_rows = [r for r in rows if r.series_id in held_sids]
        lock_rows = [r for r in rows if r.series_id in lock_sids]
        disc_series_sorted = sorted(disc_sids)
        held_series_sorted = sorted(held_sids)
        lock_series_sorted = sorted(lock_sids)

        candidates: list[dict[str, Any]] = []
        for cond in registry.conditions:
            if side not in cond.applicable_sides:
                continue
            for beh in registry.behaviors:
                if side not in beh.applicable_sides:
                    continue
                total_hypotheses_tested += 1
                hypotheses_by_team[team_id] += 1

                dbk, dbn, dck, dcn, disc_pts, _ = _accumulate_split(
                    disc_rows, cond.id, beh.id, "discovery", _MAX_EVIDENCE_POINTS // 2
                )
                hbk, hbn, hck, hcn, held_pts, held_series_obs = _accumulate_split(
                    held_rows, cond.id, beh.id, "heldout", _MAX_EVIDENCE_POINTS - len(disc_pts)
                )
                lbk, lbn, lck, lcn, _, _ = _accumulate_split(
                    lock_rows, cond.id, beh.id, "lockbox", 0
                )
                points = [*disc_pts, *held_pts]

                d_base = wilson_95_interval(dbk, dbn)
                d_cond = wilson_95_interval(dck, dcn)
                h_base = wilson_95_interval(hbk, hbn)
                h_cond = wilson_95_interval(hck, hcn)
                l_base = wilson_95_interval(lbk, lbn)
                l_cond = wilson_95_interval(lck, lcn)

                d_lift = compute_lift(d_base, d_cond)
                h_lift = compute_lift(h_base, h_cond)
                l_lift = compute_lift(l_base, l_cond)

                tell_id = f"{team_id}_{map_id}_{side}_{cond.id}__{beh.id}"

                # Two-stage selective inference: screen strictly on Discovery (no peeking at
                # Held-Out!), then run within-series permutation test on Held-Out for EVERY
                # Discovery-screened candidate with sufficient Held-Out sample.
                p_val: float | None = None
                if (
                    dcn >= thresholds.min_discovery_n
                    and d_lift is not None
                    and d_lift >= thresholds.min_discovery_lift
                    and hcn >= thresholds.min_heldout_n
                    and h_lift is not None
                ):
                    p_val = within_series_permutation_p_value(
                        held_series_obs,
                        observed_lift=h_lift,
                        num_permutations=thresholds.permutation_count,
                        seed_key=tell_id,
                    )
                    if p_val is not None:
                        screened_p_values[tell_id] = p_val

                candidates.append(
                    {
                        "tell_id": tell_id,
                        "condition_id": cond.id,
                        "condition_label": cond.label,
                        "behavior_id": beh.id,
                        "behavior_label": beh.label,
                        "position_semantics": beh.position_semantics,
                        "status": "insufficient_data",
                        "p_value": p_val,
                        "q_value": None,
                        "discovery": {
                            "baseline": asdict(d_base),
                            "conditional": asdict(d_cond),
                            "lift": d_lift,
                            "series_ids": disc_series_sorted,
                        },
                        "heldout": {
                            "baseline": asdict(h_base),
                            "conditional": asdict(h_cond),
                            "lift": h_lift,
                            "series_ids": held_series_sorted,
                        },
                        "lockbox": {
                            "baseline": asdict(l_base),
                            "conditional": asdict(l_cond),
                            "lift": l_lift,
                            "series_ids": lock_series_sorted,
                        },
                        "evidence_points": points,
                    }
                )
        candidates_by_view[(team_id, map_id, side)] = candidates

    # Apply Benjamini-Hochberg FDR across ALL Discovery-screened held-out hypotheses globally
    q_values = benjamini_hochberg(screened_p_values)

    views_by_team: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for (team_id, map_id, side), candidates in sorted(candidates_by_view.items()):
        for cand in candidates:
            q_val = q_values.get(cand["tell_id"])
            cand["q_value"] = q_val
            cand["status"] = classify_tell_status(
                discovery_cond_n=int(cand["discovery"]["conditional"]["n"]),
                discovery_lift=cand["discovery"]["lift"],
                heldout_cond_n=int(cand["heldout"]["conditional"]["n"]),
                heldout_lift=cand["heldout"]["lift"],
                thresholds=thresholds,
                q_value=q_val,
            )

        # Rank strictly by Discovery lift (never by held-out lift or held status!)
        candidates.sort(key=lambda item: _discovery_sort_key(item, thresholds.min_discovery_n))
        top_tells = candidates[: thresholds.max_tells_per_view]
        views_by_team[team_id].append(
            {
                "map_id": map_id,
                "side": side,
                "tells": top_tells,
            }
        )

    team_ids_sorted = sorted(views_by_team.keys())
    teams_meta: list[dict[str, Any]] = []
    team_payloads: dict[str, dict[str, Any]] = {}

    for tid in team_ids_sorted:
        display_name = team_names.get(tid, f"Team {tid}")
        teams_meta.append(
            {
                "team_id": tid,
                "display_name": display_name,
                "series_count": len(team_series_ids.get(tid, set())),
                "maps_played": sorted(team_maps.get(tid, set())),
                "data_file": f"teams/{tid}.json",
            }
        )
        team_payloads[tid] = {
            "schema_version": "1.0.0",
            "dataset_kind": dataset_kind,
            "team_id": tid,
            "display_name": display_name,
            "hypotheses_tested": hypotheses_by_team[tid],
            "views": views_by_team[tid],
        }

    maps_meta = [
        {
            "map_id": mid,
            "display_name": _display_map_name(mid),
            "coordinate_bounds": map_bounds[mid],
            "zones": zones_for_map_as_dicts(mid),
        }
        for mid in sorted(map_bounds.keys())
    ]

    mirror_c9 = cloud9_team_id if cloud9_team_id in team_payloads else None
    mirror_c9_gc = cloud9_gc_team_id if cloud9_gc_team_id in team_payloads else None

    manifest: dict[str, Any] = {
        "schema_version": "1.0.0",
        "pipeline_version": PIPELINE_VERSION,
        "dataset_kind": dataset_kind,
        "dataset_label": dataset_label,
        "hypotheses_tested": total_hypotheses_tested,
        "thresholds": asdict(thresholds),
        "mirror_team_ids": {
            "cloud9": mirror_c9,
            "cloud9_gc": mirror_c9_gc,
        },
        "maps": maps_meta,
        "teams": teams_meta,
    }
    return (manifest, team_payloads)

"""Phase 1 Feasibility Spike: parse 20 GRID series, reconcile meta/games.csv, backtest 5 habits."""

from __future__ import annotations

import os
import sys
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pipeline.detect.stats import (
    ThresholdConfig,
    classify_tell_status,
    compute_lift,
    load_thresholds,
    split_series_chronologically,
    wilson_95_interval,
)
from pipeline.ingest.games_meta import (
    GameMetaEntry,
    SeriesIndexEntry,
    load_val_games_meta,
    load_val_series_index,
)
from pipeline.ingest.stream_zst import stream_ability_supplement, stream_grid_envelopes
from pipeline.normalize.rounds import ParsedSeriesResult, RoundSnapshot, normalize_series_stream


@dataclass(frozen=True)
class HabitSpec:
    """One initial Phase-1 (condition, behavior) habit specification."""

    habit_id: str
    side: str
    condition_label: str
    behavior_label: str
    condition_fn: Callable[[RoundSnapshot], bool | None]
    behavior_fn: Callable[[RoundSnapshot], bool | None]


def _contact_or_plant_nx(snap: RoundSnapshot) -> float | None:
    pos = snap.plant_pos or snap.first_contact_pos
    if pos is None:
        return None
    nx, _ = snap.map_bounds.normalize(pos[0], pos[1])
    return nx


def _early_cast_west_majority(snap: RoundSnapshot) -> bool | None:
    if not snap.early_ability_casts:
        return None
    west = sum(1 for c in snap.early_ability_casts if snap.map_bounds.normalize(c.x, c.y)[0] < 0.5)
    return west >= (len(snap.early_ability_casts) / 2.0)


def _early_utility_burst(snap: RoundSnapshot) -> bool | None:
    if not snap.data_quality.has_freezetime_state:
        return None
    return len(snap.early_ability_casts) >= 3


def _operator_east_zone(snap: RoundSnapshot) -> bool | None:
    if not snap.has_operator or snap.operator_position is None:
        return None
    nx, _ = snap.map_bounds.normalize(snap.operator_position[0], snap.operator_position[1])
    return nx >= 0.5


def _defender_west_heavy(snap: RoundSnapshot) -> bool | None:
    if len(snap.defender_positions_at_t) < 3:
        return None
    west = sum(
        1 for x, y in snap.defender_positions_at_t if snap.map_bounds.normalize(x, y)[0] < 0.5
    )
    return west >= 3


def _contact_or_plant_west(snap: RoundSnapshot) -> bool | None:
    nx = _contact_or_plant_nx(snap)
    return (nx < 0.5) if nx is not None else None


def _contact_or_plant_east(snap: RoundSnapshot) -> bool | None:
    nx = _contact_or_plant_nx(snap)
    return (nx >= 0.5) if nx is not None else None


PHASE1_HABITS: tuple[HabitSpec, ...] = (
    HabitSpec(
        habit_id="H1_after_loss_west_hit",
        side="attack",
        condition_label="Previous round lost",
        behavior_label="First contact or plant in West zone (nx < 0.5)",
        condition_fn=lambda s: (not s.prev_round_won) if s.prev_round_won is not None else None,
        behavior_fn=_contact_or_plant_west,
    ),
    HabitSpec(
        habit_id="H2_low_buy_east_hit",
        side="attack",
        condition_label="Low economy buy (loadoutValue < 15,000)",
        behavior_label="First contact or plant in East zone (nx >= 0.5)",
        condition_fn=lambda s: (
            (s.team_loadout_value < 15000) if s.team_loadout_value is not None else None
        ),
        behavior_fn=_contact_or_plant_east,
    ),
    HabitSpec(
        habit_id="H3_trailing_early_util_burst",
        side="attack",
        condition_label="Trailing in round score",
        behavior_label="3+ early ability casts in first 15s (cast position)",
        condition_fn=lambda s: s.team_score_before < s.opponent_score_before,
        behavior_fn=_early_utility_burst,
    ),
    HabitSpec(
        habit_id="H4_after_win_def_west_heavy",
        side="defense",
        condition_label="Previous round won",
        behavior_label="3+ defenders positioned in West zone at t=15s",
        condition_fn=lambda s: s.prev_round_won,
        behavior_fn=_defender_west_heavy,
    ),
    HabitSpec(
        habit_id="H5_full_buy_def_early_util_west",
        side="defense",
        condition_label="Full buy (loadoutValue >= 18,000)",
        behavior_label="Majority of early utility cast from West zone (cast position)",
        condition_fn=lambda s: (
            (s.team_loadout_value >= 18000) if s.team_loadout_value is not None else None
        ),
        behavior_fn=_early_cast_west_majority,
    ),
)


def select_phase1_series(
    all_series: list[SeriesIndexEntry],
    games_meta: list[GameMetaEntry],
    limit: int = 20,
) -> list[SeriesIndexEntry]:
    """Pick 20 chronological series prioritizing Cloud9 (79) + Cloud9 GC (3429)."""
    c9_sids = {
        g.series_id
        for g in games_meta
        if g.team1_id in ("79", "3429") or g.team2_id in ("79", "3429")
    }
    selected = [s for s in all_series if s.series_id in c9_sids]
    selected.sort(key=lambda s: (s.scheduled_start, s.series_id))
    return selected[:limit]


def run_phase1_spike(data_root: Path, thresholds_path: Path) -> int:
    """Execute the 20-series Phase 1 feasibility spike and print a structured report."""
    thresholds: ThresholdConfig = load_thresholds(thresholds_path)
    all_series = load_val_series_index(data_root)
    games_meta = load_val_games_meta(data_root)
    meta_by_key: dict[tuple[str, int, str], GameMetaEntry] = {
        (g.series_id, g.session, g.game_id): g for g in games_meta
    }

    selected = select_phase1_series(all_series, games_meta, limit=20)
    print(f"=== TELL Phase 1 Feasibility Spike ({len(selected)} series) ===")
    print(f"Data root: {data_root.name}")
    print(f"Thresholds: {thresholds}\n")

    parsed_results: list[ParsedSeriesResult] = []
    exact_score_matches = 0
    exact_round_matches = 0
    total_games_checked = 0
    discrepancies: list[str] = []

    for entry in selected:
        supp_iter = (
            stream_ability_supplement(data_root, entry.ability_supplement)
            if entry.ability_supplement
            else None
        )
        res = normalize_series_stream(
            series_id=entry.series_id,
            series_date=entry.scheduled_start,
            envelopes=stream_grid_envelopes(data_root, entry.file),
            supplement_records=supp_iter,
            defender_snapshot_seconds=float(thresholds.defender_snapshot_seconds),
            early_utility_window_seconds=float(thresholds.early_utility_window_seconds),
        )
        parsed_results.append(res)

        for game in res.games:
            total_games_checked += 1
            meta = meta_by_key.get((game.series_id, game.session, game.game_id))
            if meta is None:
                discrepancies.append(
                    f"series={game.series_id} game={game.game_id}: missing in meta/games.csv"
                )
                continue
            expected_scores = {
                meta.team1_id: meta.team1_score,
                meta.team2_id: meta.team2_score,
            }
            if game.team_scores == expected_scores:
                exact_score_matches += 1
            else:
                discrepancies.append(
                    f"series={game.series_id} game={game.game_id} ({game.map_id}): "
                    f"score mismatch parsed={game.team_scores} meta={expected_scores}"
                )
            if game.rounds_parsed == meta.total_rounds:
                exact_round_matches += 1
            else:
                discrepancies.append(
                    f"series={game.series_id} game={game.game_id} ({game.map_id}): "
                    f"round count parsed={game.rounds_parsed} meta={meta.total_rounds}"
                )

    all_rounds = [r for res in parsed_results for r in res.rounds]
    low_rate_count = sum(1 for res in parsed_results if res.low_rate_movement)
    rolled_back_total = sum(len(res.rolled_back_game_ids) for res in parsed_results)
    supp_joined = sum(res.supplement_joined_casts for res in parsed_results)
    rounds_with_contact_or_plant = sum(
        1 for r in all_rounds if r.plant_pos is not None or r.first_contact_pos is not None
    )
    rounds_with_def_snap = sum(
        1 for r in all_rounds if r.side == "defense" and len(r.defender_positions_at_t) >= 3
    )
    def_rounds_total = sum(1 for r in all_rounds if r.side == "defense")

    print("--- Reconciliation vs meta/games.csv ---")
    print(f"Games checked:        {total_games_checked}")
    print(f"Exact score matches:  {exact_score_matches}/{total_games_checked}")
    print(f"Exact round matches:  {exact_round_matches}/{total_games_checked}")
    print(f"Rolled-back games:    {rolled_back_total}")
    print(f"Low-rate (1Hz) feeds: {low_rate_count}/{len(selected)}")
    print(f"Team-round snapshots: {len(all_rounds)}")
    print(f"Contact/plant cov:    {rounds_with_contact_or_plant}/{len(all_rounds)}")
    print(f"Def snapshot cov:     {rounds_with_def_snap}/{def_rounds_total}")
    print(f"Joined early casts:   {supp_joined}")
    if discrepancies:
        print("Discrepancies:")
        for d in discrepancies[:20]:
            print(f"  - {d}")
    print()

    # Group rounds by (team_id, map_id, side) and backtest all 5 habits chronologically
    grouped: dict[tuple[str, str, str], list[RoundSnapshot]] = defaultdict(list)
    for snap in all_rounds:
        grouped[(snap.team_id, snap.map_id, snap.side)].append(snap)

    hypotheses_tested = 0
    held_rows: list[str] = []
    broke_rows: list[str] = []
    insuff_count = 0

    for (team_id, map_id, side), snaps in sorted(grouped.items()):
        series_dates = [(s.series_date, s.series_id) for s in snaps]
        disc_sids, held_sids = split_series_chronologically(
            series_dates, thresholds.discovery_split_ratio
        )
        if not held_sids:
            continue

        disc_snaps = [s for s in snaps if s.series_id in disc_sids]
        held_snaps = [s for s in snaps if s.series_id in held_sids]

        for habit in PHASE1_HABITS:
            if habit.side != side:
                continue
            hypotheses_tested += 1

            def eval_split(
                split_snaps: list[RoundSnapshot],
                h: HabitSpec = habit,
            ) -> tuple[int, int, int, int]:
                base_k = base_n = cond_k = cond_n = 0
                for s in split_snaps:
                    beh = h.behavior_fn(s)
                    if beh is None:
                        continue
                    base_n += 1
                    if beh:
                        base_k += 1
                    cond = h.condition_fn(s)
                    if cond is True:
                        cond_n += 1
                        if beh:
                            cond_k += 1
                return (base_k, base_n, cond_k, cond_n)

            dbk, dbn, dck, dcn = eval_split(disc_snaps)
            hbk, hbn, hck, hcn = eval_split(held_snaps)

            d_base = wilson_95_interval(dbk, dbn)
            d_cond = wilson_95_interval(dck, dcn)
            h_base = wilson_95_interval(hbk, hbn)
            h_cond = wilson_95_interval(hck, hcn)
            d_lift = compute_lift(d_base, d_cond)
            h_lift = compute_lift(h_base, h_cond)

            status = classify_tell_status(dcn, d_lift, hcn, h_lift, thresholds)
            summary = (
                f"[{status.upper()}] team={team_id} map={map_id} side={side} "
                f"habit={habit.habit_id} | "
                f"disc={dck}/{dcn} ({d_cond.rate}, CI=[{d_cond.ci_low},{d_cond.ci_high}]) "
                f"base={dbk}/{dbn} ({d_base.rate}) lift={d_lift} | "
                f"held={hck}/{hcn} ({h_cond.rate}, CI=[{h_cond.ci_low},{h_cond.ci_high}]) "
                f"base={hbk}/{hbn} ({h_base.rate}) lift={h_lift}"
            )
            if status == "held":
                held_rows.append(summary)
            elif status == "broke":
                broke_rows.append(summary)
            else:
                insuff_count += 1

    print(f"--- Backtest Results (hypotheses_tested={hypotheses_tested}) ---")
    print(f"HELD:              {len(held_rows)}")
    print(f"BROKE:             {len(broke_rows)}")
    print(f"INSUFFICIENT_DATA: {insuff_count}\n")
    if held_rows:
        print("Held Tells:")
        for row in held_rows:
            print(f"  {row}")
    if broke_rows:
        print("\nSample Broke Candidates (up to 10):")
        for row in broke_rows[:10]:
            print(f"  {row}")
    return 0


def main() -> int:
    default_root = Path(os.environ.get("STL_DATA_DIR", "stl-hackathon-2026-grid-starter"))
    thresholds_path = Path("pipeline/config/thresholds.json")
    return run_phase1_spike(default_root, thresholds_path)


if __name__ == "__main__":
    sys.exit(main())

"""Pure normalization of streamed GRID VALORANT envelopes into RoundSnapshots."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pipeline.normalize.rollback import extract_rolled_back_game_id

Side = Literal["attack", "defense"]


@dataclass(frozen=True)
class MapBounds:
    """Playable 2D coordinate bounds for a VALORANT map in game units (cm)."""

    min_x: float
    max_x: float
    min_y: float
    max_y: float

    def normalize(self, x: float, y: float) -> tuple[float, float]:
        """Normalize raw `(x, y)` into `[0.0, 1.0] x [0.0, 1.0]` clamped to bounds."""
        span_x = self.max_x - self.min_x
        span_y = self.max_y - self.min_y
        nx = (x - self.min_x) / span_x if span_x > 0 else 0.5
        ny = (y - self.min_y) / span_y if span_y > 0 else 0.5
        return (min(max(nx, 0.0), 1.0), min(max(ny, 0.0), 1.0))


@dataclass(frozen=True)
class AbilityCastPoint:
    """One ability cast recorded strictly at the caster's position (never landing spot)."""

    event_id: str
    player_id: str
    ability_id: str
    seconds_since_live: float
    x: float
    y: float
    source: Literal["supplement", "grid_fallback"]
    quality: str


@dataclass(frozen=True)
class DataQualityFlags:
    """Explicit observability flags for a normalized round."""

    has_freezetime_state: bool
    has_ability_supplement: bool
    low_rate_movement: bool
    position_samples_count: int


@dataclass(frozen=True)
class RoundSnapshot:
    """Normalized, team-perspective snapshot of one VALORANT round."""

    series_id: str
    series_date: str
    session: int
    game_id: str
    map_id: str
    map_bounds: MapBounds
    round_number: int
    team_id: str
    opponent_team_id: str
    side: Side
    team_score_before: int
    opponent_score_before: int
    won_round: bool | None
    prev_round_won: bool | None
    team_loadout_value: int | None
    opponent_loadout_value: int | None
    team_money_start: int | None
    has_operator: bool
    prev_round_lost_operator: bool
    first_contact_pos: tuple[float, float] | None
    plant_pos: tuple[float, float] | None
    defender_positions_at_t: tuple[tuple[float, float], ...]
    operator_position: tuple[float, float] | None
    early_ability_casts: tuple[AbilityCastPoint, ...]
    data_quality: DataQualityFlags


@dataclass(frozen=True)
class ParsedGameSummary:
    """Reconciliation summary for one parsed VALORANT game."""

    series_id: str
    session: int
    session_valid: bool
    game_id: str
    map_id: str
    finished: bool
    rounds_parsed: int
    team_scores: dict[str, int]
    rolled_back: bool = False


@dataclass(frozen=True)
class ParsedSeriesResult:
    """Complete normalized output of streaming one GRID VALORANT series."""

    series_id: str
    series_date: str
    games: tuple[ParsedGameSummary, ...]
    rounds: tuple[RoundSnapshot, ...]
    rolled_back_game_ids: tuple[str, ...]
    sessions_seen: int
    supplement_joined_casts: int
    supplement_total_casts: int
    low_rate_movement: bool


@dataclass
class _MutableRound:
    game_id: str
    map_id: str
    map_bounds: MapBounds
    round_number: int
    live_started_at: datetime | None = None
    team_sides: dict[str, Side] = field(default_factory=dict)
    team_scores_before: dict[str, int] = field(default_factory=dict)
    team_loadout_values: dict[str, int] = field(default_factory=dict)
    team_money_start: dict[str, int] = field(default_factory=dict)
    player_to_team: dict[str, str] = field(default_factory=dict)
    operator_players: dict[str, set[str]] = field(default_factory=dict)
    operator_died_teams: set[str] = field(default_factory=set)
    winner_team_id: str | None = None
    has_freezetime_state: bool = False
    first_contact_by_team: dict[str, tuple[float, float]] = field(default_factory=dict)
    plant_pos: tuple[float, float] | None = None
    plant_team_id: str | None = None
    defender_snapshot_best_delta: float = 1e9
    defender_snapshot_positions: dict[str, tuple[tuple[float, float], ...]] = field(
        default_factory=dict
    )
    defender_latest_pos: dict[str, dict[str, tuple[float, float]]] = field(default_factory=dict)
    operator_pos_by_team: dict[str, tuple[float, float]] = field(default_factory=dict)
    early_casts_by_team: dict[str, list[AbilityCastPoint]] = field(default_factory=dict)
    position_samples_count: int = 0


def _parse_iso_utc(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _normalize_side(raw: str) -> Side | None:
    low = raw.strip().lower()
    if low in ("attacker", "attack"):
        return "attack"
    if low in ("defender", "defense"):
        return "defense"
    return None


def _extract_xy(obj: object) -> tuple[float, float] | None:
    if not isinstance(obj, dict):
        return None
    x = obj.get("x")
    y = obj.get("y")
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return (float(x), float(y))
    return None


def _extract_bounds(game_obj: dict[str, Any]) -> MapBounds:
    map_obj = game_obj.get("map")
    if isinstance(map_obj, dict):
        bounds = map_obj.get("bounds")
        if isinstance(bounds, dict):
            mn = _extract_xy(bounds.get("min"))
            mx = _extract_xy(bounds.get("max"))
            if mn is not None and mx is not None:
                return MapBounds(min_x=mn[0], max_x=mx[0], min_y=mn[1], max_y=mx[1])
    return MapBounds(min_x=-10000.0, max_x=10000.0, min_y=-10000.0, max_y=10000.0)


def _extract_round_number(game_obj: dict[str, Any], fallback: int) -> int:
    segments = game_obj.get("segments")
    if isinstance(segments, list) and segments:
        last_seg = segments[-1]
        if isinstance(last_seg, dict) and isinstance(last_seg.get("sequenceNumber"), int):
            return int(last_seg["sequenceNumber"])
    return fallback


def _select_active_game(series_state: dict[str, Any]) -> dict[str, Any] | None:
    games = series_state.get("games")
    if not isinstance(games, list) or not games:
        return None
    # Prefer the latest started & not-yet-finished game, otherwise the last game in the list.
    for game in reversed(games):
        if isinstance(game, dict) and game.get("started") and not game.get("finished"):
            return game
    last = games[-1]
    return last if isinstance(last, dict) else None


def _supplement_cast_xy(record: dict[str, Any]) -> tuple[float, float] | None:
    quality = record.get("quality", "")
    if quality == "missing_both":
        return None
    if quality == "gap_exceeded":
        fb = record.get("frame_before")
        fa = record.get("frame_after")
        candidates: list[tuple[float, tuple[float, float]]] = []
        for frame in (fb, fa):
            if isinstance(frame, dict) and isinstance(frame.get("offset_ms"), (int, float)):
                pos = _extract_xy(frame.get("position"))
                if pos is not None:
                    candidates.append((abs(float(frame["offset_ms"])), pos))
        if candidates:
            candidates.sort(key=lambda item: item[0])
            return candidates[0][1]
        return None
    interp = record.get("interpolated")
    if isinstance(interp, dict):
        return _extract_xy(interp.get("position"))
    return None


def _detect_low_rate_supplement(supplement_by_event: dict[str, dict[str, Any]]) -> bool:
    intervals: list[float] = []
    for rec in supplement_by_event.values():
        fb = rec.get("frame_before")
        fa = rec.get("frame_after")
        if (
            isinstance(fb, dict)
            and isinstance(fa, dict)
            and isinstance(fb.get("offset_ms"), (int, float))
            and isinstance(fa.get("offset_ms"), (int, float))
        ):
            span = float(fa["offset_ms"]) - float(fb["offset_ms"])
            if 50.0 <= span <= 2500.0:
                intervals.append(span)
            if len(intervals) >= 50:
                break
    if not intervals:
        return False
    intervals.sort()
    median = intervals[len(intervals) // 2]
    return median >= 700.0


def normalize_series_stream(
    series_id: str,
    series_date: str,
    envelopes: Iterable[dict[str, Any]],
    supplement_records: Iterable[dict[str, Any]] | None = None,
    defender_snapshot_seconds: float = 15.0,
    early_utility_window_seconds: float = 15.0,
) -> ParsedSeriesResult:
    """Normalize a streamed GRID VALORANT series into deterministic RoundSnapshots."""
    supplement_by_event: dict[str, dict[str, Any]] = {}
    supplement_total = 0
    if supplement_records is not None:
        for rec in supplement_records:
            supplement_total += 1
            if rec.get("in_grid") is True and isinstance(rec.get("grid_event_id"), str):
                supplement_by_event[rec["grid_event_id"]] = rec
    low_rate = _detect_low_rate_supplement(supplement_by_event)
    has_supplement = supplement_total > 0

    session_index = 0
    last_seq = 0
    rolled_back_ids: set[str] = set()
    # Keyed by (session_index, game_id) -> list of _MutableRound
    rounds_by_game: dict[tuple[int, str], dict[int, _MutableRound]] = {}
    # Keyed by (session_index, game_id) -> latest full-state summary info
    final_full_state_by_session: dict[int, dict[str, Any]] = {}
    current_game_id: str | None = None
    current_round_num: int = 0
    supplement_joined = 0

    for env in envelopes:
        seq = env.get("sequenceNumber", 0)
        occurred_at = _parse_iso_utc(env.get("occurredAt", ""))
        events = env.get("events", [])
        for ev in events:
            et = ev.get("type", "")
            if et == "grid-started-feed" or session_index == 0 or (seq == 1 and seq < last_seq):
                session_index += 1
                current_game_id = None
                current_round_num = 0
            last_seq = seq

            if ev.get("includesFullState") is True and isinstance(ev.get("seriesState"), dict):
                final_full_state_by_session[session_index] = ev["seriesState"]

            if et == "series-!started-game":
                rb_gid = extract_rolled_back_game_id(ev)
                if rb_gid is not None:
                    rolled_back_ids.add(rb_gid)
                    rounds_by_game.pop((session_index, rb_gid), None)
                    if current_game_id == rb_gid:
                        current_game_id = None
                        current_round_num = 0
                continue

            if et == "game-started-round":
                ss = ev.get("seriesState")
                if not isinstance(ss, dict):
                    continue
                game = _select_active_game(ss)
                if game is None or not isinstance(game.get("id"), str):
                    continue
                gid = game["id"]
                if gid in rolled_back_ids:
                    continue
                map_name = ""
                if isinstance(game.get("map"), dict) and isinstance(game["map"].get("name"), str):
                    map_name = game["map"]["name"].strip().lower()
                bounds = _extract_bounds(game)
                game_rounds = rounds_by_game.setdefault((session_index, gid), {})
                rnum = _extract_round_number(game, fallback=len(game_rounds) + 1)
                current_game_id = gid
                current_round_num = rnum

                mround = _MutableRound(
                    game_id=gid,
                    map_id=map_name,
                    map_bounds=bounds,
                    round_number=rnum,
                )
                for team in game.get("teams", []):
                    if not isinstance(team, dict) or not isinstance(team.get("id"), str):
                        continue
                    tid = team["id"]
                    side = _normalize_side(str(team.get("side", "")))
                    if side is not None:
                        mround.team_sides[tid] = side
                    if isinstance(team.get("score"), int):
                        mround.team_scores_before[tid] = int(team["score"])
                    if isinstance(team.get("money"), int):
                        mround.team_money_start[tid] = int(team["money"])
                    for player in team.get("players", []):
                        if isinstance(player, dict) and isinstance(player.get("id"), str):
                            mround.player_to_team[player["id"]] = tid
                game_rounds[rnum] = mround
                continue

            if et == "game-!started-round":
                if current_game_id is not None:
                    gmap = rounds_by_game.get((session_index, current_game_id))
                    if gmap is not None:
                        gmap.pop(current_round_num, None)
                continue

            if current_game_id is None or current_game_id in rolled_back_ids:
                continue
            active_game_rounds = rounds_by_game.get((session_index, current_game_id))
            if not active_game_rounds or current_round_num not in active_game_rounds:
                continue
            mround = active_game_rounds[current_round_num]

            if et == "round-ended-freezetime":
                mround.live_started_at = occurred_at
                mround.has_freezetime_state = True
                ss = ev.get("seriesState")
                if isinstance(ss, dict):
                    game = _select_active_game(ss)
                    if game is not None:
                        for team in game.get("teams", []):
                            if not isinstance(team, dict) or not isinstance(team.get("id"), str):
                                continue
                            tid = team["id"]
                            if isinstance(team.get("loadoutValue"), int):
                                mround.team_loadout_values[tid] = int(team["loadoutValue"])
                            if isinstance(team.get("money"), int):
                                mround.team_money_start[tid] = int(team["money"])
                            side = _normalize_side(str(team.get("side", "")))
                            if side is not None:
                                mround.team_sides[tid] = side
                            op_set = mround.operator_players.setdefault(tid, set())
                            for player in team.get("players", []):
                                if not isinstance(player, dict) or not isinstance(
                                    player.get("id"), str
                                ):
                                    continue
                                pid = player["id"]
                                mround.player_to_team[pid] = tid
                                if mround.team_sides.get(tid) == "defense":
                                    pos = _extract_xy(player.get("position"))
                                    if pos is not None:
                                        mround.defender_latest_pos.setdefault(tid, {})[pid] = pos
                                inv = player.get("inventory")
                                items = inv.get("items", []) if isinstance(inv, dict) else []
                                for item in items:
                                    if (
                                        isinstance(item, dict)
                                        and str(item.get("id", "")).lower() == "operator"
                                    ):
                                        op_set.add(pid)
                continue

            if et == "team-won-round":
                actor = ev.get("actor")
                if isinstance(actor, dict) and isinstance(actor.get("id"), str):
                    mround.winner_team_id = actor["id"]
                continue

            if et == "team-!won-round":
                mround.winner_team_id = None
                continue

            if et == "player-completed-plantBomb":
                actor = ev.get("actor")
                if isinstance(actor, dict) and isinstance(actor.get("id"), str):
                    pid = actor["id"]
                    pos = _extract_xy(actor.get("state", {}).get("game", {}).get("position"))
                    if pos is not None:
                        mround.plant_pos = pos
                        mround.plant_team_id = mround.player_to_team.get(pid)
                        mround.position_samples_count += 1
                continue

            if et == "player-!completed-plantBomb":
                mround.plant_pos = None
                mround.plant_team_id = None
                continue

            if et in ("player-killed-player", "player-damaged-player"):
                actor = ev.get("actor")
                target = ev.get("target")
                actor_id = actor.get("id") if isinstance(actor, dict) else None
                target_id = target.get("id") if isinstance(target, dict) else None
                actor_pos = (
                    _extract_xy(actor.get("state", {}).get("game", {}).get("position"))
                    if isinstance(actor, dict)
                    else None
                )
                target_pos = (
                    _extract_xy(target.get("state", {}).get("game", {}).get("position"))
                    if isinstance(target, dict)
                    else None
                )
                if actor_pos is not None:
                    mround.position_samples_count += 1
                if target_pos is not None:
                    mround.position_samples_count += 1
                dt_live = (
                    (occurred_at - mround.live_started_at).total_seconds()
                    if (mround.live_started_at is not None and occurred_at is not None)
                    else None
                )
                if isinstance(actor_id, str):
                    atid = mround.player_to_team.get(actor_id)
                    if atid is not None:
                        if actor_pos is not None and atid not in mround.first_contact_by_team:
                            mround.first_contact_by_team[atid] = actor_pos
                        if (
                            actor_pos is not None
                            and mround.team_sides.get(atid) == "defense"
                            and dt_live is not None
                            and 0.0 <= dt_live <= defender_snapshot_seconds
                        ):
                            mround.defender_latest_pos.setdefault(atid, {})[actor_id] = actor_pos
                        if (
                            actor_pos is not None
                            and actor_id in mround.operator_players.get(atid, set())
                            and atid not in mround.operator_pos_by_team
                        ):
                            mround.operator_pos_by_team[atid] = actor_pos
                if isinstance(target_id, str):
                    ttid = mround.player_to_team.get(target_id)
                    if ttid is not None:
                        if target_pos is not None and ttid not in mround.first_contact_by_team:
                            mround.first_contact_by_team[ttid] = target_pos
                        if (
                            target_pos is not None
                            and mround.team_sides.get(ttid) == "defense"
                            and dt_live is not None
                            and 0.0 <= dt_live <= defender_snapshot_seconds
                        ):
                            mround.defender_latest_pos.setdefault(ttid, {})[target_id] = target_pos
                        op_players_target = mround.operator_players.get(ttid, set())
                        if et == "player-killed-player" and target_id in op_players_target:
                            mround.operator_died_teams.add(ttid)
                        if (
                            target_pos is not None
                            and target_id in mround.operator_players.get(ttid, set())
                            and ttid not in mround.operator_pos_by_team
                        ):
                            mround.operator_pos_by_team[ttid] = target_pos

            if et == "player-used-ability" and mround.live_started_at is not None and occurred_at:
                dt = (occurred_at - mround.live_started_at).total_seconds()
                if 0.0 <= dt <= early_utility_window_seconds:
                    actor = ev.get("actor")
                    ev_id = ev.get("id")
                    if isinstance(actor, dict) and isinstance(actor.get("id"), str):
                        pid = actor["id"]
                        tid = mround.player_to_team.get(pid)
                        if tid is not None and isinstance(ev_id, str):
                            supp = supplement_by_event.get(ev_id)
                            cast_xy: tuple[float, float] | None = None
                            source: Literal["supplement", "grid_fallback"] = "grid_fallback"
                            quality = "grid_only"
                            ability_id = ""
                            if supp is not None:
                                cast_xy = _supplement_cast_xy(supp)
                                source = "supplement"
                                quality = str(supp.get("quality", "unknown"))
                                ability_id = str(supp.get("ability") or "")
                                if cast_xy is not None:
                                    supplement_joined += 1
                            if cast_xy is None:
                                cast_xy = _extract_xy(
                                    actor.get("state", {}).get("game", {}).get("position")
                                )
                                target_obj = ev.get("target")
                                if isinstance(target_obj, dict) and isinstance(
                                    target_obj.get("id"), str
                                ):
                                    ability_id = ability_id or target_obj["id"]
                            if cast_xy is not None:
                                mround.position_samples_count += 1
                                if (
                                    mround.team_sides.get(tid) == "defense"
                                    and 0.0 <= dt <= defender_snapshot_seconds
                                ):
                                    mround.defender_latest_pos.setdefault(tid, {})[pid] = cast_xy
                                mround.early_casts_by_team.setdefault(tid, []).append(
                                    AbilityCastPoint(
                                        event_id=ev_id,
                                        player_id=pid,
                                        ability_id=ability_id,
                                        seconds_since_live=round(dt, 3),
                                        x=cast_xy[0],
                                        y=cast_xy[1],
                                        source=source,
                                        quality=quality,
                                    )
                                )

            # Capture defender positions closest to `defender_snapshot_seconds` on full state
            if (
                ev.get("includesFullState") is True
                and mround.live_started_at is not None
                and occurred_at is not None
                and isinstance(ev.get("seriesState"), dict)
            ):
                dt = (occurred_at - mround.live_started_at).total_seconds()
                delta = abs(dt - defender_snapshot_seconds)
                in_window = 0.0 <= dt <= defender_snapshot_seconds + 15.0
                if in_window and delta < mround.defender_snapshot_best_delta:
                    game = _select_active_game(ev["seriesState"])
                    if game is not None:
                        mround.defender_snapshot_best_delta = delta
                        for team in game.get("teams", []):
                            if not isinstance(team, dict) or not isinstance(team.get("id"), str):
                                continue
                            tid = team["id"]
                            if mround.team_sides.get(tid) != "defense":
                                continue
                            positions: list[tuple[float, float]] = []
                            for player in team.get("players", []):
                                if isinstance(player, dict) and player.get("alive") is True:
                                    pos = _extract_xy(player.get("position"))
                                    if pos is not None:
                                        positions.append(pos)
                            if positions:
                                mround.defender_snapshot_positions[tid] = tuple(positions)

    # Build ParsedGameSummary from each session's final full state
    game_summaries: list[ParsedGameSummary] = []
    valid_game_keys: set[tuple[int, str]] = set()
    for sess_idx in sorted(final_full_state_by_session.keys()):
        final_ss = final_full_state_by_session[sess_idx]
        sess_valid = bool(final_ss.get("valid", True))
        for game in final_ss.get("games", []):
            if not isinstance(game, dict) or not isinstance(game.get("id"), str):
                continue
            gid = game["id"]
            if gid in rolled_back_ids:
                continue
            map_name = ""
            if isinstance(game.get("map"), dict) and isinstance(game["map"].get("name"), str):
                map_name = game["map"]["name"].strip().lower()
            team_scores: dict[str, int] = {}
            for team in game.get("teams", []):
                if (
                    isinstance(team, dict)
                    and isinstance(team.get("id"), str)
                    and isinstance(team.get("score"), int)
                ):
                    team_scores[team["id"]] = int(team["score"])
            g_rounds = rounds_by_game.get((sess_idx, gid), {})
            completed_rounds = sum(1 for mr in g_rounds.values() if mr.winner_team_id is not None)
            game_summaries.append(
                ParsedGameSummary(
                    series_id=series_id,
                    session=sess_idx,
                    session_valid=sess_valid,
                    game_id=gid,
                    map_id=map_name,
                    finished=bool(game.get("finished", False)),
                    rounds_parsed=completed_rounds,
                    team_scores=team_scores,
                    rolled_back=False,
                )
            )
            if sess_valid:
                valid_game_keys.add((sess_idx, gid))

    # Emit immutable RoundSnapshots per valid (session, game_id), ordered by round_number
    snapshots: list[RoundSnapshot] = []
    for sess_idx, gid in sorted(valid_game_keys):
        g_rounds = rounds_by_game.get((sess_idx, gid), {})
        prev_won_by_team: dict[str, bool | None] = {}
        prev_lost_op_by_team: dict[str, bool] = {}
        for rnum in sorted(g_rounds.keys()):
            mr = g_rounds[rnum]
            if mr.winner_team_id is None:
                continue
            team_ids = sorted(mr.team_sides.keys())
            if len(team_ids) != 2:
                continue
            for tid in team_ids:
                opp_id = team_ids[1] if tid == team_ids[0] else team_ids[0]
                won_round: bool | None = mr.winner_team_id == tid
                has_op = bool(mr.operator_players.get(tid))
                lost_op_now = has_op and (tid in mr.operator_died_teams)
                plant_for_team = (
                    mr.plant_pos
                    if (mr.plant_pos is not None and (mr.plant_team_id in (None, tid)))
                    else None
                )
                def_positions = mr.defender_snapshot_positions.get(tid)
                if not def_positions:
                    latest_map = mr.defender_latest_pos.get(tid, {})
                    def_positions = tuple(latest_map[pid] for pid in sorted(latest_map.keys()))
                snapshots.append(
                    RoundSnapshot(
                        series_id=series_id,
                        series_date=series_date,
                        session=sess_idx,
                        game_id=gid,
                        map_id=mr.map_id,
                        map_bounds=mr.map_bounds,
                        round_number=rnum,
                        team_id=tid,
                        opponent_team_id=opp_id,
                        side=mr.team_sides[tid],
                        team_score_before=mr.team_scores_before.get(tid, 0),
                        opponent_score_before=mr.team_scores_before.get(opp_id, 0),
                        won_round=won_round,
                        prev_round_won=prev_won_by_team.get(tid),
                        team_loadout_value=mr.team_loadout_values.get(tid),
                        opponent_loadout_value=mr.team_loadout_values.get(opp_id),
                        team_money_start=mr.team_money_start.get(tid),
                        has_operator=has_op,
                        prev_round_lost_operator=prev_lost_op_by_team.get(tid, False),
                        first_contact_pos=mr.first_contact_by_team.get(tid),
                        plant_pos=plant_for_team,
                        defender_positions_at_t=def_positions,
                        operator_position=mr.operator_pos_by_team.get(tid),
                        early_ability_casts=tuple(mr.early_casts_by_team.get(tid, [])),
                        data_quality=DataQualityFlags(
                            has_freezetime_state=mr.has_freezetime_state,
                            has_ability_supplement=has_supplement,
                            low_rate_movement=low_rate,
                            position_samples_count=mr.position_samples_count,
                        ),
                    )
                )
                prev_won_by_team[tid] = won_round
                prev_lost_op_by_team[tid] = lost_op_now

    return ParsedSeriesResult(
        series_id=series_id,
        series_date=series_date,
        games=tuple(game_summaries),
        rounds=tuple(snapshots),
        rolled_back_game_ids=tuple(sorted(rolled_back_ids)),
        sessions_seen=session_index,
        supplement_joined_casts=supplement_joined,
        supplement_total_casts=supplement_total,
        low_rate_movement=low_rate,
    )

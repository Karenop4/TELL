"""Readers for GRID starter CSV indexes (val/series.csv, meta/games.csv, meta/teams.csv)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from pipeline.validate.event_guard import resolve_within_root


@dataclass(frozen=True)
class SeriesIndexEntry:
    """One VALORANT series row from `val/series.csv`."""

    series_id: str
    event: str
    stage: str
    scheduled_start: str
    teams: str
    file: str
    ability_supplement: str


@dataclass(frozen=True)
class GameMetaEntry:
    """One VALORANT game row from `meta/games.csv`."""

    series_id: str
    game_id: str
    game_number: int
    map_name: str
    patch: str
    started_at: str
    finished: bool
    winner_team_id: str
    team1_id: str
    team1_name: str
    team1_side: str
    team1_score: int
    team2_id: str
    team2_name: str
    team2_side: str
    team2_score: int
    session: int
    session_valid: bool

    @property
    def total_rounds(self) -> int:
        return self.team1_score + self.team2_score


@dataclass(frozen=True)
class TeamMetaEntry:
    """One VALORANT team row from `meta/teams.csv`."""

    team_id: str
    name: str
    other_names: tuple[str, ...]
    series_count: int
    first_seen: str
    last_seen: str


def _parse_bool(raw: str) -> bool:
    return raw.strip().lower() == "true"


def _parse_int(raw: str, default: int = 0) -> int:
    text = raw.strip()
    return int(text) if text else default


def load_val_series_index(data_root: Path) -> list[SeriesIndexEntry]:
    """Load `val/series.csv` sorted chronologically by `(scheduled_start, series_id)`."""
    csv_path = resolve_within_root(data_root, "val/series.csv")
    entries: list[SeriesIndexEntry] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            entries.append(
                SeriesIndexEntry(
                    series_id=row["series_id"].strip(),
                    event=row["event"].strip(),
                    stage=row["stage"].strip(),
                    scheduled_start=row["scheduled_start"].strip(),
                    teams=row["teams"].strip(),
                    file=row["file"].strip(),
                    ability_supplement=row.get("ability_supplement", "").strip(),
                )
            )
    entries.sort(key=lambda e: (e.scheduled_start, e.series_id))
    return entries


def load_val_games_meta(data_root: Path) -> list[GameMetaEntry]:
    """Load all VALORANT rows from `meta/games.csv`."""
    csv_path = resolve_within_root(data_root, "meta/games.csv")
    entries: list[GameMetaEntry] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("title", "").strip() != "val":
                continue
            entries.append(
                GameMetaEntry(
                    series_id=row["series_id"].strip(),
                    game_id=row["game_id"].strip(),
                    game_number=_parse_int(row["game_number"]),
                    map_name=row["map"].strip(),
                    patch=row["patch"].strip(),
                    started_at=row["started_at"].strip(),
                    finished=_parse_bool(row["finished"]),
                    winner_team_id=row["winner_team_id"].strip(),
                    team1_id=row["team1_id"].strip(),
                    team1_name=row["team1_name"].strip(),
                    team1_side=row["team1_side"].strip(),
                    team1_score=_parse_int(row["team1_score"]),
                    team2_id=row["team2_id"].strip(),
                    team2_name=row["team2_name"].strip(),
                    team2_side=row["team2_side"].strip(),
                    team2_score=_parse_int(row["team2_score"]),
                    session=_parse_int(row.get("session", "1"), default=1),
                    session_valid=_parse_bool(row.get("session_valid", "True")),
                )
            )
    return entries


def load_val_teams_meta(data_root: Path) -> dict[str, TeamMetaEntry]:
    """Load all VALORANT teams from `meta/teams.csv`, keyed by `team_id`."""
    csv_path = resolve_within_root(data_root, "meta/teams.csv")
    teams: dict[str, TeamMetaEntry] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("title", "").strip() != "val":
                continue
            raw_other = row.get("other_names", "").strip()
            other_names = tuple(part.strip() for part in raw_other.split(";") if part.strip())
            tid = row["team_id"].strip()
            teams[tid] = TeamMetaEntry(
                team_id=tid,
                name=row["name"].strip(),
                other_names=other_names,
                series_count=_parse_int(row["series_count"]),
                first_seen=row["first_seen"].strip(),
                last_seen=row["last_seen"].strip(),
            )
    return teams

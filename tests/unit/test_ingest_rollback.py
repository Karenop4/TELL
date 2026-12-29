"""Unit tests for .jsonl.zst streaming, rollbacks, `!` reversals, and defender tracking."""

from __future__ import annotations

import json
from compression import zstd
from pathlib import Path
from typing import Any

from pipeline.ingest.stream_zst import stream_grid_envelopes
from pipeline.normalize.rounds import normalize_series_stream


def _make_full_state(
    game_id: str,
    round_num: int,
    t1_score: int,
    t2_score: int,
    *,
    finished: bool = False,
    valid: bool = True,
) -> dict[str, Any]:
    return {
        "id": "S1",
        "valid": valid,
        "games": [
            {
                "id": game_id,
                "started": True,
                "finished": finished,
                "map": {
                    "name": "lotus",
                    "bounds": {
                        "min": {"x": 0.0, "y": 0.0},
                        "max": {"x": 1000.0, "y": 1000.0},
                    },
                },
                "segments": [{"id": f"round-{round_num}", "sequenceNumber": round_num}],
                "teams": [
                    {
                        "id": "T1",
                        "name": "Team One",
                        "side": "attacker",
                        "score": t1_score,
                        "money": 4000,
                        "loadoutValue": 20000,
                        "players": [
                            {
                                "id": "P1",
                                "alive": True,
                                "position": {"x": 100.0, "y": 100.0},
                                "inventory": {"items": [{"id": "vandal"}]},
                            }
                        ],
                    },
                    {
                        "id": "T2",
                        "name": "Team Two",
                        "side": "defender",
                        "score": t2_score,
                        "money": 4000,
                        "loadoutValue": 22000,
                        "players": [
                            {
                                "id": "P2",
                                "alive": True,
                                "position": {"x": 200.0, "y": 800.0},
                                "inventory": {"items": [{"id": "operator"}]},
                            },
                            {
                                "id": "P3",
                                "alive": True,
                                "position": {"x": 250.0, "y": 750.0},
                                "inventory": {"items": [{"id": "vandal"}]},
                            },
                            {
                                "id": "P4",
                                "alive": True,
                                "position": {"x": 300.0, "y": 700.0},
                                "inventory": {"items": [{"id": "phantom"}]},
                            },
                        ],
                    },
                ],
            }
        ],
    }


def _env(seq: int, ts: str, events: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": f"env-{seq}",
        "occurredAt": ts,
        "seriesId": "S1",
        "sequenceNumber": seq,
        "events": events,
    }


def test_rollback_and_reversal_events_and_partial_defender_positions(tmp_path: Path) -> None:
    envelopes = [
        _env(1, "2025-05-01T10:00:00.000Z", [{"id": "e1", "type": "grid-started-feed"}]),
        # Game G_BAD starts, plays 1 round, then gets rolled back via series-!started-game
        _env(
            2,
            "2025-05-01T10:01:00.000Z",
            [
                {
                    "id": "e2",
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": _make_full_state("G_BAD", 1, 0, 0),
                }
            ],
        ),
        _env(
            3,
            "2025-05-01T10:02:00.000Z",
            [{"id": "e3", "type": "team-won-round", "actor": {"id": "T1"}}],
        ),
        _env(
            4,
            "2025-05-01T10:02:30.000Z",
            [{"id": "e4", "type": "series-!started-game", "target": {"id": "G_BAD"}}],
        ),
        # Game G_GOOD: round 1 has reversed plant + kill + winner; round 2 is aborted (no winner)
        _env(
            5,
            "2025-05-01T10:05:00.000Z",
            [
                {
                    "id": "e5",
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": _make_full_state("G_GOOD", 1, 0, 0),
                }
            ],
        ),
        _env(
            6,
            "2025-05-01T10:05:30.000Z",
            [
                {
                    "id": "e6",
                    "type": "round-ended-freezetime",
                    "includesFullState": True,
                    "seriesState": _make_full_state("G_GOOD", 1, 0, 0),
                }
            ],
        ),
        _env(
            7,
            "2025-05-01T10:05:40.000Z",
            [
                {
                    "id": "e7",
                    "type": "player-completed-plantBomb",
                    "actor": {
                        "id": "P1",
                        "state": {"game": {"position": {"x": 850.0, "y": 850.0}}},
                    },
                },
                {"id": "e8", "type": "player-!completed-plantBomb"},
                {
                    "id": "e9",
                    "type": "player-killed-player",
                    "actor": {
                        "id": "P1",
                        "state": {"game": {"position": {"x": 220.0, "y": 780.0}}},
                    },
                    "target": {
                        "id": "P2",
                        "state": {"game": {"position": {"x": 210.0, "y": 790.0}}},
                    },
                },
            ],
        ),
        _env(
            8,
            "2025-05-01T10:06:00.000Z",
            [
                {"id": "e10", "type": "team-won-round", "actor": {"id": "T2"}},
                {"id": "e11", "type": "team-!won-round", "actor": {"id": "T2"}},
                {"id": "e12", "type": "team-won-round", "actor": {"id": "T1"}},
            ],
        ),
        # Aborted round 2 (no winner) should be excluded
        _env(
            9,
            "2025-05-01T10:07:00.000Z",
            [
                {
                    "id": "e13",
                    "type": "game-started-round",
                    "includesFullState": True,
                    "seriesState": _make_full_state("G_GOOD", 2, 1, 0, finished=True),
                }
            ],
        ),
    ]

    feed_path = tmp_path / "events_S1_grid.jsonl.zst"
    with zstd.open(feed_path, "wt", encoding="utf-8") as handle:
        for env in envelopes:
            handle.write(json.dumps(env) + "\n")

    streamed = list(stream_grid_envelopes(tmp_path, "events_S1_grid.jsonl.zst"))
    result = normalize_series_stream("S1", "2025-05-01T10:00:00Z", streamed)

    assert result.rolled_back_game_ids == ("G_BAD",)
    assert len(result.games) == 1
    assert result.games[0].game_id == "G_GOOD"
    assert result.games[0].rounds_parsed == 1
    assert len(result.rounds) == 2  # T1 + T2 for completed round 1 only

    t1_round = next(r for r in result.rounds if r.team_id == "T1")
    t2_round = next(r for r in result.rounds if r.team_id == "T2")
    assert t1_round.won_round is True
    assert t1_round.plant_pos is None  # reversed by player-!completed-plantBomb
    assert t1_round.first_contact_pos == (220.0, 780.0)
    assert t2_round.won_round is False
    assert t2_round.has_operator is True
    # Defender positions tracked from freezetime + partial events within [0, 15s]
    assert len(t2_round.defender_positions_at_t) == 3

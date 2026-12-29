"""Pure condition modules covering round outcome, economy, score, pistol aftermath, and Operator."""

from __future__ import annotations

from dataclasses import dataclass

from pipeline.normalize.rounds import RoundSnapshot, Side
from pipeline.registry.base import ConditionModule

BOTH_SIDES: tuple[Side, ...] = ("attack", "defense")


@dataclass(frozen=True)
class PrevRoundWonCondition:
    id: str = "prev_round_won"
    version: str = "1.0.0"
    label: str = "After winning the previous round"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        return round_snap.prev_round_won


@dataclass(frozen=True)
class PrevRoundLostCondition:
    id: str = "prev_round_lost"
    version: str = "1.0.0"
    label: str = "After losing the previous round"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        return (not round_snap.prev_round_won) if round_snap.prev_round_won is not None else None


@dataclass(frozen=True)
class EconomyLowBuyCondition:
    id: str = "economy_low_buy"
    version: str = "1.0.0"
    label: str = "On low-economy buy (loadout < 15,000)"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        if round_snap.team_loadout_value is None:
            return None
        return round_snap.team_loadout_value < 15000


@dataclass(frozen=True)
class EconomyFullBuyCondition:
    id: str = "economy_full_buy"
    version: str = "1.0.0"
    label: str = "On full buy (loadout >= 18,000)"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        if round_snap.team_loadout_value is None:
            return None
        return round_snap.team_loadout_value >= 18000


@dataclass(frozen=True)
class ScoreTrailingCondition:
    id: str = "score_trailing"
    version: str = "1.0.0"
    label: str = "When trailing in round score"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        return round_snap.team_score_before < round_snap.opponent_score_before


@dataclass(frozen=True)
class ScoreLeadingCondition:
    id: str = "score_leading"
    version: str = "1.0.0"
    label: str = "When leading in round score"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        return round_snap.team_score_before > round_snap.opponent_score_before


@dataclass(frozen=True)
class PistolWonAftermathCondition:
    id: str = "pistol_won_aftermath"
    version: str = "1.0.0"
    label: str = "Round immediately after winning pistol"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        if round_snap.prev_round_won is None:
            return None
        return round_snap.round_number in (2, 14) and round_snap.prev_round_won is True


@dataclass(frozen=True)
class PistolLostAftermathCondition:
    id: str = "pistol_lost_aftermath"
    version: str = "1.0.0"
    label: str = "Round immediately after losing pistol"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        if round_snap.prev_round_won is None:
            return None
        return round_snap.round_number in (2, 14) and round_snap.prev_round_won is False


@dataclass(frozen=True)
class OperatorOwnedCondition:
    id: str = "operator_owned"
    version: str = "1.0.0"
    label: str = "When holding an Operator"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        if not round_snap.data_quality.has_freezetime_state:
            return None
        return round_snap.has_operator


@dataclass(frozen=True)
class OperatorLostPrevCondition:
    id: str = "operator_lost_prev"
    version: str = "1.0.0"
    label: str = "Round immediately after losing an Operator"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES

    def evaluate(self, round_snap: RoundSnapshot) -> bool | None:
        if round_snap.round_number <= 1:
            return None
        return round_snap.prev_round_lost_operator


def default_conditions() -> tuple[ConditionModule, ...]:
    """Return the canonical tuple of registered condition modules."""
    return (
        PrevRoundWonCondition(),
        PrevRoundLostCondition(),
        EconomyLowBuyCondition(),
        EconomyFullBuyCondition(),
        ScoreTrailingCondition(),
        ScoreLeadingCondition(),
        PistolWonAftermathCondition(),
        PistolLostAftermathCondition(),
        OperatorOwnedCondition(),
        OperatorLostPrevCondition(),
    )

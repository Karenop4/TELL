"""Pure behavior modules for contact/plant, defender distribution, Operator, and early utility."""

from __future__ import annotations

from dataclasses import dataclass

from pipeline.normalize.rounds import RoundSnapshot, Side
from pipeline.normalize.zones import classify_sector
from pipeline.registry.base import BehaviorModule, BehaviorObservation, PositionSemantics

ATTACK_ONLY: tuple[Side, ...] = ("attack",)
DEFENSE_ONLY: tuple[Side, ...] = ("defense",)
BOTH_SIDES: tuple[Side, ...] = ("attack", "defense")


def _contact_or_plant_point(snap: RoundSnapshot) -> tuple[float, float, str] | None:
    if snap.plant_pos is not None:
        nx, ny = snap.map_bounds.normalize(*snap.plant_pos)
        return (round(nx, 4), round(ny, 4), "plant")
    if snap.first_contact_pos is not None:
        nx, ny = snap.map_bounds.normalize(*snap.first_contact_pos)
        return (round(nx, 4), round(ny, 4), "contact")
    return None


@dataclass(frozen=True)
class ContactOrPlantAxisBehavior:
    """First contact or bomb plant occurring in a specified map half."""

    id: str
    label: str
    axis: str  # "x" or "y"
    upper_half: bool
    version: str = "1.0.0"
    applicable_sides: tuple[Side, ...] = ATTACK_ONLY
    position_semantics: PositionSemantics = "contact_or_plant"

    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None:
        pt = _contact_or_plant_point(round_snap)
        if pt is None:
            return None
        nx, ny, kind = pt
        coord = nx if self.axis == "x" else ny
        hit = (coord >= 0.5) if self.upper_half else (coord < 0.5)
        return BehaviorObservation(
            occurred=hit,
            norm_x=nx,
            norm_y=ny,
            zone_id=classify_sector(nx, ny),
            point_kind=kind,
        )


@dataclass(frozen=True)
class DefenderHeavyHalfBehavior:
    """3+ defenders positioned in a specified map half at the configured snapshot time."""

    id: str
    label: str
    axis: str  # "x" or "y"
    upper_half: bool
    version: str = "1.0.0"
    applicable_sides: tuple[Side, ...] = DEFENSE_ONLY
    position_semantics: PositionSemantics = "player_position"

    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None:
        if len(round_snap.defender_positions_at_t) < 3:
            return None
        norm_pts = [
            round_snap.map_bounds.normalize(x, y) for x, y in round_snap.defender_positions_at_t
        ]
        count = sum(
            1 for nx, ny in norm_pts if ((nx if self.axis == "x" else ny) >= 0.5) == self.upper_half
        )
        avg_x = round(sum(p[0] for p in norm_pts) / len(norm_pts), 4)
        avg_y = round(sum(p[1] for p in norm_pts) / len(norm_pts), 4)
        return BehaviorObservation(
            occurred=count >= 3,
            norm_x=avg_x,
            norm_y=avg_y,
            zone_id=classify_sector(avg_x, avg_y),
            point_kind="defender",
        )


@dataclass(frozen=True)
class OperatorZoneBehavior:
    """Operator holder positioned in a specified map half on first observed engagement."""

    id: str
    label: str
    upper_half: bool
    version: str = "1.0.0"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES
    position_semantics: PositionSemantics = "player_position"

    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None:
        if not round_snap.has_operator or round_snap.operator_position is None:
            return None
        nx, ny = round_snap.map_bounds.normalize(*round_snap.operator_position)
        nx_r, ny_r = round(nx, 4), round(ny, 4)
        hit = (nx >= 0.5) if self.upper_half else (nx < 0.5)
        return BehaviorObservation(
            occurred=hit,
            norm_x=nx_r,
            norm_y=ny_r,
            zone_id=classify_sector(nx_r, ny_r),
            point_kind="operator",
        )


@dataclass(frozen=True)
class EarlyUtilityCastHalfBehavior:
    """Majority of early ability casts originate from a map half (cast position only)."""

    id: str
    label: str
    axis: str
    upper_half: bool
    version: str = "1.0.0"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES
    position_semantics: PositionSemantics = "cast_position"

    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None:
        if not round_snap.early_ability_casts:
            return None
        norm_pts = [
            round_snap.map_bounds.normalize(c.x, c.y) for c in round_snap.early_ability_casts
        ]
        count = sum(
            1 for nx, ny in norm_pts if ((nx if self.axis == "x" else ny) >= 0.5) == self.upper_half
        )
        first_x, first_y = round(norm_pts[0][0], 4), round(norm_pts[0][1], 4)
        return BehaviorObservation(
            occurred=count > (len(norm_pts) / 2.0),
            norm_x=first_x,
            norm_y=first_y,
            zone_id=classify_sector(first_x, first_y),
            point_kind="ability_cast",
        )


@dataclass(frozen=True)
class UltraEarlyUtilityCastBehavior:
    """2+ ability casts within the first 5 seconds of live play (cast position only)."""

    id: str = "early_utility_ultra_fast_cast"
    version: str = "1.0.0"
    label: str = "2+ abilities cast in first 5s (cast position)"
    applicable_sides: tuple[Side, ...] = BOTH_SIDES
    position_semantics: PositionSemantics = "cast_position"

    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None:
        if not round_snap.data_quality.has_freezetime_state:
            return None
        fast = [c for c in round_snap.early_ability_casts if c.seconds_since_live <= 5.0]
        if fast:
            nx, ny = round_snap.map_bounds.normalize(fast[0].x, fast[0].y)
            nx_r, ny_r = round(nx, 4), round(ny, 4)
            return BehaviorObservation(
                occurred=len(fast) >= 2,
                norm_x=nx_r,
                norm_y=ny_r,
                zone_id=classify_sector(nx_r, ny_r),
                point_kind="ability_cast",
            )
        return BehaviorObservation(occurred=False)


def default_behaviors() -> tuple[BehaviorModule, ...]:
    """Return the canonical tuple of registered behavior modules."""
    return (
        ContactOrPlantAxisBehavior(
            id="first_contact_or_plant_west",
            label="First contact or plant hits West half",
            axis="x",
            upper_half=False,
        ),
        ContactOrPlantAxisBehavior(
            id="first_contact_or_plant_east",
            label="First contact or plant hits East half",
            axis="x",
            upper_half=True,
        ),
        ContactOrPlantAxisBehavior(
            id="first_contact_or_plant_north",
            label="First contact or plant hits North half",
            axis="y",
            upper_half=True,
        ),
        ContactOrPlantAxisBehavior(
            id="first_contact_or_plant_south",
            label="First contact or plant hits South half",
            axis="y",
            upper_half=False,
        ),
        DefenderHeavyHalfBehavior(
            id="defender_heavy_west_t15",
            label="3+ defenders positioned in West half at t=15s",
            axis="x",
            upper_half=False,
        ),
        DefenderHeavyHalfBehavior(
            id="defender_heavy_east_t15",
            label="3+ defenders positioned in East half at t=15s",
            axis="x",
            upper_half=True,
        ),
        DefenderHeavyHalfBehavior(
            id="defender_heavy_north_t15",
            label="3+ defenders positioned in North half at t=15s",
            axis="y",
            upper_half=True,
        ),
        DefenderHeavyHalfBehavior(
            id="defender_heavy_south_t15",
            label="3+ defenders positioned in South half at t=15s",
            axis="y",
            upper_half=False,
        ),
        OperatorZoneBehavior(
            id="operator_zone_west",
            label="Operator player anchors West half",
            upper_half=False,
        ),
        OperatorZoneBehavior(
            id="operator_zone_east",
            label="Operator player anchors East half",
            upper_half=True,
        ),
        EarlyUtilityCastHalfBehavior(
            id="early_utility_cast_west",
            label="Early utility cast from West half (cast position, < 15s)",
            axis="x",
            upper_half=False,
        ),
        EarlyUtilityCastHalfBehavior(
            id="early_utility_cast_east",
            label="Early utility cast from East half (cast position, < 15s)",
            axis="x",
            upper_half=True,
        ),
        UltraEarlyUtilityCastBehavior(),
    )

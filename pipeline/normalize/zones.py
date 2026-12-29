"""Pure coordinate-derived map zone definitions (original geometry, zero Riot assets)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MapZone:
    """One axis-aligned normalized zone in `[0.0, 1.0] x [0.0, 1.0]`."""

    zone_id: str
    label: str
    x_min: float
    x_max: float
    y_min: float
    y_max: float


# Four canonical coordinate zones used as fallback for unknown map IDs.
DEFAULT_MAP_ZONES: tuple[MapZone, ...] = (
    MapZone("nw_sector", "Northwest Sector", 0.0, 0.5, 0.5, 1.0),
    MapZone("ne_sector", "Northeast Sector", 0.5, 1.0, 0.5, 1.0),
    MapZone("sw_sector", "Southwest Sector", 0.0, 0.5, 0.0, 0.5),
    MapZone("se_sector", "Southeast Sector", 0.5, 1.0, 0.0, 0.5),
)

# Original 3-lane schematic partition for 3-site maps (Lotus, Haven) — zero Riot art.
THREE_LANE_ZONES: tuple[MapZone, ...] = (
    MapZone("nw_wing", "NW Wing", 0.0, 0.34, 0.5, 1.0),
    MapZone("n_center", "North Center", 0.34, 0.66, 0.5, 1.0),
    MapZone("ne_wing", "NE Wing", 0.66, 1.0, 0.5, 1.0),
    MapZone("sw_wing", "SW Wing", 0.0, 0.34, 0.0, 0.5),
    MapZone("s_center", "South Center", 0.34, 0.66, 0.0, 0.5),
    MapZone("se_wing", "SE Wing", 0.66, 1.0, 0.0, 0.5),
)

# Original 2-wing + mid corridor schematic partition for standard 2-site maps.
TWO_WING_MID_ZONES: tuple[MapZone, ...] = (
    MapZone("nw_sector", "NW Wing", 0.0, 0.38, 0.5, 1.0),
    MapZone("mid_north", "Mid North", 0.38, 0.62, 0.5, 1.0),
    MapZone("ne_sector", "NE Wing", 0.62, 1.0, 0.5, 1.0),
    MapZone("sw_sector", "SW Wing", 0.0, 0.38, 0.0, 0.5),
    MapZone("mid_south", "Mid South", 0.38, 0.62, 0.0, 0.5),
    MapZone("se_sector", "SE Wing", 0.62, 1.0, 0.0, 0.5),
)

_THREE_SITE_MAPS = frozenset({"lotus", "haven"})
_TWO_SITE_MAPS = frozenset(
    {
        "ascent",
        "bind",
        "split",
        "icebox",
        "breeze",
        "fracture",
        "pearl",
        "sunset",
        "abyss",
        "corrode",
    }
)


def zones_for_map(map_id: str) -> tuple[MapZone, ...]:
    """Return original schematic coordinate zones tailored to the map's lane layout."""
    normalized = map_id.strip().lower()
    if normalized in _THREE_SITE_MAPS:
        return THREE_LANE_ZONES
    if normalized in _TWO_SITE_MAPS:
        return TWO_WING_MID_ZONES
    return DEFAULT_MAP_ZONES


def classify_sector(nx: float, ny: float) -> str:
    """Classify a normalized `(nx, ny)` point into one of the four canonical sectors."""
    east = nx >= 0.5
    north = ny >= 0.5
    if north and not east:
        return "nw_sector"
    if north and east:
        return "ne_sector"
    if not north and not east:
        return "sw_sector"
    return "se_sector"


def classify_half_x(nx: float) -> str:
    """Classify normalized `nx` into `west_half` or `east_half`."""
    return "west_half" if nx < 0.5 else "east_half"


def classify_half_y(ny: float) -> str:
    """Classify normalized `ny` into `south_half` or `north_half`."""
    return "south_half" if ny < 0.5 else "north_half"


def _serialize_zones(zones: tuple[MapZone, ...]) -> list[dict[str, str | float]]:
    return [
        {
            "zone_id": z.zone_id,
            "label": z.label,
            "x_min": z.x_min,
            "x_max": z.x_max,
            "y_min": z.y_min,
            "y_max": z.y_max,
        }
        for z in zones
    ]


def zones_for_map_as_dicts(map_id: str) -> list[dict[str, str | float]]:
    """Serialize map-specific original coordinate zones to contract-compliant dicts."""
    return _serialize_zones(zones_for_map(map_id))


def default_zones_as_dicts() -> list[dict[str, str | float]]:
    """Serialize `DEFAULT_MAP_ZONES` to contract-compliant dictionaries."""
    return _serialize_zones(DEFAULT_MAP_ZONES)

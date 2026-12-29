"""Pure statistical calculations: Wilson 95% CI, lift, chronological split, and Tell status."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

TellStatus = Literal["held", "broke", "insufficient_data"]

WILSON_Z_95: float = 1.959963984540054


@dataclass(frozen=True)
class ThresholdConfig:
    """Single source of truth for discovery/held-out backtest thresholds."""

    schema_version: str
    discovery_split_ratio: float
    min_discovery_n: int
    min_heldout_n: int
    min_discovery_lift: float
    min_heldout_lift: float
    max_tells_per_view: int
    defender_snapshot_seconds: int
    early_utility_window_seconds: int


@dataclass(frozen=True)
class MetricEstimate:
    """Binomial rate estimate with exact counts and Wilson 95% confidence interval."""

    k: int
    n: int
    rate: float | None
    ci_low: float | None
    ci_high: float | None


def load_thresholds(config_path: Path) -> ThresholdConfig:
    """Load threshold configuration from a JSON file."""
    with config_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    return ThresholdConfig(
        schema_version=str(raw["schema_version"]),
        discovery_split_ratio=float(raw["discovery_split_ratio"]),
        min_discovery_n=int(raw["min_discovery_n"]),
        min_heldout_n=int(raw["min_heldout_n"]),
        min_discovery_lift=float(raw["min_discovery_lift"]),
        min_heldout_lift=float(raw["min_heldout_lift"]),
        max_tells_per_view=int(raw["max_tells_per_view"]),
        defender_snapshot_seconds=int(raw["defender_snapshot_seconds"]),
        early_utility_window_seconds=int(raw["early_utility_window_seconds"]),
    )


def wilson_95_interval(k: int, n: int) -> MetricEstimate:
    """Compute proportion `k/n` and its Wilson 95% confidence interval bounded in `[0, 1]`."""
    if n <= 0:
        return MetricEstimate(k=0, n=0, rate=None, ci_low=None, ci_high=None)
    if k < 0 or k > n:
        msg = f"Invalid binomial counts: k={k}, n={n}"
        raise ValueError(msg)
    p = k / n
    z = WILSON_Z_95
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half_width = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    ci_low = max(0.0, center - half_width)
    ci_high = min(1.0, center + half_width)
    return MetricEstimate(
        k=k,
        n=n,
        rate=round(p, 6),
        ci_low=round(ci_low, 6),
        ci_high=round(ci_high, 6),
    )


def compute_lift(baseline: MetricEstimate, conditional: MetricEstimate) -> float | None:
    """Compute `P(behavior | condition) - P(behavior)`, or None if either rate is undefined."""
    if baseline.rate is None or conditional.rate is None:
        return None
    return round(conditional.rate - baseline.rate, 6)


def split_series_chronologically(
    series_dates: list[tuple[str, str]],
    discovery_ratio: float,
) -> tuple[set[str], set[str]]:
    """Partition unique `(series_date, series_id)` pairs into discovery and held-out sets.

    Splits strictly by series date order (tie-broken by `series_id`), never by round.
    Requires at least 2 series to form non-empty discovery and held-out partitions.
    """
    unique = sorted(set(series_dates), key=lambda item: (item[0], item[1]))
    total = len(unique)
    if total < 2:
        return ({sid for _, sid in unique}, set())
    cut = int(math.floor(total * discovery_ratio))
    cut = max(1, min(total - 1, cut))
    discovery_ids = {sid for _, sid in unique[:cut]}
    heldout_ids = {sid for _, sid in unique[cut:]}
    return (discovery_ids, heldout_ids)


def classify_tell_status(
    discovery_cond_n: int,
    discovery_lift: float | None,
    heldout_cond_n: int,
    heldout_lift: float | None,
    thresholds: ThresholdConfig,
) -> TellStatus:
    """Classify a candidate habit into `held`, `broke`, or `insufficient_data`."""
    if (
        discovery_cond_n < thresholds.min_discovery_n
        or heldout_cond_n < thresholds.min_heldout_n
        or discovery_lift is None
        or heldout_lift is None
    ):
        return "insufficient_data"
    if (
        discovery_lift >= thresholds.min_discovery_lift
        and heldout_lift >= thresholds.min_heldout_lift
    ):
        return "held"
    return "broke"

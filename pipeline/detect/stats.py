"""Pure statistical math: Wilson 95% CI, lift, 3-way split, permutation test, and BH-FDR."""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

TellStatus = Literal["held", "broke", "insufficient_data"]

WILSON_Z_95: float = 1.959963984540054


@dataclass(frozen=True)
class ThresholdConfig:
    """Single source of truth for discovery/held-out/lockbox backtest thresholds."""

    schema_version: str
    discovery_split_ratio: float
    heldout_split_ratio: float
    lockbox_split_ratio: float
    min_discovery_n: int
    min_heldout_n: int
    min_discovery_lift: float
    min_heldout_lift: float
    permutation_count: int
    max_fdr_q: float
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
        heldout_split_ratio=float(raw.get("heldout_split_ratio", 0.3)),
        lockbox_split_ratio=float(raw.get("lockbox_split_ratio", 0.2)),
        min_discovery_n=int(raw["min_discovery_n"]),
        min_heldout_n=int(raw["min_heldout_n"]),
        min_discovery_lift=float(raw["min_discovery_lift"]),
        min_heldout_lift=float(raw["min_heldout_lift"]),
        permutation_count=int(raw.get("permutation_count", 500)),
        max_fdr_q=float(raw.get("max_fdr_q", 0.10)),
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


def split_series_three_way(
    series_dates: list[tuple[str, str]],
    discovery_ratio: float,
    heldout_ratio: float,
    lockbox_ratio: float = 0.2,
) -> tuple[set[str], set[str], set[str]]:
    """Chronologically partition unique series into `(discovery, heldout, lockbox)` sets.

    - `< 2` series: all in discovery.
    - `2` series: 1 discovery, 1 held-out, 0 lockbox.
    - `>= 3` series (with `lockbox_ratio > 0`): guarantees at least 1 series in each split,
      reserving the strictly most recent series as the untouched final lockbox.
    """
    unique = sorted(set(series_dates), key=lambda item: (item[0], item[1]))
    total = len(unique)
    if total < 2:
        return ({sid for _, sid in unique}, set(), set())
    if total == 2 or lockbox_ratio <= 0.0:
        disc, held = split_series_chronologically(series_dates, discovery_ratio)
        return (disc, held, set())

    lock_n = max(1, int(round(total * lockbox_ratio)))
    lock_n = min(lock_n, total - 2)
    non_lock = total - lock_n
    disc_share = discovery_ratio / max(1e-9, discovery_ratio + heldout_ratio)
    disc_n = max(1, min(non_lock - 1, int(math.floor(non_lock * disc_share))))
    held_n = non_lock - disc_n

    disc_ids = {sid for _, sid in unique[:disc_n]}
    held_ids = {sid for _, sid in unique[disc_n : disc_n + held_n]}
    lock_ids = {sid for _, sid in unique[disc_n + held_n :]}
    return (disc_ids, held_ids, lock_ids)


def within_series_permutation_p_value(
    series_observations: list[tuple[list[bool], list[bool]]],
    observed_lift: float,
    num_permutations: int,
    seed_key: str,
) -> float | None:
    """Compute a deterministic one-sided permutation p-value shuffling condition within each series.

    Each element of `series_observations` is `(cond_flags, beh_flags)` for all behavior-observable
    rounds in one held-out series. Shuffling `cond_flags` inside each series preserves within-series
    condition frequency and baseline behavior rate while breaking round-level condition-behavior
    coupling.
    """
    total_obs = 0
    total_beh = 0
    total_cond = 0
    series_specs: list[tuple[int, int, int]] = []
    for cond_flags, beh_flags in series_observations:
        n_s = len(beh_flags)
        if n_s == 0:
            continue
        c_s = sum(1 for c in cond_flags if c)
        b_s = sum(1 for b in beh_flags if b)
        total_obs += n_s
        total_beh += b_s
        total_cond += c_s
        series_specs.append((n_s, b_s, c_s))

    if total_obs == 0 or total_cond == 0 or num_permutations <= 0:
        return None

    base_rate = total_beh / total_obs
    obs_threshold = observed_lift - 1e-12
    seed_bytes = hashlib.sha256(seed_key.encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(seed_bytes[:8], "big"))  # noqa: S311

    exceedances = 0
    # Pre-build per-series boolean behavior pools (shuffled in-place or sampled without replacement)
    pools: list[tuple[list[int], int]] = []
    fixed_hits = 0
    for n_s, b_s, c_s in series_specs:
        if c_s == 0 or b_s == 0:
            continue
        if c_s == n_s:
            fixed_hits += b_s
            continue
        if b_s == n_s:
            fixed_hits += c_s
            continue
        pools.append(([1] * b_s + [0] * (n_s - b_s), c_s))

    for _ in range(num_permutations):
        perm_hits = fixed_hits
        for pool, c_s in pools:
            perm_hits += sum(rng.sample(pool, c_s))
        perm_lift = (perm_hits / total_cond) - base_rate
        if perm_lift >= obs_threshold:
            exceedances += 1

    return round((1 + exceedances) / (num_permutations + 1), 6)


def benjamini_hochberg(p_values: dict[str, float]) -> dict[str, float]:
    """Apply step-up Benjamini-Hochberg FDR correction across `{hypothesis_id: p_value}`."""
    m = len(p_values)
    if m == 0:
        return {}
    ordered = sorted(p_values.items(), key=lambda kv: (kv[1], kv[0]))
    adjusted = [0.0] * m
    running_min = 1.0
    for idx in range(m - 1, -1, -1):
        rank = idx + 1
        raw_q = ordered[idx][1] * m / rank
        running_min = min(running_min, raw_q, 1.0)
        adjusted[idx] = round(running_min, 6)
    return {ordered[idx][0]: adjusted[idx] for idx in range(m)}


def classify_tell_status(
    discovery_cond_n: int,
    discovery_lift: float | None,
    heldout_cond_n: int,
    heldout_lift: float | None,
    thresholds: ThresholdConfig,
    q_value: float | None = None,
) -> TellStatus:
    """Classify a candidate habit into `held`, `broke`, or `insufficient_data`.

    Requires minimum sample sizes in discovery and held-out, positive lifts above fixed
    thresholds in both splits, AND Benjamini-Hochberg adjusted `q_value <= max_fdr_q`.
    """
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
        and q_value is not None
        and q_value <= thresholds.max_fdr_q
    ):
        return "held"
    return "broke"

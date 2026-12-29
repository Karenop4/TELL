"""Command-line entry point for TELL synthetic and aggregate pipeline runs."""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pipeline import PIPELINE_VERSION
from pipeline.backtest.engine import run_chronological_backtest
from pipeline.cache.feature_store import FeatureMatrixCache
from pipeline.detect.stats import load_thresholds
from pipeline.export.static_json import write_static_dataset
from pipeline.ingest.games_meta import SeriesIndexEntry, load_val_series_index, load_val_teams_meta
from pipeline.ingest.stream_zst import (
    compute_file_sha256,
    stream_ability_supplement,
    stream_grid_envelopes,
)
from pipeline.normalize.rounds import normalize_series_stream
from pipeline.registry.base import HabitRegistry, SeriesFeatureMatrix
from pipeline.registry.behaviors.core import default_behaviors
from pipeline.registry.conditions.core import default_conditions
from pipeline.synthetic import export_synthetic_dataset


def _extract_one_series(
    args: tuple[
        Path,
        SeriesIndexEntry,
        str,
        float,
        float,
    ],
) -> SeriesFeatureMatrix:
    """Worker function: stream, normalize, and extract feature matrix for one series."""
    data_dir, entry, file_sha, def_secs, util_secs = args
    registry = HabitRegistry(conditions=default_conditions(), behaviors=default_behaviors())
    supp_iter = (
        stream_ability_supplement(data_dir, entry.ability_supplement)
        if entry.ability_supplement
        else None
    )
    parsed = normalize_series_stream(
        series_id=entry.series_id,
        series_date=entry.scheduled_start,
        envelopes=stream_grid_envelopes(data_dir, entry.file),
        supplement_records=supp_iter,
        defender_snapshot_seconds=def_secs,
        early_utility_window_seconds=util_secs,
    )
    return registry.extract_series_features(
        series_id=entry.series_id,
        series_date=entry.scheduled_start,
        file_sha256=file_sha,
        pipeline_version=PIPELINE_VERSION,
        rounds=parsed.rounds,
    )


def _run_aggregate(
    data_dir: Path,
    out_dir: Path,
    cache_dir: Path,
    thresholds_path: Path,
    max_series: int | None,
    workers: int,
) -> int:
    thresholds = load_thresholds(thresholds_path)
    registry = HabitRegistry(conditions=default_conditions(), behaviors=default_behaviors())
    reg_hash = registry.registry_hash()
    cache = FeatureMatrixCache(cache_dir)

    series_entries = load_val_series_index(data_dir)
    if max_series is not None:
        series_entries = series_entries[:max_series]
    teams_meta = load_val_teams_meta(data_dir)
    team_names = {tid: entry.name for tid, entry in teams_meta.items()}

    matrices: list[SeriesFeatureMatrix] = []
    cache_hits = 0
    to_compute: list[tuple[Path, SeriesIndexEntry, str, float, float]] = []

    for entry in series_entries:
        file_sha = compute_file_sha256(Path(entry.file), root=data_dir)
        cached = cache.get(entry.series_id, file_sha, PIPELINE_VERSION, reg_hash)
        if cached is not None:
            cache_hits += 1
            matrices.append(cached)
        else:
            to_compute.append(
                (
                    data_dir,
                    entry,
                    file_sha,
                    float(thresholds.defender_snapshot_seconds),
                    float(thresholds.early_utility_window_seconds),
                )
            )

    if to_compute:
        worker_count = max(1, min(workers, len(to_compute)))
        if worker_count == 1:
            for item in to_compute:
                matrix = _extract_one_series(item)
                cache.put(matrix)
                matrices.append(matrix)
        else:
            with ProcessPoolExecutor(max_workers=worker_count) as pool:
                for matrix in pool.map(_extract_one_series, to_compute):
                    cache.put(matrix)
                    matrices.append(matrix)

    manifest, team_payloads = run_chronological_backtest(
        matrices=matrices,
        registry=registry,
        thresholds=thresholds,
        team_names=team_names,
    )
    written = write_static_dataset(out_dir, manifest, team_payloads)

    status_counts: Counter[str] = Counter()
    lockbox_tested = 0
    lockbox_positive = 0
    for payload in team_payloads.values():
        for view in payload["views"]:
            for tell in view["tells"]:
                status_counts[str(tell["status"])] += 1
                if tell["status"] == "held":
                    lb = tell["lockbox"]
                    if lb["conditional"]["n"] >= 1 and lb["lift"] is not None:
                        lockbox_tested += 1
                        if float(lb["lift"]) > 0.0:
                            lockbox_positive += 1

    print(
        f"Exported {len(written)} aggregate files to {out_dir} "
        f"(series={len(matrices)}, cache_hits={cache_hits}, "
        f"hypotheses_tested={manifest['hypotheses_tested']}, "
        f"top5_held={status_counts['held']}, top5_broke={status_counts['broke']}, "
        f"top5_insufficient={status_counts['insufficient_data']}, "
        f"lockbox_positive={lockbox_positive}/{lockbox_tested})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tell-pipeline", description="TELL VALORANT pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_syn = sub.add_parser("synthetic", help="Generate clearly labeled synthetic demo dataset")
    p_syn.add_argument("--out", type=Path, default=Path("web/public/data/synthetic"))
    p_syn.add_argument("--thresholds", type=Path, default=Path("pipeline/config/thresholds.json"))

    default_workers = min(8, os.cpu_count() or 1)
    p_agg = sub.add_parser("aggregate", help="Run chronological backtest on local STL_DATA_DIR")
    p_agg.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter")),
    )
    p_agg.add_argument("--out", type=Path, default=Path("data/aggregate"))
    p_agg.add_argument("--cache-dir", type=Path, default=Path(".tell_cache"))
    p_agg.add_argument("--thresholds", type=Path, default=Path("pipeline/config/thresholds.json"))
    p_agg.add_argument("--max-series", type=int, default=None)
    p_agg.add_argument("--workers", type=int, default=default_workers)

    args = parser.parse_args(argv)
    if args.command == "synthetic":
        written = export_synthetic_dataset(args.out, args.thresholds)
        print(f"Exported {len(written)} synthetic files to {args.out}")
        return 0
    if args.command == "aggregate":
        return _run_aggregate(
            data_dir=args.data_dir,
            out_dir=args.out,
            cache_dir=args.cache_dir,
            thresholds_path=args.thresholds,
            max_series=args.max_series,
            workers=args.workers,
        )
    return 1


if __name__ == "__main__":
    sys.exit(main())

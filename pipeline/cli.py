"""Command-line entry point for TELL synthetic and aggregate pipeline runs."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from pipeline import PIPELINE_VERSION
from pipeline.backtest.engine import run_chronological_backtest
from pipeline.cache.feature_store import FeatureMatrixCache
from pipeline.detect.stats import load_thresholds
from pipeline.export.static_json import write_static_dataset
from pipeline.ingest.games_meta import load_val_series_index, load_val_teams_meta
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


def _run_aggregate(
    data_dir: Path,
    out_dir: Path,
    cache_dir: Path,
    thresholds_path: Path,
    max_series: int | None,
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
    for entry in series_entries:
        file_sha = compute_file_sha256(Path(entry.file), root=data_dir)
        cached = cache.get(entry.series_id, file_sha, PIPELINE_VERSION, reg_hash)
        if cached is not None:
            cache_hits += 1
            matrices.append(cached)
            continue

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
            defender_snapshot_seconds=float(thresholds.defender_snapshot_seconds),
            early_utility_window_seconds=float(thresholds.early_utility_window_seconds),
        )
        matrix = registry.extract_series_features(
            series_id=entry.series_id,
            series_date=entry.scheduled_start,
            file_sha256=file_sha,
            pipeline_version=PIPELINE_VERSION,
            rounds=parsed.rounds,
        )
        cache.put(matrix)
        matrices.append(matrix)

    manifest, team_payloads = run_chronological_backtest(
        matrices=matrices,
        registry=registry,
        thresholds=thresholds,
        team_names=team_names,
    )
    written = write_static_dataset(out_dir, manifest, team_payloads)
    print(
        f"Exported {len(written)} aggregate files to {out_dir} "
        f"(series={len(matrices)}, cache_hits={cache_hits}, "
        f"hypotheses_tested={manifest['hypotheses_tested']})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tell-pipeline", description="TELL VALORANT pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_syn = sub.add_parser("synthetic", help="Generate clearly labeled synthetic demo dataset")
    p_syn.add_argument("--out", type=Path, default=Path("web/public/data/synthetic"))
    p_syn.add_argument("--thresholds", type=Path, default=Path("pipeline/config/thresholds.json"))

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
        )
    return 1


if __name__ == "__main__":
    sys.exit(main())

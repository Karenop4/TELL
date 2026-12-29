"""Deterministic Manifest + Per-Team JSON writer with strict path containment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pipeline.validate.event_guard import resolve_within_root


def write_static_dataset(
    output_dir: Path,
    manifest: dict[str, Any],
    team_payloads: dict[str, dict[str, Any]],
) -> list[Path]:
    """Write `manifest.json` and `teams/<team_id>.json` deterministically (byte-identical)."""
    resolved_out = output_dir.resolve(strict=False)
    teams_dir = resolve_within_root(resolved_out, "teams")
    teams_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    manifest_path = resolve_within_root(resolved_out, "manifest.json")
    manifest_path.write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    written.append(manifest_path)

    for team_id in sorted(team_payloads.keys()):
        target = resolve_within_root(resolved_out, f"teams/{team_id}.json")
        target.write_text(
            json.dumps(team_payloads[team_id], sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        written.append(target)

    return written

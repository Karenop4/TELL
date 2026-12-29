"""Contract validation tests for thresholds.json, manifest.json, and teams/*.json."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from pipeline.synthetic import export_synthetic_dataset

CONTRACTS_DIR = Path("contracts/v1")
THRESHOLDS_PATH = Path("pipeline/config/thresholds.json")


def _build_schema_registry() -> Registry:
    reg: Registry = Registry()
    for schema_file in sorted(CONTRACTS_DIR.glob("*.schema.json")):
        schema = json.loads(schema_file.read_text(encoding="utf-8"))
        resource = Resource.from_contents(schema)
        reg = reg.with_resource(schema["$id"], resource)
        reg = reg.with_resource(schema_file.name, resource)
    return reg


def _validator_for(schema_name: str) -> Draft202012Validator:
    schema = json.loads((CONTRACTS_DIR / schema_name).read_text(encoding="utf-8"))
    return Draft202012Validator(schema, registry=_build_schema_registry())


def test_thresholds_config_matches_schema() -> None:
    payload = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
    _validator_for("thresholds.schema.json").validate(payload)


def test_synthetic_export_matches_schemas_and_is_byte_deterministic(tmp_path: Path) -> None:
    out_a = tmp_path / "run_a"
    out_b = tmp_path / "run_b"

    files_a = export_synthetic_dataset(out_a, THRESHOLDS_PATH)
    files_b = export_synthetic_dataset(out_b, THRESHOLDS_PATH)

    assert [p.relative_to(out_a) for p in files_a] == [p.relative_to(out_b) for p in files_b]
    for pa, pb in zip(files_a, files_b, strict=True):
        assert pa.read_bytes() == pb.read_bytes()

    manifest = json.loads((out_a / "manifest.json").read_text(encoding="utf-8"))
    _validator_for("manifest.schema.json").validate(manifest)
    assert manifest["dataset_kind"] == "synthetic"
    assert "Synthetic" in manifest["dataset_label"]

    team_validator = _validator_for("team-tells.schema.json")
    statuses_seen: set[str] = set()
    for team_entry in manifest["teams"]:
        team_payload = json.loads((out_a / team_entry["data_file"]).read_text(encoding="utf-8"))
        team_validator.validate(team_payload)
        for view in team_payload["views"]:
            assert len(view["tells"]) <= 5
            for tell in view["tells"]:
                statuses_seen.add(tell["status"])

    # Synthetic demo demonstrates all three Tell statuses
    assert statuses_seen == {"held", "broke", "insufficient_data"}

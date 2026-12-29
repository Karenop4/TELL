"""End-to-end verification across CLI synthetic export, contracts, security, and static serving."""

from __future__ import annotations

import functools
import http.server
import json
import threading
import urllib.request
from pathlib import Path

from pipeline.cli import main as cli_main
from scripts.check_data_leak import check_source_patterns, check_web_dist

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_cli_synthetic_end_to_end_and_full_map_side_coverage(tmp_path: Path) -> None:
    """CLI synthetic export generates non-empty views for every listed (team, map, side)."""
    out_dir = tmp_path / "synthetic"
    rc = cli_main(["synthetic", "--out", str(out_dir)])
    assert rc == 0

    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["dataset_kind"] == "synthetic"
    assert manifest["mirror_team_ids"]["cloud9"] is not None
    assert manifest["mirror_team_ids"]["cloud9_gc"] is not None

    for team in manifest["teams"]:
        payload = json.loads((out_dir / team["data_file"]).read_text(encoding="utf-8"))
        views_by_key = {(v["map_id"], v["side"]): v["tells"] for v in payload["views"]}
        for map_id in team["maps_played"]:
            for side in ("attack", "defense"):
                tells = views_by_key.get((map_id, side), [])
                assert 1 <= len(tells) <= 5, (
                    f"Missing or overflowing tells for {team['team_id']} {map_id} {side}"
                )


def test_static_site_bundle_serves_cleanly_with_csp_and_no_leaks() -> None:
    """Serve web/dist over localhost HTTP and verify index CSP, synthetic JSON, and data hygiene."""
    dist_dir = REPO_ROOT / "web" / "dist"
    if not dist_dir.exists():
        # In pure Python-only CI runs before web build, skip bundle check cleanly
        assert check_source_patterns() == []
        return

    assert check_web_dist() == []
    assert check_source_patterns() == []

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(dist_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base_url = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base_url}/index.html", timeout=5) as resp:  # noqa: S310
            html = resp.read().decode("utf-8")
            assert resp.status == 200
            assert "Content-Security-Policy" in html
            assert "default-src 'none'" in html
            assert "unsafe-inline" not in html

        with urllib.request.urlopen(  # noqa: S310
            f"{base_url}/data/synthetic/manifest.json", timeout=5
        ) as resp:
            manifest = json.loads(resp.read().decode("utf-8"))
            assert resp.status == 200
            assert manifest["dataset_kind"] == "synthetic"

        for team in manifest["teams"]:
            with urllib.request.urlopen(  # noqa: S310
                f"{base_url}/data/synthetic/{team['data_file']}", timeout=5
            ) as resp:
                team_data = json.loads(resp.read().decode("utf-8"))
                assert resp.status == 200
                assert team_data["team_id"] == team["team_id"]
    finally:
        server.shutdown()
        server.server_close()

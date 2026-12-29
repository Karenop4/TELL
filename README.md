<p align="left">
  <img src="web/public/favicon.svg" width="52" height="52" alt="TELL logo" align="left" />
</p>

# TELL — VALORANT Conditional Habit Backtester

**TELL** is a **Category 1 (VALORANT / Game Changers)** entry for the **Cloud9 x JetBrains "Sky's The Limit" 2026 Hackathon**, plus an accompanying **Best AI-Powered Workflow Story** case study ([`docs/AI_SHOWCASE.md`](docs/AI_SHOWCASE.md)).

TELL identifies a team's **conditional habits** (*"when condition X occurs, the team performs behavior Y"*)—covering **Operator tendencies**, **early utility cast placement/timing**, **first contact/plant zones**, and **defender distribution**—and validates every candidate **out-of-sample on chronologically later matches** that were never used for discovery. Built for a coach with five minutes before a match, it answers one question:

> **How predictable is this team, and which predictions still hold?**

## Category 1 Alignment (Utility Placement & Operator Profiler)

TELL unifies both Category 1 featured blueprints under a single falsifiable backtesting framework:
- **Utility Placement & Ability Analysis**: Evaluates early-round utility cast zones and ultra-fast (< 5s) utility bursts conditioned on round economy, score state, and previous round outcomes—always explicitly labeled **cast position only** (never landing spot).
- **Operator Tendency & Sniper Profiler**: Tracks Operator ownership (`operator_owned`) and post-loss rounds (`operator_lost_prev`) against Operator anchor zones (`operator_zone_west`, `operator_zone_east`) and defender heavy setups (`t = 15s`).
- **Out-of-Sample Proof (Anti-False-Positive Rigor)**: Candidates are ranked strictly by **Discovery** lift (never by held-out results) and validated via a **within-series permutation test (500 shuffles/series) + Benjamini-Hochberg FDR (`q <= 0.10`)** plus a **final untouched 20% Lockbox** split. Every card reports exact `k/n`, Wilson 95% confidence intervals, `BH q`, total hypotheses tested, and an honest status: `Held`, `Broke`, or `Insufficient data`.
- **Full-Corpus Real Validation (All 857 VALORANT Series)**: Across 160 teams, 13 maps, and **196,920 tested hypotheses**, **127 `held` Tells** survived strict permutation + BH-FDR (vs. **5,017 `broke`** and **5,796 `insufficient_data`** in top-5 views), including **1 `held` Tell on Cloud9**, **2 `held` Tells on Cloud9 GC** (both positive in the untouched Lockbox), and **9 Operator-related `held` Tells**—see [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

## Four Coach Screens

1. **Opponent**: Pick a team, map, and side (`Attack` / `Defense`). View at most **5 ranked Tell cards**, strongest first.
2. **Evidence**: Inspect an original coordinate-drawn SVG map view (zero Riot artwork, map-aware schematic lane geometry, circles vs. diamonds so color is never the sole indicator), discovery vs. held-out metrics, hypotheses tested, and source `series_id` audit trail.
3. **Mirror**: Run the exact same chronological backtest on **Cloud9** and **Cloud9 GC** to see what opponents can learn about our own teams.
4. **Method**: Plain-English definitions of Conditions, Behaviors, Lift, Tells, chronological series-date splitting, Wilson 95% intervals, fixed thresholds, and explicit data limitations.

## JetBrains Tools Used

This project was built end-to-end with **JetBrains** tooling (supporting evidence committed in `.idea/` and `.junie/`):
- **PyCharm**: Primary IDE for Python 3.14 pipeline engineering, strict type-checking diagnostics (`PyTypeCheckerInspection` caught dict-variance bugs alongside `mypy --strict`), test debugging, and one-click shared Run Configurations in `.idea/runConfigurations/`.
- **JetBrains Junie / Air**: Used for structured spec-first planning (see [`.junie/plans/tell-valorant-habits.md`](.junie/plans/tell-valorant-habits.md)) and phased implementation across Phases 1–6, with human review at every phase gate.
- **Full Workflow Case Study (Bonus Prize)**: Read [`docs/AI_SHOWCASE.md`](docs/AI_SHOWCASE.md) for a candid breakdown of real data surprises, failures caught by our tests/IDE, and human corrections.

## Quick Start (1 Command or 1 Click)

Prerequisites: **Python 3.14+**, [`uv`](https://docs.astral.sh/uv/), **Node.js 22+**, and **`pnpm`**.

```bash
# 1. Install all pinned dependencies (Python + Web)
make setup

# 2. Launch the TELL web app immediately with the Synthetic Demo dataset
make start
```

Or open the repository in **PyCharm** and click the green Play button on **`TELL: Start Web Demo`** (`.idea/runConfigurations/TELL_Start_Web_Demo.xml`).

### Common Commands

| Command | What it does |
|---|---|
| `make setup` | Installs pinned Python (`uv sync --frozen`) and Web (`pnpm install --frozen-lockfile`) dependencies |
| `make start` | Starts Vite dev server with Synthetic Demo (and auto-mounts local `data/aggregate` if present, without copying into `web/public/`) |
| `make real STL_DATA_DIR=../stl-hackathon-2026-grid-starter` | Runs the chronological backtest on your external GRID data repo into gitignored `data/aggregate/` |
| `make synthetic` | Deterministically regenerates `web/public/data/synthetic/` |
| `make preview` | Builds and previews the production static site |
| `make check` | Runs the full CI suite locally: `ruff`, `mypy --strict`, `pytest` (unit + contract + E2E), `tsc`, `eslint`, `prettier`, `vitest`, `vite build`, and data-leak/secret guards |

## Architecture

```text
pipeline/    Python 3.14: ingest -> validate -> normalize -> registry -> cache -> backtest -> export
contracts/   Versioned JSON Schemas (contracts/v1/) shared by pipeline and web
web/         React 19 + TypeScript (strict, no any) + Vite static site (GitHub Pages ready)
tests/       unit/, contract/, and e2e/ (pytest) + frontend tests (Vitest)
scripts/     Security & data-leak verification guard
docs/        METHODOLOGY.md, SECURITY.md, AI_SHOWCASE.md, DEMO_SCRIPT.md
```

- **Pure domain core + adapter shell**: Statistical math, rollback logic, and condition/behavior registries are pure functions with zero I/O. Adding a condition or behavior is a single registry module—no engine edits required.
- **Streaming ingestion**: Reads `.jsonl.zst` line by line using Python 3.14's built-in `compression.zstd` with hard line-size (8 MiB) and JSON nesting-depth (32) guards—never decompressing matches to disk or loading full series into memory.
- **Per-series Feature Matrix Cache**: Canonical sorted-key JSON cache keyed by `(file_sha256, pipeline_version, registry_hash)`—zero `pickle`.
- **Deterministic static export**: Manifest + Per-Team JSON (`manifest.json` and `teams/<team_id>.json`) produces byte-identical outputs across repeated runs.
- **Zero backend / zero tracking**: No server, no database, no login, no cookies, no analytics, no third-party scripts, strict Content-Security-Policy.

## Data Hygiene & Synthetic vs. Aggregate Notice

- **This repository contains NO raw or derived GRID match data, and NO GRID metadata CSVs (`meta/`, `series.csv`, etc.).**
- The public static build and GitHub Pages demo ship **only** with the clearly labeled **Synthetic Demo Dataset** (`web/public/data/synthetic/`) and automatically hide the `Aggregate` switcher when no local aggregate export is mounted.
- To analyze official GRID matches locally, clone `stl-hackathon-2026-grid-starter` **outside** this project directory (e.g., `../stl-hackathon-2026-grid-starter`) and run `make real STL_DATA_DIR=../stl-hackathon-2026-grid-starter`.
- In local development, Vite's dev middleware securely serves `../data/aggregate` at `/data/aggregate` on demand without copying files into `web/public/` or `web/dist/`.

## Documentation

- [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) — Statistical definitions, chronological splitting, fixed thresholds, real-data validation summary, and caveats.
- [`docs/SECURITY.md`](docs/SECURITY.md) — Threat model, implemented controls, and known residual risks.
- [`docs/AI_SHOWCASE.md`](docs/AI_SHOWCASE.md) — **Best AI-Powered Workflow Story** case study (PyCharm + Junie/Air development log).
- [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) — Under-3-minute walkthrough script for judges.

## License & Trademarks

Our original source code in this repository is licensed under the MIT License (see [`LICENSE`](LICENSE)). External GRID match data, ability supplements, and metadata CSVs are proprietary and governed strictly by `stl-hackathon-2026-grid-starter/LICENSE.md`—they are excluded from our MIT License and are not distributed in this repository. VALORANT is a trademark of Riot Games, Inc. This project is not endorsed by Riot Games.

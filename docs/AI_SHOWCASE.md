# Best AI-Powered Workflow Story — Building TELL with PyCharm & JetBrains Junie

> **Bonus Prize Case Study (Cloud9 x JetBrains "Sky's The Limit" 2026)**
> How combining **PyCharm**, **JetBrains Junie / Air**, strict static contracts, and a mandatory real-data feasibility gate turned raw `.jsonl.zst` esports streams into a verified, zero-leak scouting tool—and what actually broke along the way.

## 1. The Workflow: Spec-First + Phase Gates + JetBrains Guardrails

Instead of asking an AI agent to "build a VALORANT dashboard in one shot," we enforced a strict engineering loop inside **PyCharm** with **JetBrains Junie**:

1. **Master constraints in [`AGENTS.md`](../AGENTS.md)**: Locked down domain math, security limits, data-hygiene rules (never commit raw GRID files or CSVs), and a 6-phase plan with explicit human approval gates.
2. **Structured plan in [`.junie/plans/tell-valorant-habits.md`](../.junie/plans/tell-valorant-habits.md)**: Junie drafted requirements, JSON Schema contracts, architecture diagrams, edge cases, and test plans before writing production code.
3. **Hard Phase 1 Feasibility Gate**: Before writing a single React component, we parsed 20 real GRID series, reconciled every round and score against `meta/games.csv`, and tested 5 initial habits out-of-sample.
4. **IDE + CI Verification Loop**: Every change had to pass PyCharm inspections (`PyTypeCheckerInspection`), `ruff`, `mypy --strict`, `pytest` (unit + contract + E2E), `tsc --noEmit`, `eslint`, `prettier`, `vitest`, `pnpm audit --audit-level=high`, and automated data-leak/secret scans.
5. **One-click JetBrains Run Configurations**: Committed `.idea/runConfigurations/` (`TELL: Start Web Demo`, `TELL: Run All Checks`, `TELL: Generate Synthetic Demo`, `TELL: Run GRID Pipeline`) so any teammate or judge opens the project in PyCharm and runs it in one click.

## 2. Four Real Failures AI + Tests Caught Early (and How We Fixed Them)

| # | What Broke | How We Caught It | How We Fixed It |
|---|---|---|---|
| **1** | **1 MiB streaming line cap crashed on real GRID data** | Phase 1 inspection of real feeds revealed `includesFullState: true` envelopes reach **2.64 MiB** (`2,769,312` bytes in series `2748754`). | Raised `DEFAULT_MAX_LINE_BYTES` to **8 MiB** while keeping O(1)-memory streaming via Python 3.14's built-in `compression.zstd`. |
| **2** | **Defender snapshot at `t=15s` had only 1.4% coverage (14/998 rounds)** | Phase 1 reconciliation report showed GRID only emits full-state snapshots on structural events (`freezetime`, `plantBomb`, `ended-round`), not on a timer. | Upgraded `pipeline/normalize/rounds.py` in Phase 2 to accumulate each defender's latest position from partial events (ability casts, damage, kills) within `[0, 15s]`. Result: **26 `held` defender Tells** surfaced in our 80-series validation run. |
| **3** | **Phase 1 initial 5 habits yielded `HELD: 0`** | Honesty gate after 20 series showed `>= 3` early ability casts had ~100% baseline on pro teams (zero lift), and 20 series had low per-map power. | Replaced broad counts with directional cast-zone and `< 5s` burst behaviors plus Operator/economy/score conditions—without ever touching held-out thresholds. Across **80 real GRID series** (36,360 hypotheses), **94 `held` Tells** emerged (46 early-utility, 26 defender-distribution, 22 contact/plant), including **6 `held` Tells on Cloud9**. |
| **4** | **7 High/Critical dev advisories + GitHub Pages 404 bug + `.gitignore` trap** | `pnpm audit --audit-level=high` flagged 3 high / 4 critical advisories in initial Vite/Vitest pins; final submission audit caught absolute `/data/...` paths breaking GitHub Pages subpaths, `.idea/` being gitignored, and missing CSV leak guards. | Upgraded to Vite 8.4.2 / Vitest 5.1.2 / jsdom 29.0.1 (**0 vulnerabilities**), switched `loader.ts` to `import.meta.env.BASE_URL` with a secure dev-only Vite aggregate bridge, un-ignored shared `.idea/` configs while keeping `workspace.xml` ignored, and added `scripts/check_data_leak.py` blocking `.zst`, `.jsonl`, and `.csv` leaks. |

## 3. Complete Phase-by-Phase Engineering Log

### Phase 1 — Feasibility Spike on 20 GRID Series
- **Agent actions**: Read `README.md`, `AGENTS.md`, `LICENSE.md`, and `val-ability-supplements/README.md` in `stl-hackathon-2026-grid-starter` first; leveraged Python 3.14 stdlib `compression.zstd`; handled multi-session feeds (`grid-started-feed`), `valid: false` sessions, `series-!started-game` rollbacks (2 detected and discarded), and 1 Hz VCT Americas movement feeds (15/20 series).
- **Reconciliation**: **47 / 47 exact score matches** vs. `meta/games.csv`; **46 / 47 exact round counts** (the single +1 difference in `series=2819676` Haven was an aborted/restarted round 13 with `winner_team_id = None`).
- **Human decision**: Approved advancing to Phase 2 with three targeted fixes—exclude aborted rounds (`winner_team_id is None`), track defender positions from partial events inside `[0, t]`, and replace zero-lift utility counts with zone/timing behaviors.

### Phase 2 — Pipeline Foundation, Contracts & Feature Cache
- **Agent actions**: Authored `contracts/v1/` JSON Schemas (`thresholds`, `manifest`, `team-tells`), upgraded `pipeline/normalize/rounds.py`, added coordinate zone geometry (`pipeline/normalize/zones.py`), pure condition/behavior plugin registry with deterministic `registry_hash`, canonical JSON `FeatureMatrixCache` (no `pickle`), and deterministic synthetic generator (`pipeline/synthetic.py`).
- **IDE / tooling catches**: Added `pythonpath = ["."]` to `pyproject.toml` for `pytest`; PyCharm's `PyTypeCheckerInspection` caught `list[dict[str, object]]` variance in `pipeline/normalize/zones.py`, tightened to `list[dict[str, str | float]]`.

### Phase 3 — Detection Registry, Chronological Backtest & Static Export
- **Agent actions**: Implemented 10 pure conditions (`pipeline/registry/conditions/core.py`) and 13 pure behaviors (`pipeline/registry/behaviors/core.py`), chronological backtest engine (`pipeline/backtest/engine.py`), deterministic Manifest + Per-Team static exporter (`pipeline/export/static_json.py`), CSV formula-injection guard (`pipeline/export/csv_safe.py`), and CLI (`pipeline/cli.py`).
- **IDE / tooling catches**: `mypy --strict` and PyCharm flagged `frozen=True` dataclasses against mutable `Protocol` attributes in `pipeline/registry/base.py`; converted protocol fields to read-only `@property` definitions.

### Phase 4 — Static React Web App
- **Agent actions**: Built React 19 + strict TypeScript (zero `any`) + Vite static app with strict CSP, runtime contract validation rejecting path traversal, four accessible dark-mode screens (**Opponent**, **Evidence**, **Mirror**, **Method**), original coordinate SVG map (`SvgMapView.tsx` with circle vs. diamond split markers and active-zone counts), and Vitest + Testing Library suite.
- **Tooling catches**: Configured `allowBuilds: { esbuild: true }` in `web/pnpm-workspace.yaml` for pnpm 11; resolved `react-hooks/set-state-in-effect` in `web/src/App.tsx` by deriving loading state cleanly without synchronous `setState` inside effects.

### Phase 5 & 6 — Real-Data Validation, Hardening & Submission Polish
- **Real 80-series GRID validation**: Ran `pipeline.cli aggregate` over 80 real chronological series (48 teams, 9 maps, 36,360 hypotheses tested): **94 `held` Tells**, **611 `broke`**, **1,315 `insufficient_data`**, **6 `held` Tells on Cloud9**, and **0.94s cached re-runs** (`80/80` Feature Matrix Cache hits).
- **Developer experience & submission readiness**: Added one-command `Makefile` (`make setup`, `make start`, `make real`, `make check`), PyCharm `.idea/runConfigurations/*.xml`, Vite dev-only aggregate bridge (zero copying into `web/public/`), GitHub Pages deploy workflow (`.github/workflows/deploy.yml`), `tests/e2e/test_end_to_end.py`, and full-coverage synthetic demo views so no dropdown ever hits a blank screen.

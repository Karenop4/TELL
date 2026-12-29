# Best AI-Powered Workflow Story — Building TELL with PyCharm & JetBrains Junie

> **Bonus Prize Case Study (Cloud9 x JetBrains "Sky's The Limit" 2026)**
> A factual engineering log of how we built **TELL** using **PyCharm**, **JetBrains Junie**, and coding agents—including every real defect caught by data inspection, security audits, SonarCloud, and statistical peer review.

## 1. The Workflow: Spec-First + Phase Gates + Automated Guardrails

Instead of generating an unverified dashboard in one prompt, we structured development around explicit contracts and hard verification gates:

1. **Master instructions in [`AGENTS.md`](../AGENTS.md)**: Defined domain math, data-hygiene rules (never commit raw GRID feeds or CSVs), security requirements, and 6 phases.
2. **Structured plan in [`.junie/plans/tell-valorant-habits.md`](../.junie/plans/tell-valorant-habits.md)**: Drafted JSON Schema contracts, streaming architecture, edge cases, and test plans before production implementation.
3. **Mandatory Phase 1 Feasibility Gate**: Parsed 20 real GRID series and reconciled every round and score against `meta/games.csv` before building the UI.
4. **Automated Quality & Security Gate (`make check`)**: Every change ran `ruff`, `mypy --strict`, `pytest` (unit + contract + E2E), `tsc --noEmit`, `eslint`, `prettier`, `vitest`, `vite build`, `pnpm audit --audit-level=high`, SonarCloud, and `scripts/check_data_leak.py`.
5. **One-click PyCharm Run Configurations**: Shared `.idea/runConfigurations/` (`TELL: Start Web Demo`, `TELL: Run All Checks`, `TELL: Generate Synthetic Demo`, `TELL: Run GRID Pipeline`) so opening the repo in PyCharm requires zero CLI memorization.

## 2. Five Real Failures Caught During Build & Review (and How We Fixed Them)

| # | What Failed or Was Flawed | How It Was Caught | Concrete Fix Verified in Code |
|---|---|---|---|
| **1** | **1 MiB streaming line cap broke on real GRID feeds** | Phase 1 inspection showed `includesFullState: true` lines reach **2.64 MiB** (`2,769,312` bytes in series `2748754`). | Raised `DEFAULT_MAX_LINE_BYTES` to **8 MiB** while streaming line-by-line via Python 3.14 `compression.zstd`. |
| **2** | **Defender snapshot at `t=15s` had only 1.4% coverage (14/998 rounds)** | Phase 1 reconciliation revealed GRID emits full-state snapshots only on structural events, not on a fixed timer. | Updated `pipeline/normalize/rounds.py` to track each defender's latest position from partial events (ability casts, damage, kills) inside `[0, 15s]`. |
| **3** | **Initial production backtest had high false positives & held-out ranking bias** | External statistical review simulated pure random noise and showed fixed lift thresholds alone yielded **5–10% false-positive `held` tells**, and ranking by held-out lift inflated top-5 results (94 `held` / 611 `broke` in 80 series). | Added within-series permutation testing (`500` shuffles/series) + Benjamini-Hochberg FDR (`q <= 0.10`), switched ranking strictly to **Discovery lift only**, added a 3-way split with an untouched **Lockbox** (final 20% of series), added `test_null_random_data_yields_almost_no_held_tells` (proving ~0% false positives on random data), and reran all **857 VALORANT series**. |
| **4** | **Strict CSP broke Vite dev styling & Aggregate button errored on GitHub Pages** | Testing `make start` locally showed `style-src 'self'` blocked Vite's injected dev `<style>` tags; GitHub Pages lacked `data/aggregate/` so clicking Aggregate showed an error. | Added dev-only `transformIndexHtml` CSP relaxation in `web/vite.config.ts` (keeping `web/dist/index.html` strictly free of `'unsafe-inline'`, enforced by E2E test), replaced inline bar styles with native `<progress>`, and added `checkAggregateAvailable()` to hide the Aggregate button on public static deployments. |
| **5** | **Dependency advisories, GitHub Actions SHAs, & SonarCloud Quality Gate** | `pnpm audit` flagged 7 high/critical advisories in initial Vite/Vitest pins; GitHub Actions rejected bad SHAs; SonarCloud flagged 6.1% duplication and 12 accessibility/nesting issues. | Upgraded to Vite 8.4.2 / Vitest 5.1.2 (**0 vulnerabilities**), verified all 7 Action SHAs live via `git ls-remote`, extracted shared native `<dialog>` `ModalDialog.tsx` + `SplitDetailCard` + `_accumulate_split`, and resolved all 12 SonarCloud issues. |

## 3. Factual Phase-by-Phase Log

### Phase 1 — Feasibility Spike (20 GRID Series)
- Read `README.md`, `AGENTS.md`, `LICENSE.md`, and `val-ability-supplements/README.md` in `stl-hackathon-2026-grid-starter` first.
- Reconciled 20 series (47 games): **47/47 exact score matches** vs. `meta/games.csv`; **46/47 exact round counts** (the single +1 difference in `series=2819676` Haven was an aborted round 13 with `winner_team_id = None`); **2** `series-!started-game` rollbacks discarded; **15/20** series detected as 1 Hz movement feeds.
- Initial 5-habit spike yielded **`HELD: 0`**, **`BROKE: 26`**, **`INSUFFICIENT_DATA: 49`**—exposing the 1.4% defender-snapshot defect and ~100% baseline on naive ability counts.

### Phase 2 & 3 — Pipeline, Contracts, Registry & Feature Cache
- Authored `contracts/v1/` JSON Schemas (`thresholds`, `manifest`, `team-tells`), pure condition/behavior registries (10 conditions × 13 behaviors), canonical JSON `FeatureMatrixCache` (no `pickle`), deterministic static JSON export, and CSV formula-injection neutralization.
- Fixed `pytest` import path via `pythonpath = ["."]` in `pyproject.toml`, dict-value variance in `pipeline/normalize/zones.py`, and read-only `@property` definitions on `Protocol` classes in `pipeline/registry/base.py` for `mypy --strict`.

### Phase 4 & 5 — Coach Web App, Security & Statistical Overhaul
- Built the static React 19 + strict TypeScript app with tactical VALORANT-inspired dark styling, original SVG logo/maps, **Live Round Check** filtering (with inapplicable chips disabled), instant **Evidence** and **Coach Glossary** `<dialog>` pop-ups, and automated data-leak checks (`scripts/check_data_leak.py`).
- **Full 857-series VALORANT run (with permutation test + BH-FDR + discovery-only ranking + Lockbox)**:
  - Parallelized per-series extraction (`ProcessPoolExecutor`, 12 workers): processed all **857 series** (**160 teams, 13 maps, 196,920 hypotheses tested**).
  - Honest top-5 counts: **127 `held`** (2.5% of powered cards), **5,017 `broke`**, **5,796 `insufficient_data`**; **9** Operator-related `held` Tells (2 `operator_zone_{west,east}`), **1 `held` Tell on Cloud9** (Bind Defense), and **2 `held` Tells on Cloud9 GC** (Lotus Defense, both remaining positive in the final untouched Lockbox).
  - Final untouched Lockbox audit across all `93` testable `held` Tells: **`44/93 (47.3%)` positive**, mean lift **`+1.62 pp`** (vs. `43.8%` / `+0.76 pp` for `broke`).

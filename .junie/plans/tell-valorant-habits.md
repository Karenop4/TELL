---
sessionId: session-261228-210148-1vjn
---

# Requirements

### Overview & Goals
Build **TELL**, an entry for Category 1 (VALORANT / Game Changers) of the Cloud9 x JetBrains "Sky's The Limit" 2026 hackathon. TELL identifies a team's **conditional habits** ("when condition X occurs, the team performs behavior Y") and validates each habit out-of-sample on chronologically later matches that were never used for discovery.

The product answers one core coaching question in under five minutes: **How predictable is this team, and which predictions still hold?**

### Scope
#### In Scope
- **Phase 1 Feasibility Spike**: Parse 20 series from external `$STL_DATA_DIR` (`stl-hackathon-2026-grid-starter`), reconcile rounds/scores with `meta/games.csv`, and backtest 5 initial habits before building the full pipeline or UI.
- **Python Pipeline (`pipeline/`)**: Deterministic, streaming `.jsonl.zst` ingestion, validation, normalization, registry-based condition/behavior feature extraction with per-series Feature Matrix Caching, chronological backtesting, and static JSON export.
- **Shared Contracts (`contracts/v1/`)**: Versioned JSON Schemas shared between the Python pipeline and React web app.
- **Static Web App (`web/`)**: Dark, high-contrast React + TypeScript + Vite static site with four screens (**Opponent**, **Evidence**, **Mirror**, **Method**), original coordinate-derived SVG maps, and a clearly labeled **synthetic** demo dataset alongside aggregate exports.
- **Security, CI & Documentation (`docs/`, `.github/workflows/`)**: Untrusted-input hardening, strict CSP, SHA-pinned CI with data-leak/secret/dependency checks, `METHODOLOGY.md`, `SECURITY.md`, `AI_SHOWCASE.md`, English `README.md`, open-source `LICENSE` (our code only), and a sub-3-minute demo script.

#### Out of Scope
- Any chatbot, LLM assistant, or natural-language query interface.
- User authentication, accounts, login flows, cookies, analytics, or third-party scripts.
- Backend servers, databases, or cloud services.
- Riot Games artwork, map textures, or logos.
- Copying, decompressing to disk, or committing raw or derived GRID data into this repository.

### User Stories
- **As a VALORANT coach preparing for an opponent**, I want to pick an opponent, map, and side and immediately see at most 5 ranked Tell cards so I can spot their strongest verified habits in five minutes.
- **As a coach reviewing a Tell**, I want to inspect the Evidence screen with a coordinate map, `k/n` counts, Wilson 95% intervals, baseline vs. conditional rates, held-out results, and source series IDs so I can trust whether the habit is real or noise.
- **As a Cloud9 or Cloud9 GC coach**, I want a Mirror view showing the exact same analysis run on our own teams so I know what opponents can exploit against us.
- **As a non-technical stakeholder or hackathon judge**, I want a plain-English Method screen explaining lift, chronological backtesting, Wilson intervals, and data limitations (such as ability cast vs. landing positions) so I understand what TELL does and does not claim.

### Functional Requirements
1. **Four-Screen Coach UI**:
   - **Opponent**: Select `team`, `map`, and `side` (Attack / Defense). Display at most **5 Tell cards**, ordered strongest-first by held-out / verified lift.
   - **Evidence**: Display an original coordinate-drawn SVG map view, `k/n` hits/opportunities, baseline rate, discovery vs. held-out lift, Wilson 95% confidence intervals, status (`held`, `broke`, `insufficient data`), total hypotheses tested, and source `series_id` list.
   - **Mirror**: Run the identical opponent-style analysis scoped to **Cloud9** and **Cloud9 GC**.
   - **Method**: Plain-English definitions of Conditions, Behaviors, Lift, Tells, chronological splitting, Wilson 95% CI, and explicit limitations (including that ability positions are **cast** positions, never landing spots).
2. **Domain Definitions & Statistics**:
   - **Conditions** (known before or early in a round): previous round won/lost, economy bucket, score state, pistol aftermath, Operator owned or lost.
   - **Behaviors**: site of first contact or plant, defender distribution at a fixed time, Operator position zone, early utility zone and timing (cast position only).
   - **Lift**: `P(behavior | condition) - P(behavior)` computed within the same `(team_id, map_id, side)`.
   - **Tell**: A habit meeting minimum sample thresholds with positive lift in both the discovery set and the later held-out set.
   - **Chronological Split**: Always split by **series date**, never by round. Report `hypotheses_tested`.
   - **Single Threshold Config**: All sample/lift thresholds live in one config file and are never tuned on the held-out set.
3. **Data Hygiene & Synthetic Demo**:
   - Read `$STL_DATA_DIR/README.md`, `AGENTS.md`, and `LICENSE.md` first; their rules override project instructions.
   - Stream `.jsonl.zst` without loading full matches into memory or decompressing to disk; discard `series-!started-game` rolled-back games and reverse `!` events; join strictly on IDs.
   - Public static build ships only aggregate outputs plus a clearly labeled **synthetic** demo dataset.

### Non-Functional Requirements
- **Determinism**: Identical inputs produce byte-identical pipeline outputs.
- **Performance**: Per-series Feature Matrix Caching avoids re-streaming unchanged `.jsonl.zst` files; Manifest + Per-Team JSON keeps browser initial load small and fast.
- **Security**: Untrusted data validation (schema, line-size cap, nesting-depth cap, strict path containment), zero `eval`/`pickle`/`shell=True`/`dangerouslySetInnerHTML`, escaped team/player names, CSV formula-injection guards, strict CSP, no secrets in code/history/bundle, SHA-pinned CI actions with least-privilege tokens.
- **Accessibility & Visual Design**: Dark, high-contrast laptop-friendly layout; one idea per card; color is never the sole indicator (status always pairs icon + text + color).
- **Code Quality**: Python (`ruff`, `mypy --strict`, `pytest`, pinned lockfile) and TypeScript (`strict: true`, no `any`, ESLint, Prettier, pinned lockfile).

# Technical Design

### Current Implementation
- The repository at `/home/karenop/Documents/practica/jet` currently contains only `AGENTS.md` and a default PyCharm template `main.py` (no git repository, pipeline, contracts, or web app yet).
- Local toolchains verified: Python 3.14.10 (`uv` available) and Node v22.23.4 (`pnpm` and `npm` available).
- The external GRID starter repository (`stl-hackathon-2026-grid-starter`) is referenced via `STL_DATA_DIR` (currently unset in the shell). Phase 1 begins by reading `$STL_DATA_DIR/README.md`, `AGENTS.md`, and `LICENSE.md` before parsing data.

### Key Decisions
1. **Per-Series Feature Matrix Cache (`pipeline/cache/`)**:
   - *Choice*: Stream, validate, normalize, and run the condition/behavior registry per series, then cache the resulting per-series boolean/zone feature matrix keyed by `(file_sha256, pipeline_version, registry_hash)`.
   - *Rationale*: Keeps backtesting and threshold-config analysis near-instant without holding raw match events on disk, while guaranteeing automatic cache invalidation whenever a raw file, pipeline version, or registry module changes.
2. **Manifest + Per-Team Static JSON Export (`contracts/v1/`)**:
   - *Choice*: Export a lightweight `manifest.json` (teams, maps, Cloud9/C9 GC IDs, dataset kind, threshold snapshot, hypotheses count) plus one `teams/<team_id>.json` per team per dataset (`aggregate` and `synthetic`).
   - *Rationale*: Keeps the static site completely serverless while avoiding a single monolithic payload; the browser fetches only the selected team's tells and map evidence.
3. **Pure Domain Core + Adapter Shell**:
   - *Choice*: Keep condition extraction, behavior extraction, Wilson 95% CI, lift calculation, and chronological splitting as pure functions with zero I/O; isolate `.jsonl.zst` streaming, cache I/O, and JSON writing in adapters.
   - *Rationale*: Enables fast unit testing, deterministic byte-identical output, and clean extensibility via the condition/behavior registries without modifying the engine.
4. **Coordinate-Derived Original SVG Maps**:
   - *Choice*: Render map views in `web/` purely from normalized `(x, y)` coordinate polygons/zones and cast/contact markers using original SVG shapes (no Riot assets).
   - *Rationale*: Complies with IP/design rules, scales crisply on dark high-contrast displays, and supports accessible ARIA labels and non-color markers.
5. **Phase-1 Feasibility Gate**:
   - *Choice*: Enforce a hard stop after parsing 20 series, validating against `meta/games.csv`, and backtesting 5 habits.
   - *Rationale*: Prevents building UI over broken parsing assumptions or zero-signal habit definitions; if none hold, we report honestly and refine definitions before Phase 2.

### Proposed Changes
- **Ingest, Validate & Normalize (`pipeline/`)**:
  - Stream `.jsonl.zst` line-by-line via `zstandard` with explicit caps on line byte length (e.g., 1 MiB) and JSON nesting depth (e.g., 32).
  - Track game lifecycle to discard rolled-back games (`series-!started-game`) and apply reverse `!` event semantics before emitting normalized round snapshots joined strictly by IDs (`series_id`, `game_id`, `team_id`, `player_id`, `map_id`).
  - Gracefully record missing rounds, sparse position samples, and missing supplement files as structured quality flags so insufficient data propagates transparently to the UI.
- **Registry & Feature Matrix Cache (`pipeline/registry/`, `pipeline/cache/`)**:
  - Register each condition and behavior as an isolated module implementing a narrow pure-function protocol; compute a deterministic `registry_hash` from registered module IDs and versions.
  - Persist per-series feature matrices as canonical JSON (sorted keys, no `pickle`) inside a validated local cache directory outside the public web bundle.
- **Chronological Detection & Backtest (`pipeline/detect/`, `pipeline/backtest/`)**:
  - Order series by `series_date` (tie-broken by `series_id`) and partition into discovery and held-out sets strictly by series date (never splitting rounds within a series).
  - Load all minimum sample, minimum lift, and split-ratio parameters from `pipeline/config/thresholds.json`.
  - Compute baseline `P(B)`, conditional `P(B|C)`, lift `P(B|C) - P(B)`, Wilson 95% intervals for every `k/n`, total `hypotheses_tested`, and status (`held` if discovery & held-out meet criteria, `broke` if discovery holds but held-out fails, `insufficient data` if sample `< min_n`).
  - Rank tells per `(team_id, map_id, side)` and cap Opponent/Mirror display lists to the top 5 strongest verified tells while preserving full evidence metadata.
- **Static Web App (`web/`)**:
  - Build a React + TypeScript (strict, no `any`) + Vite static application using a dark, high-contrast design system.
  - Fetch `manifest.json` on startup and lazily fetch `teams/<team_id>.json`, validating payloads at the boundary before rendering.
  - Provide a dataset switcher clearly distinguishing **Synthetic Demo** from **Aggregate** data, and render all names via standard React text escaping (never `dangerouslySetInnerHTML`).
- **Security, CI & Docs**:
  - Enforce strict CSP in `web/index.html` and static headers, pin GitHub Actions to full commit SHAs with `permissions: contents: read`, and add automated checks in CI that fail if any raw GRID files, `.jsonl.zst`, or `STL_DATA_DIR` paths appear in tracked files or `web/dist/`.

### Data Models / Contracts
#### Core Python Protocols & Types
```python
@dataclass(frozen=True)
class RoundSnapshot:
    series_id: str
    series_date: str  # ISO-8601 UTC date
    game_id: str
    map_id: str
    round_number: int
    team_id: str
    side: Literal["attack", "defense"]
    data_quality: DataQualityFlags
    # Normalized round state, economy, weapon/operator state, sampled positions, cast events

class ConditionModule(Protocol):
    id: str
    version: str
    label: str
    def evaluate(self, round_snap: RoundSnapshot) -> bool | None: ...

class BehaviorModule(Protocol):
    id: str
    version: str
    label: str
    position_kind: Literal["contact", "plant", "defender_snapshot", "operator_zone", "ability_cast"]
    def evaluate(self, round_snap: RoundSnapshot) -> BehaviorObservation | None: ...

@dataclass(frozen=True)
class MetricEstimate:
    k: int
    n: int
    rate: float | None
    ci_low: float | None
    ci_high: float | None
```

#### Shared JSON Schema Contracts (`contracts/v1/`)
- **`contracts/v1/thresholds.schema.json`** (validates `pipeline/config/thresholds.json`):
  - `schema_version`, `discovery_split_ratio`, `min_discovery_n`, `min_heldout_n`, `min_discovery_lift`, `min_heldout_lift`, `max_tells_per_view` (5), `defender_snapshot_seconds`, `early_utility_window_seconds`.
- **`contracts/v1/manifest.schema.json`** (validates `<out>/manifest.json`):
  - `schema_version`: `"1.0.0"`
  - `pipeline_version`: string
  - `dataset_kind`: `"aggregate" | "synthetic"`
  - `dataset_label`: string
  - `hypotheses_tested`: integer
  - `thresholds`: inline snapshot of `thresholds.json`
  - `mirror_team_ids`: `{ "cloud9": string | null, "cloud9_gc": string | null }`
  - `maps`: `Array<{ map_id, display_name, coordinate_bounds, zones }>`
  - `teams`: `Array<{ team_id, display_name, series_count, maps_played, data_file }>`
- **`contracts/v1/team-tells.schema.json`** (validates `<out>/teams/<team_id>.json`):
  - `schema_version`, `dataset_kind`, `team_id`, `display_name`, `hypotheses_tested`
  - `views`: `Array<{ map_id, side, tells: Array<TellCard> }>`
  - `TellCard`:
    - `tell_id`, `condition_id`, `condition_label`, `behavior_id`, `behavior_label`
    - `position_semantics`: `"cast_position"` | `"contact_or_plant"` | `"player_position"`
    - `status`: `"held" | "broke" | "insufficient_data"`
    - `discovery`: `{ baseline: MetricEstimate, conditional: MetricEstimate, lift: float | null, series_ids: string[] }`
    - `heldout`: `{ baseline: MetricEstimate, conditional: MetricEstimate, lift: float | null, series_ids: string[] }`
    - `evidence_points`: `Array<{ x: number, y: number, split: "discovery" | "heldout", zone_id: string, kind: string }>`

### File Structure
```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── contracts/
│   └── v1/
│       ├── manifest.schema.json
│       ├── team-tells.schema.json
│       └── thresholds.schema.json
├── docs/
│   ├── AI_SHOWCASE.md
│   ├── DEMO_SCRIPT.md
│   ├── METHODOLOGY.md
│   └── SECURITY.md
├── pipeline/
│   ├── config/
│   │   └── thresholds.json
│   ├── ingest/
│   │   ├── stream_zst.py
│   │   └── games_meta.py
│   ├── validate/
│   │   └── event_guard.py
│   ├── normalize/
│   │   ├── rollback.py
│   │   └── rounds.py
│   ├── registry/
│   │   ├── base.py
│   │   ├── conditions/
│   │   └── behaviors/
│   ├── cache/
│   │   └── feature_store.py
│   ├── detect/
│   │   └── stats.py
│   ├── backtest/
│   │   └── engine.py
│   ├── export/
│   │   ├── static_json.py
│   │   └── csv_safe.py
│   ├── synthetic.py
│   └── cli.py
├── web/
│   ├── index.html
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── public/
│   │   └── data/
│   │       └── synthetic/          # Committed synthetic demo only
│   └── src/
│       ├── contracts/              # Strict TS types + runtime guards
│       ├── data/                   # Manifest + Per-Team loader
│       ├── components/             # TellCard, StatusBadge, SvgMapView, DatasetBanner
│       └── screens/                # OpponentScreen, EvidenceScreen, MirrorScreen, MethodScreen
├── tests/
│   ├── unit/
│   ├── contract/
│   └── e2e/
├── pyproject.toml
├── uv.lock
├── LICENSE
└── README.md
```

### Architecture Diagram
```mermaid
graph LR
  subgraph ExternalData [External STL_DATA_DIR]
    RAW[Raw .jsonl.zst]
    META[meta/games.csv]
  end

  subgraph Pipeline [Python Pipeline]
    ING[Ingest and Validate]
    NORM[Normalize and Rollback Filter]
    REG[Condition and Behavior Registry]
    CACHE[Feature Matrix Cache]
    BT[Chronological Backtest]
    EXP[Deterministic Export]
  end

  subgraph Contracts [contracts/v1]
    SCH[JSON Schemas]
  end

  subgraph Web [Static React Vite App]
    MAN[manifest.json]
    TEAM[teams/team_id.json]
    UI[Opponent Evidence Mirror Method]
  end

  RAW --> ING
  META --> ING
  ING --> NORM
  NORM --> REG
  REG --> CACHE
  CACHE --> BT
  BT --> EXP
  SCH -. validates .-> EXP
  EXP --> MAN
  EXP --> TEAM
  SCH -. validates .-> UI
  MAN --> UI
  TEAM --> UI
```

### Risks
- **GRID Starter Repo Overrides**: `STL_DATA_DIR/README.md`, `AGENTS.md`, or `LICENSE.md` may impose field-level rules, naming restrictions, or licensing constraints that alter ingestion or export. *Mitigation*: Reading those files is the mandatory first action of Phase 1 before any data processing.
- **No Habits Hold Out-of-Sample in Phase 1**: Real pro VALORANT teams adapt quickly, so initial condition/behavior definitions may yield zero `held` tells. *Mitigation*: Phase 1 explicitly stops after 20 series to report results honestly and refine condition/behavior granularity before investing in UI.
- **Sparse Position Sampling & Missing Supplements**: Some series may lack position ticks or supplement files, skewing defender-distribution or early-utility behaviors. *Mitigation*: Track per-round `DataQualityFlags`, exclude unobservable rounds from denominators (never silently count as misses), and surface `insufficient data` transparently.
- **Rollback & `!` Event Semantics**: Misinterpreting `series-!started-game` or reversed `!` events can corrupt round counts and scores. *Mitigation*: Reconcile every parsed game's round count and score against `meta/games.csv` in Phase 1 and codify regression fixtures.
- **Accidental Data Leak**: Raw or derived GRID data could accidentally be copied into `web/public/` or committed to git. *Mitigation*: Keep `STL_DATA_DIR` strictly external, gitignore local cache and raw aggregate staging dirs, and enforce a CI data-leak check on every push.

# Testing

### Validation Approach
Every phase is verified automatically via `pytest` (Python), `vitest` / Playwright (Web), JSON Schema validation (`jsonschema` / Ajv), strict static analysis (`ruff`, `mypy --strict`, `eslint`, `tsc --noEmit`), and security/data-leak checks before advancing to the next phase gate.

### Key Scenarios
1. **Phase 1 Reconciliation**: Streaming 20 real `.jsonl.zst` series from `$STL_DATA_DIR` matches round counts and final scores in `meta/games.csv` (with any known upstream anomalies explicitly logged).
2. **Chronological Split Integrity**: Discovery and held-out sets never share a `series_id`, and `max(discovery.series_date) <= min(heldout.series_date)` for every team.
3. **Statistical Accuracy**: Lift (`P(B|C) - P(B)`), Wilson 95% intervals (`[ci_low, ci_high]` bounded in `[0, 1]`), `hypotheses_tested`, and `held` / `broke` / `insufficient data` labels match hand-calculated reference fixtures.
4. **Determinism & Cache Correctness**: Running the pipeline twice on identical inputs produces byte-identical `manifest.json` and `teams/<team_id>.json`; modifying a condition/behavior module changes `registry_hash` and refreshes affected cache entries.
5. **Contract Round-Trip**: All exported aggregate and synthetic JSON files validate cleanly against `contracts/v1/*.schema.json` and load cleanly in the React app's runtime validator.
6. **Coach Web Flows**:
   - **Opponent**: Selecting team, map, and side shows at most 5 Tell cards sorted strongest-first with `k/n`, Wilson CI, and icon+text status.
   - **Evidence**: Clicking a Tell renders the coordinate SVG map (with explicit cast-position wording for utility), baseline vs. conditional stats, held-out results, and source series IDs.
   - **Mirror**: Switching to Mirror shows Cloud9 and Cloud9 GC tells using the same card/evidence components.
   - **Method**: Plain-English definitions and limitations render clearly without jargon.

### Edge Cases
- **Rolled-Back Games & `!` Events**: Series containing `series-!started-game` or reversed `!` events discard rolled-back state and do not double-count rounds.
- **Malformed / Hostile Inputs**: Oversized JSONL lines (>1 MiB), deeply nested JSON (>32 levels), unknown event shapes, and path-traversal attempts (`../`) are rejected cleanly without crashing or reading outside allowed roots.
- **Low Sample & Missing Data**: Teams/maps with `< min_n` opportunities, missing rounds, or missing position supplements render `insufficient data` rather than `NaN`, division-by-zero, or misleading 0%/100% rates.
- **Escaping & Injection**: Team/player names containing HTML/script characters (`<script>`) render as plain text; CSV export cells starting with `=`, `+`, `-`, `@` are neutralized against formula injection.
- **Zero-Tells View**: Selecting a `(team, map, side)` with no held tells displays a clear empty state rather than broken layout.

### Test Changes
- `tests/unit/test_ingest_rollback.py`: Streaming `.jsonl.zst` limits, rollback filtering, `!` event reversal, `meta/games.csv` reconciliation.
- `tests/unit/test_registry_and_cache.py`: Condition/behavior pure functions, `registry_hash` invalidation, Feature Matrix Cache hit/miss behavior.
- `tests/unit/test_backtest_stats.py`: Chronological splitting, Wilson 95% CI math, lift calculation, status classification, determinism.
- `tests/unit/test_security_guards.py`: Line-size cap, nesting-depth cap, path-containment validation, CSV formula-injection neutralization.
- `tests/contract/test_schemas.py`: Validate synthetic exports, threshold config, and manifest/per-team payloads against `contracts/v1/*.schema.json`.
- `tests/e2e/test_web_flows.spec.ts`: End-to-end Playwright checks for Opponent, Evidence, Mirror, Method, dataset label visibility, and CSP/console-error cleanliness against the synthetic dataset.

# Delivery Steps

### ✓ Step 1: Phase 1: Feasibility spike on 20 GRID series
External GRID rules are verified and a 20-series feasibility report confirms whether any of 5 initial conditional habits hold out-of-sample before full pipeline or UI work begins.

- Read `README.md`, `AGENTS.md`, and `LICENSE.md` in `$STL_DATA_DIR` (`stl-hackathon-2026-grid-starter`) and record any overrides to `AGENTS.md`.
- Bootstrap Python tooling (`pyproject.toml`, `uv.lock`, `ruff`, `mypy --strict`, `pytest`) and create a streaming `.jsonl.zst` reader with line-size/depth caps, rolled-back game filtering (`series-!started-game`), and `!` event reversal.
- Parse 20 series from `$STL_DATA_DIR` and cross-check round counts and final scores against `meta/games.csv`, logging discrepancies, missing rounds, and position-sampling coverage.
- Run 5 initial `(condition, behavior)` pairs across a chronological series-date discovery/held-out split using `pipeline/config/thresholds.json`, outputting `k/n`, Wilson 95% CIs, lift, hypotheses tested, and `held`/`broke`/`insufficient data` status.
- Write the feasibility findings and initial entries to `docs/AI_SHOWCASE.md` and pause for explicit approval before Phase 2 (proposing condition/behavior refinements if none hold).

### ✓ Step 2: Phase 2: Pipeline foundation, contracts, and feature cache
Versioned JSON Schemas, deterministic streaming ingestion, normalization, feature-matrix caching, and a synthetic dataset generator pass unit and contract tests.

- Define versioned JSON Schemas in `contracts/v1/` (`manifest.schema.json`, `team-tells.schema.json`, `thresholds.schema.json`) and shared contract-validation tests.
- Implement pure-function adapters and domain modules under `pipeline/ingest/`, `pipeline/validate/`, and `pipeline/normalize/` joining strictly on IDs and handling missing supplements and low position sampling.
- Build the condition and behavior plugin registries (`pipeline/registry/`) and per-series Feature Matrix Cache keyed by `(file_sha256, pipeline_version, registry_hash)` with strict path-containment checks.
- Implement a clearly labeled synthetic demo dataset generator (`pipeline/synthetic.py`) producing schema-valid fixtures without touching `STL_DATA_DIR`.
- Add unit, determinism (byte-identical re-run), and malformed-input security tests under `tests/unit/` and `tests/contract/`.

### ✓ Step 3: Phase 3: Detection registry, chronological backtest, and static export
All core conditions and behaviors run through the chronological backtest engine and export deterministic Manifest + Per-Team JSON artifacts.

- Implement the full condition registry modules (`prev_round_outcome`, `economy_bucket`, `score_state`, `pistol_aftermath`, `operator_state`) and behavior registry modules (`first_contact_or_plant_site`, `defender_distribution_at_t`, `operator_position_zone`, `early_utility_zone_timing` labeled explicitly as cast position).
- Implement pure-function chronological series-date splitting, lift calculation (`P(behavior|condition) - P(behavior)`), Wilson 95% confidence intervals, `held`/`broke`/`insufficient data` classification, and `hypotheses_tested` accounting in `pipeline/detect/` and `pipeline/backtest/`.
- Implement the deterministic `pipeline/export/` writer producing `manifest.json` and `teams/<team_id>.json` for both aggregate and synthetic datasets, plus formula-safe CSV export helpers if enabled.
- Add backtest correctness tests (no round-level leakage, Wilson CI math, threshold config loading, deterministic byte-identical output) under `tests/unit/` and `tests/contract/`.

### ✓ Step 4: Phase 4: Static React web app (Opponent, Evidence, Mirror, Method)
The static React + TypeScript + Vite web app renders all four coach screens from contract-validated Manifest and Per-Team JSON with zero backend dependencies.

- Scaffold `web/` with React, strict TypeScript (`no any`), Vite, ESLint, Prettier, pinned lockfile, strict CSP meta/headers, and generated or hand-verified types matching `contracts/v1/`.
- Implement the static data loader fetching `manifest.json` and on-demand `teams/<team_id>.json` with runtime schema/shape validation, escaped rendering (no `dangerouslySetInnerHTML`), and clear synthetic vs. aggregate dataset banners.
- Build the four screens with a dark, high-contrast, accessible UI (color never the only signal): **Opponent** (team/map/side picker, <=5 Tell cards strongest first), **Evidence** (original coordinate-derived SVG map view with explicit cast-position labels, `k/n`, Wilson 95% CI, baseline, held-out result, source series IDs), **Mirror** (Cloud9 and Cloud9 GC view), and **Method** (plain-English definitions and limitations).
- Add frontend unit and end-to-end tests under `tests/e2e/` covering all four screens, empty/insufficient-data states, and dataset switching.

### ✓ Step 5: Phase 5: Security review, CI hardening, accessibility, and docs
CI enforces lint, strict types, tests, data-leak prevention, secret scanning, and dependency audits, while security, accessibility, and methodology docs are complete.

- Configure `.github/workflows/ci.yml` with least-privilege permissions and commit-SHA-pinned actions running Python (`ruff`, `mypy --strict`, `pytest`), Web (`eslint`, `tsc --noEmit`, build, tests), data-leak checks (blocking raw GRID files or unapproved data paths), secret scanning, and dependency audits (`pip-audit`/`uv` + `pnpm audit`).
- Perform a security review verifying line/depth caps, path traversal defenses, absence of `eval`/`pickle`/`shell=True`/`dangerouslySetInnerHTML`, CSP enforcement, zero third-party scripts/cookies/analytics, and CSV formula-injection guards.
- Verify keyboard navigation, ARIA roles, contrast ratios, and non-color status indicators across all four screens.
- Write `docs/METHODOLOGY.md`, `docs/SECURITY.md` (threat model and residual risks), and update `docs/AI_SHOWCASE.md`.

### ✓ Step 6: Phase 6: Hackathon submission package and final verification
The repository is submission-ready with an English README, open-source license scoped to our code only, clean public build, and a sub-3-minute demo script.

- Write `README.md` in English covering TELL's purpose, architecture, local pipeline execution with `STL_DATA_DIR`, static build instructions, and explicit synthetic-vs-aggregate data notices.
- Add an open-source `LICENSE` clearly scoped to our original code only (excluding external GRID data and respecting `STL_DATA_DIR/LICENSE.md`).
- Write a concise under-3-minute demo script (`docs/DEMO_SCRIPT.md`) walking through Opponent, Evidence, Mirror (Cloud9 / Cloud9 GC), and Method.
- Run the full CI verification suite locally, confirm zero raw/derived GRID data in git history or the public web bundle, and finalize `docs/AI_SHOWCASE.md`.
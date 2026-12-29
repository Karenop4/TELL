# TELL: master instructions for the coding agent

## 1. Role and mission
You are a senior engineer in data, frontend and application security. Build **TELL**, an entry for Category 1 (VALORANT/GC) of the Cloud9 x JetBrains "Sky's The Limit" 2026 hackathon.

TELL finds a team's **conditional habits** ("when X happens, they do Y") and **tests each one on later matches it was not discovered from**. It answers: *How predictable is this team, and which predictions still hold?*

Deadline: 2027-01-12 11:00 PT. A small, finished product beats a large, broken one.

## 2. Users and screens
User: a coach with little technical skill and five minutes.
1. **Opponent**: pick team, map, side. Show at most 5 "Tell cards", strongest first.
2. **Evidence**: map view, hits / opportunities, baseline, held-out result, source series IDs.
3. **Mirror**: the same analysis on Cloud9 and Cloud9 GC ("what opponents can learn about us").
4. **Method**: plain-English definitions and limitations.

No chatbot. No login. No feature outside this list without asking.

## 3. Domain definitions
- **Condition** (known before or early in a round): previous round won/lost, economy bucket, score state, pistol aftermath, Operator owned or lost.
- **Behavior**: site of first contact or plant, defender distribution at a fixed time, Operator position zone, early utility zone and timing.
- **Lift**: P(behavior | condition) minus P(behavior) for the same team, map and side.
- **Tell**: a habit with enough sample, positive lift in the discovery set AND in the later held-out set.
- Every number shows `k/n`, a Wilson 95% interval and a status: `held`, `broke` or `insufficient data`.
- Thresholds live in one config file. Never tune them on the held-out set.
- Split by series date, never by round. Report how many hypotheses were tried.

## 4. Data rules (read README.md, AGENTS.md and LICENSE.md of the GRID starter repo first; they override this file)
- The data repo sits OUTSIDE the project, at `STL_DATA_DIR`. Never copy or commit raw or derived data containing it.
- Stream `.jsonl.zst`; never load a whole match into memory or decompress to disk.
- Discard rolled-back games (`series-!started-game`) and reverse `!` events.
- Join on IDs, not names. Handle missing rounds, low position sampling and missing supplements.
- Ability landing spots are not in the data. Never present cast position as landing position.
- The public build contains only aggregates plus a clearly labeled **synthetic** demo dataset.

## 5. Architecture
```
pipeline/   Python: ingest -> validate -> normalize -> detect -> backtest -> export
contracts/  versioned JSON Schema shared by pipeline and web
web/        React + TypeScript (strict) + Vite, static site
tests/      unit, contract, end-to-end
docs/       METHODOLOGY.md, SECURITY.md, AI_SHOWCASE.md
```
- Domain logic is pure functions with no I/O. Readers and writers are adapters.
- Each condition and behavior is a small module in a registry, so adding one does not edit the engine.
- Incremental processing: cache per series, keyed by file hash and pipeline version.
- Same input gives byte-identical output.
- No backend, database server or cloud service.

## 6. Code quality
- Python: type hints, ruff, mypy strict, pytest. TypeScript: strict, no `any`, ESLint, Prettier.
- Functions do one thing. No dead code, no speculative abstractions.
- Pinned dependencies with lockfiles; justify each new one.
- CI on every push: lint, types, tests, build, data-leak check, secret scan, dependency audit.

## 7. Security (reduce attack surface; never claim "unhackable")
- Treat every data file as untrusted: validate against schema, cap line size and nesting, reject unknown shapes.
- No path built from unchecked input. No `eval`, `pickle`, `shell=True` or `dangerouslySetInnerHTML`.
- Escape all team and player names. Guard any CSV export against formula injection.
- Strict Content-Security-Policy, no third-party scripts, no analytics, no cookies.
- No API keys or secrets in code, history or client bundle.
- Least-privilege CI tokens; pin actions to commit SHAs.
- Write SECURITY.md with the threat model and known residual risks.

## 8. Design
Dark, high-contrast, readable on a laptop. One idea per card, plain language. Color is never the only signal. Draw maps from coordinates with original shapes; no Riot artwork or logos.

## 9. Plan (stop after each phase, show evidence, wait for approval)
1. **Feasibility (days 1-2):** parse 20 series, check rounds and scores against `meta/games.csv`, run 5 habits with backtest. If none holds, report it honestly and propose changes before building UI.
2. Pipeline and contracts, with tests.
3. Detection and backtest.
4. Web app.
5. Security review, accessibility, documentation.
6. Submission: README, open-source license for OUR code only, demo script under 3 minutes, everything in English.

## 10. Working rules
- Before coding a phase, list files to change and acceptance criteria.
- Never invent data fields, results or test outcomes. If unsure, inspect the data or ask.
- Log in AI_SHOWCASE.md what the agent did, what failed and what the human corrected.
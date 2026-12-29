# TELL Security & Threat Model

TELL is designed to minimize attack surface through a strictly static architecture (no backend, no database, no login, no cookies, no third-party scripts). We reduce risk systematically and **never claim the system is unhackable**.

## 1. Threat Model

| Asset / Boundary | Threat | Mitigation Implemented |
|---|---|---|
| External `.jsonl.zst` GRID feeds (`STL_DATA_DIR`) | Maliciously crafted oversized JSONL lines causing memory exhaustion (DoS) | Streaming line-by-line reader (`pipeline/ingest/stream_zst.py`) with hard 8 MiB line cap (`DEFAULT_MAX_LINE_BYTES`) without decompressing to disk. |
| External JSONL payloads | Deeply nested JSON causing recursion-limit crash (`RecursionError`) | Iterative depth validator (`check_json_depth`, max depth 32) in `pipeline/validate/event_guard.py`. |
| File paths from CLI, CSV indexes, Vite dev bridge, or manifest `data_file` | Path traversal (`../`) reading or writing outside intended roots | Strict `resolve_within_root()` containment in Python (`event_guard.py`, `feature_store.py`, `static_json.py`), strict regex `^(manifest\.json\|teams\/[A-Za-z0-9_-]+\.json)$` in `web/vite.config.ts`, and `^teams/[A-Za-z0-9_-]+\.json$` in `web/src/contracts/types.ts`. |
| Serialized caches | Arbitrary code execution via unsafe deserialization | Zero `pickle`, `eval`, or `shell=True`. `FeatureMatrixCache` stores canonical sorted-key JSON only. |
| Team / player names rendered in browser | Stored/reflected XSS via untrusted broadcast team names | Standard React text escaping everywhere; zero `dangerouslySetInnerHTML`; strict Content-Security-Policy in `web/index.html` (`default-src 'none'; script-src 'self'; object-src 'none'`). |
| Optional CSV exports | Spreadsheet formula injection (`=`, `+`, `-`, `@`) | `neutralize_csv_cell()` in `pipeline/export/csv_safe.py` prefixes formula triggers with `'`. |
| Licensed GRID data & metadata CSVs | Accidental redistribution via git commit or static web bundle | Data repo kept outside project (`STL_DATA_DIR`); `.gitignore` excludes `stl-hackathon-2026-grid-starter/`, `*.zst`, `*.jsonl`, `*.csv`, `meta/`, `val/`, `lol/`, `val-ability-supplements/`, `.tell_cache/`, `data/`, and `web/public/data/aggregate/`; `scripts/check_data_leak.py`, CI, and GitHub Pages deploy all fail if prohibited files appear in git or `web/dist/`. |
| Local dev aggregate preview | Accidentally bundling local `data/aggregate/` into production `web/dist/` | `localAggregateBridgePlugin()` in `web/vite.config.ts` serves `../data/aggregate` only in dev/preview middleware without ever writing to `web/public/` or `web/dist/`. |
| CI/CD & Pages supply chain | Compromised action tag or over-privileged `GITHUB_TOKEN` | `.github/workflows/ci.yml` uses `permissions: contents: read`; `.github/workflows/deploy.yml` scopes Pages permissions strictly; every GitHub Action is pinned to a full commit SHA; lockfiles (`uv.lock`, `web/pnpm-lock.yaml`) are frozen. |

## 2. Known Residual Risks

1. **CSP via `<meta>` tag lacks `frame-ancestors` enforcement**: Browsers ignore `frame-ancestors` in `<meta http-equiv="Content-Security-Policy">`. Deployments on static hosts (GitHub Pages, Cloudflare Pages, Netlify) should also set HTTP response headers (`Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`) at the CDN/host layer where supported.
2. **Local machine access to `STL_DATA_DIR`**: Pipeline runs occur on the operator's machine with local read access to GRID data. Operators must keep `stl-hackathon-2026-grid-starter` outside the repository and ensure local aggregate exports remain ignored unless explicitly permitted under `stl-hackathon-2026-grid-starter/LICENSE.md`.
3. **Transitive dev-dependency vulnerabilities**: Dev tooling (`vite`, `vitest`, `eslint`, `jsdom`) has a larger dependency tree than the production runtime (which depends only on `react` and `react-dom`). CI runs `pnpm audit --audit-level=high` and pins lockfiles, but zero-day vulnerabilities in build tools remain a residual risk.
4. **Statistical misinterpretation**: Multiple hypothesis testing across many `(team, map, side, condition, behavior)` combinations can still produce false positives by chance. TELL mitigates—but cannot eliminate—this via chronological series-date holding out, Wilson 95% intervals, and explicit `hypotheses_tested` reporting.

# TELL Methodology

TELL detects a VALORANT team's **conditional habits** ("when condition X occurs, the team performs behavior Y"), ranks candidates strictly by earlier **Discovery** data, tests them out-of-sample with a **within-series permutation test + Benjamini-Hochberg FDR correction**, and audits surviving habits once on a **final untouched chronological lockbox**.

## 1. Core Definitions

- **Condition** (known before or at the start of live play):
  - Previous round outcome (`prev_round_won`, `prev_round_lost`)
  - Economy bucket from `round-ended-freezetime` `loadoutValue` (`economy_low_buy < 15,000`, `economy_full_buy >= 18,000`)
  - Score state (`score_trailing`, `score_leading`)
  - Pistol aftermath (`pistol_won_aftermath`, `pistol_lost_aftermath` on rounds 2 and 14)
  - Operator state (`operator_owned`, `operator_lost_prev`)
- **Behavior** (observed during the round):
  - First contact or bomb plant half (`first_contact_or_plant_{west,east,north,south}`)
  - Defender distribution at `t = 15s` (`defender_heavy_{west,east,north,south}_t15`)
  - Operator anchor half (`operator_zone_{west,east}`)
  - Early utility cast zone and timing (`early_utility_cast_{west,east}`, `early_utility_ultra_fast_cast`) — **always cast position, never landing position**
- **Lift**:
  $$\text{Lift} = P(\text{behavior} \mid \text{condition}) - P(\text{behavior})$$
  Always computed within the same `(team_id, map_id, side)`.

## 2. Three-Way Chronological Series-Date Split (Zero Round Leakage)

For every `(team_id, map_id, side)`:
1. Unique series are sorted chronologically by `(scheduled_start, series_id)`.
2. When at least 3 series exist, series are partitioned strictly by date into three disjoint sets:
   - **Discovery** (`50%`, earliest series): used exclusively to discover and **rank** the top 5 candidate habits.
   - **Held-out** (`30%`, middle series): used to validate Discovery-screened candidates via within-series permutation testing and Benjamini-Hochberg FDR control.
   - **Final Untouched Lockbox** (`20%`, strictly most recent series): never used for discovery, ranking, threshold selection, or FDR classification—evaluated once as an out-of-time reality check.
3. Rounds from the same series never cross any split boundary.
4. **Discovery-only ranking**: Top-5 Tell cards per `(team, map, side)` are ordered strictly by Discovery sample sufficiency and descending Discovery lift—**never** by Held-out lift or `held` status—preventing selection bias from inflating displayed validation numbers.

## 3. Permutation Test, Benjamini-Hochberg FDR & Fixed Thresholds

- Every baseline and conditional rate shows exact `k/n` counts and a **Wilson 95% confidence interval** bounded in `[0, 1]`.
- **Within-series permutation test**: For every Discovery-screened hypothesis (`discovery_n >= 8`, `discovery_lift >= +8 pp`) that also meets `heldout_n >= 5`, TELL runs `500` deterministic seeded permutations on Held-out by **shuffling condition labels strictly within each series** (preserving per-series condition counts and baseline rates) to compute a one-sided permutation `p_value`.
- **Multiple-testing control (Benjamini-Hochberg FDR)**: Across all Discovery-screened testable hypotheses, TELL adjusts permutation p-values using step-up Benjamini-Hochberg to produce `q_value` and requires `q_value <= 0.10` for `status = "held"`.
- **Null-data verification**: Unit test `test_null_random_data_yields_almost_no_held_tells` confirms that pure independent random data produces near-zero false-positive `held` tells (compared to 5–10% without permutation + FDR).
- All thresholds live in one config file ([`pipeline/config/thresholds.json`](../pipeline/config/thresholds.json)) validated by `contracts/v1/thresholds.schema.json` and are **never tuned on held-out or lockbox series**:
  - `discovery_split_ratio = 0.5`, `heldout_split_ratio = 0.3`, `lockbox_split_ratio = 0.2`
  - `min_discovery_n = 8`, `min_heldout_n = 5`
  - `min_discovery_lift = 0.08`, `min_heldout_lift = 0.03`
  - `permutation_count = 500`, `max_fdr_q = 0.10`, `max_tells_per_view = 5`

## 4. Full-Corpus Real-Data Results (All 857 VALORANT Series)

Running `pipeline.cli aggregate` locally over **all 857 VALORANT series** in `STL_DATA_DIR` (**160 teams, 13 maps, 196,920 hypotheses tested**):

| Outcome (Top-5 Discovery-Ranked Views) | Count | Share of Powered Cards | Meaning |
|---|---:|---:|---|
| **`held`** | **127** | **2.5%** | Passed Discovery + Held-out lift **and** within-series permutation BH-FDR (`q <= 0.10`) |
| **`broke`** | **5,017** | **97.5%** | Met sample size, but failed out-of-sample lift or permutation BH-FDR (noise filtered out) |
| **`insufficient_data`** | **5,796** | — | Below `min_discovery_n` or `min_heldout_n` |

- **Main coaching takeaway**: Under strict statistical control, **97.5% of powered top-5 discovery habits fail to survive out-of-sample permutation + FDR testing**. TELL's biggest value is stopping coaches from over-prepping against noise while isolating the small set of durable habits.
- **Breakdown of the 127 `held` Tells**:
  - **Early utility cast timing & zone (`cast_position`)**: **68** (`40` ultra-fast `< 5s` casts, `17` West-half casts, `11` East-half casts)
  - **Defender distribution at `t = 15s`**: **31**
  - **First contact / plant half**: **26**
  - **Operator anchor zone (`operator_zone_{west,east}`)**: **2** (and **9** `held` Tells total involving an Operator condition or behavior, e.g. defender weight or fast utility when holding/losing an Operator—Operator-specific habits remain rare because Operator rounds per team/map are sparse).
- **Mirror findings (Cloud9 & Cloud9 GC)**:
  - **Cloud9 (VCT Americas)**: **1 `held` Tell** — Bind Defense when leading in score → 2+ abilities cast in first 5s (`cast_position`: Discovery `8/10, +13.3 pp`; Held-out `10/11, +7.6 pp`; `p = 0.002`, `q = 0.037`).
  - **Cloud9 GC**: **2 `held` Tells** on Lotus Defense that also stayed positive in the untouched Lockbox:
    - Full buy (`>= 18,000`) → 3+ defenders in East half at `t = 15s` (Discovery `15/15, +28.6 pp`; Held-out `18/21, +14.7 pp`; `q = 0.037`; Lockbox `7/10, +3.3 pp`).
    - Low buy (`< 15,000`) → 3+ defenders in West half at `t = 15s` (Discovery `8/12, +38.1 pp`; Held-out `6/9, +37.6 pp`; `q = 0.068`; Lockbox `1/2, +16.7 pp`).
- **Final Untouched Lockbox Audit (run once)**:
  - Of the `93` `held` Tells with `n >= 1` opportunities in the most recent 20% Lockbox series, **`44/93 (47.3%)` remained positive with mean lift `+1.62 pp`** (vs. `43.8%` and `+0.76 pp` for `broke` Tells), including **18 non-low-buy `held` Tells** with `n >= 5` and Lockbox lift `> +5 pp`. Pro VALORANT teams adapt rapidly across patches and events, so even genuine habits decay over time—which is why TELL always shows recency, counts, intervals, and lockbox performance transparently.

## 5. Known Limitations & Honest Caveats

- **Ability cast position is not landing position**: Neither GRID nor `val-ability-supplements` provides ability landing coordinates. TELL explicitly marks utility tells with `position_semantics: "cast_position"` and displays a warning on cards and maps.
- **Economy confounding**: Low-buy (`< 15,000`) utility habits can partly reflect having fewer abilities purchased rather than purely tactical intent; coaches should weigh economy-conditioned habits alongside full-buy and score/round-outcome habits.
- **Sector geometry vs. site callouts**: Current behaviors split normalized `[0, 1] x [0, 1]` coordinates into directional halves (`West`/`East`, `North`/`South`) rendered over map-aware schematic zones rather than clustering custom A/B/C bomb-site polygons—a deliberate simplicity trade-off noted for future iteration.
- **Rolled-back games, `!` reversals, and 1 Hz movement**: Abandoned maps (`series-!started-game`), reversed `!` events, multi-session feeds, `valid: false` sessions, aborted rounds without a winner, and 1 Hz VCT Americas movement feeds are handled deterministically and recorded in `DataQualityFlags`.

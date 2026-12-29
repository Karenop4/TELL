# TELL Methodology

TELL detects a VALORANT team's **conditional habits** ("when condition X occurs, the team performs behavior Y") and validates every candidate habit **out-of-sample on chronologically later matches** that were never used for discovery.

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

## 2. Chronological Series-Date Splitting (No Round Leakage)

For every `(team_id, map_id, side)`:
1. Unique series are sorted chronologically by `(scheduled_start, series_id)`.
2. The earliest `floor(N * discovery_split_ratio)` series form the **Discovery** split (default `60%`, minimum 1 series).
3. All remaining later series form the **Held-out** split (minimum 1 series; if fewer than 2 series exist, held-out is empty and the habit is labeled `insufficient_data`).
4. Rounds from the same series never cross the discovery/held-out boundary.

## 3. Uncertainty & Fixed Thresholds

- Every baseline and conditional proportion is reported with exact `k/n` counts and a **Wilson 95% confidence interval** bounded in `[0, 1]`.
- All thresholds live in one single file (`pipeline/config/thresholds.json`) validated by `contracts/v1/thresholds.schema.json`, and are **never tuned on the held-out set**:
  - `min_discovery_n = 8`, `min_heldout_n = 5`
  - `min_discovery_lift = 0.08` (+8 percentage points), `min_heldout_lift = 0.03` (+3 percentage points)
  - `max_tells_per_view = 5`
- Status classification:
  - **`held`**: both discovery and held-out meet minimum sample and lift thresholds.
  - **`broke`**: both splits meet minimum sample size, but lift failed to meet thresholds in discovery or held-out.
  - **`insufficient_data`**: discovery or held-out sample size is below minimum threshold.
- **Multiple testing transparency**: TELL always counts and displays total `hypotheses_tested` in both `manifest.json` and per-team files.

## 4. Real-Data Chronological Validation Summary (Local 80-Series Run)

To verify that TELL separates genuine recurring habits from noise without tuning thresholds on held-out matches, we ran the production pipeline locally against **80 chronological VALORANT series** from `STL_DATA_DIR` (48 teams, 9 maps, **36,360 hypotheses tested**):

| Outcome (Top-5 Views) | Count | Meaning |
|---|---:|---|
| **`held`** | **94** | Positive lift above fixed thresholds in both earlier discovery series and later held-out series |
| **`broke`** | **611** | Sufficient sample size, but failed to hold out-of-sample (flagged instead of fooling a coach) |
| **`insufficient_data`** | **1,315** | Below `min_discovery_n` or `min_heldout_n` (transparently marked rather than overstating precision) |

- **Breakdown of the 94 `held` Tells by behavior family**:
  - **Early utility cast zone & < 5s bursts (`cast_position`)**: **46** (`19` ultra-fast `< 5s` bursts, `16` East-half casts, `11` West-half casts)
  - **Defender distribution at `t = 15s` (`player_position`)**: **26** (unlocked after Phase 2 replaced full-state-only polling with partial-event defender tracking)
  - **First contact / bomb plant half (`contact_or_plant`)**: **22**
  - **Operator anchor zone**: **0** in this 80-series slice—because Operator-buy rounds per team/map/side are sparse and rightly fall into `insufficient_data` until larger multi-split samples are ingested.
- **Mirror validation (Cloud9)**: **6 `held` Tells** surfaced on Cloud9 across Abyss, Fracture, and Lotus.
- **Performance & determinism**: Streaming 80 compressed `.jsonl.zst` series populated `.tell_cache` in ~3m 22s; re-running the identical 80-series backtest hit **80/80 Feature Matrix Cache entries** and completed in **0.94 seconds** with byte-identical output.

## 5. Data Hygiene & Known Limitations

- **Ability cast vs. landing position**: Neither GRID nor `val-ability-supplements` provides ability landing coordinates. TELL explicitly marks utility tells with `position_semantics: "cast_position"` and displays a warning on cards and maps.
- **Rolled-back games and `!` reversals**: Abandoned maps (`series-!started-game`), reversed `!` events (`team-!won-round`, `player-!completed-plantBomb`), multi-session feeds (`grid-started-feed`), invalid sessions (`valid: false`), and aborted rounds without a winner are handled deterministically.
- **Low-rate movement feeds**: VCT Americas 2025 feeds sample movement at 1 Hz instead of 5 Hz; TELL detects this automatically in `DataQualityFlags`.
- **Coordinate zones**: Map views are drawn from original normalized `[0, 1] x [0, 1]` schematic lane geometry (3-lane layouts for 3-site maps like Lotus/Haven; 2-wing + Mid layouts for 2-site maps like Ascent) using GRID `map.bounds` with zero Riot artwork or logos.

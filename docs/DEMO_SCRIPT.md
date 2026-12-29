# TELL — Under-3-Minute Demo Script (~2m 45s)

## 0:00 – 0:25 | The Coaching Problem
- Open the live TELL static web app (GitHub Pages URL or `make start` locally).
- Point out the top banner: clearly labeled **Synthetic Demo Dataset** (or local **Aggregate** run from external `STL_DATA_DIR`) with total **Hypotheses tested** visible at all times.
- State the core question: *"A VALORANT coach has five minutes before a match. How predictable is this opponent, and which predictions actually still hold on later matches?"*

## 0:25 – 1:05 | Screen 1: Opponent Scouting (Utility + Operator + Out-of-Sample Truth)
- Stay on **Opponent**. Select **Apex Vanguard (Synthetic)** → **Lotus** → **Attack**.
- Click **`Lost prev round`** in the **Live Round Check** bar to show a coach's 60-second timeout workflow: TELL immediately filters to the exact Tell that triggers right now (`● Triggers now`) and displays a `LIVE CALL` banner. Reset the filter to show all top cards (capped at **at most 5**).
- Point out a **Held** card (`✓ Held`): exact `k/n`, Wilson 95% confidence interval, baseline vs. conditional rate, and positive lift in **both** earlier discovery series and later held-out series.
- Point out a **Broke** card (`✕ Broke`): *"It looked strong in earlier matches, then broke later—TELL flags it instead of letting a coach game-plan around noise."*
- Switch to **Defense** to showcase an **Operator Tendency** card (`When holding an Operator → Operator player anchors East half`) alongside an **Insufficient data** (`? Insufficient data`) card when sample size is too small.

## 1:05 – 1:50 | Evidence Popup & Coordinate Map
- Click **Inspect Evidence & Map →** on an **Early Utility** Tell card — the Evidence view opens instantly as a modal popup (press `Esc` or Close to return without losing your team/map/filter state).
- Show the original coordinate-derived SVG map (zero Riot artwork, map-specific lane geometry, active-zone point counts, circles `●` for discovery vs. diamonds `◆` for held-out so color is never the sole indicator).
- Highlight the explicit data-integrity disclaimer: **"Ability positions show where the player cast the ability, never where it landed."**
- Point to the **Audit Trail**: separate **Discovery series IDs** and **Held-out series IDs** proving chronological series-date splitting with zero round leakage.

## 1:50 – 2:20 | Screen 3: Mirror (Cloud9 & Cloud9 GC)
- Click the **Mirror** tab.
- Switch between **Cloud9** and **Cloud9 GC** across Lotus and Haven (Attack & Defense).
- Explain: *"The exact same backtest runs on our own teams so Cloud9 coaches immediately see which Operator setups or early utility patterns opponents can scout and punish."*

## 2:20 – 2:45 | Screen 4: Method, Real GRID Validation & JetBrains Workflow
- Click the **Method** tab to show plain-English definitions, single-file fixed thresholds (`pipeline/config/thresholds.json`), and explicit caveats.
- Close: *"Built with PyCharm and JetBrains Junie/Air—one command (`make start`) launches the app, streaming `.jsonl.zst` ingestion handles rollbacks and 1 Hz feeds without decompressing to disk, zero raw GRID data or CSVs ever enter the repo, and SHA-pinned CI enforces tests, types, and data-leak guards on every push."*

# TELL — Under-3-Minute Demo Script (~2m 45s)

> **Recording tip:** Run `make start` locally after running `make real` on all 857 VALORANT series so you demonstrate **real Cloud9 / Cloud9 GC & VCT aggregate findings** (permitted for judge demos under `stl-hackathon-2026-grid-starter/LICENSE.md` §4b) while keeping the public GitHub Pages site strictly on the clearly labeled Synthetic Demo.

## 0:00 – 0:25 | The Coaching Problem & False-Positive Trap
- Open TELL locally (`make start`) on **Aggregate** (showing **196,920 hypotheses tested** across **857 real VALORANT series**).
- State the problem: *"VALORANT coaches have five minutes before a match or sixty seconds in a timeout. Standard stats drown them in noisy habits that don't repeat—in our full 857-series backtest, 97.5% of top discovery habits broke out-of-sample. TELL filters out that noise with permutation tests and Benjamini-Hochberg FDR."*

## 0:25 – 1:10 | Mirror First: Real Cloud9 & Cloud9 GC Findings
- Click **Mirror** → select **Cloud9 GC** → **Lotus** → **Defense**.
- Show the **2 verified `✓ Held` Tells** on top (both surviving within-series permutation BH-FDR `q <= 0.10` **and** staying positive in the untouched final 20% Lockbox):
  - **Full buy (`>= 18,000`)** → 3+ defenders in East half at `t = 15s` (`18/21`, `+14.7 pp`, `BH q=0.037`, Lockbox `7/10`).
  - **Low buy (`< 15,000`)** → 3+ defenders in West half at `t = 15s` (`6/9`, `+37.6 pp`, `BH q=0.068`, Lockbox `1/2`).
- Tap **`Full buy (18k+)`** in the **ROUND STATE** bar to show the instant timeout **LIVE CALL** filter (and point out that inapplicable round states are disabled so a coach cannot misclick).
- Switch to **Cloud9** → **Bind** → **Defense** to show their real verified early-utility habit when leading in score (`10/11`, `+7.6 pp`, `BH q=0.037`).

## 1:10 – 1:50 | Evidence Pop-Up, Cast-Position Honesty & Untouched Lockbox
- Click **Inspect Evidence & Map →** on Cloud9's Bind Defense early-utility Tell.
- Highlight the instant **Evidence pop-up** (no tab switch, `Esc` closes back to your exact filter):
  - Original coordinate SVG map (zero Riot artwork; `●` Discovery vs `◆` Held-out).
  - Explicit warning: **"Ability positions show where the player cast the ability, never where it landed."**
  - **Audit Trail & Permutation Test**: Discovery vs. Held-out series IDs (split strictly by date), permutation `p-value`, `BH-FDR q-value`, and the **Final untouched Lockbox**.

## 1:50 – 2:20 | Opponent Scouting (Utility + Operator) & Quick Glossary
- Click **Opponent** → pick a real VCT/GC opponent with an Operator or Utility Tell (e.g., **Ghost Gaming** → **Haven** → **Defense**, showing `When holding an Operator → 3+ defenders in South half at t=15s`, `BH q=0.037`, Lockbox `8/12`, or **NRG** → **Fracture** → **Attack**).
- Note honestly: *"Operator-specific habits are rare—only 9 survived strict FDR across all 857 series—and TELL flags everything else as `Broke` or `Insufficient data` instead of faking certainty."*
- Briefly tap the floating **`? Glossary`** button bottom-right so judges see how non-technical coaches decode `Held`, `Broke`, `+pp`, `BH q`, and map symbols in seconds.

## 2:20 – 2:45 | Public Synthetic Demo, Method & JetBrains Workflow
- Click **Synthetic Demo** (explaining that the public GitHub Pages URL ships **only** this synthetic demo and auto-hides the Aggregate button, with zero GRID data or CSVs in git).
- Flash **Method** (3-way chronological split, discovery-only ranking, null-simulation proof) and **PyCharm** (`.idea/runConfigurations/`, `.junie/plans/`, `make check`).
- Close: *"Built with PyCharm and JetBrains Junie—honest out-of-sample scouting that protects coaches from noise."*

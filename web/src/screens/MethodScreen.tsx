import type { ThresholdsSnapshot } from "../contracts/types";

interface MethodScreenProps {
  readonly thresholds: ThresholdsSnapshot;
  readonly hypothesesTested: number;
}

export function MethodScreen({ thresholds, hypothesesTested }: MethodScreenProps) {
  return (
    <section className="screen method-screen" aria-label="Method">
      <header className="screen-header">
        <h2>Method &amp; Limitations</h2>
        <p className="screen-subtitle">
          Plain-English definitions of what TELL measures, how it tests predictions out-of-sample,
          and what the data cannot prove.
        </p>
      </header>

      <div className="method-grid">
        <article className="detail-card">
          <h3>Core Definitions</h3>
          <dl className="method-list">
            <div>
              <dt>Condition</dt>
              <dd>
                A round fact known before or at the start of live play: previous round won/lost,
                economy bucket (low buy vs. full buy), score state (leading/trailing), pistol
                aftermath, or Operator owned/lost.
              </dd>
            </div>
            <div>
              <dt>Behavior</dt>
              <dd>
                What the team actually does in the round: first contact or bomb plant zone, defender
                distribution at t={thresholds.defender_snapshot_seconds}s, Operator anchor zone, or
                early utility cast zone/timing within {thresholds.early_utility_window_seconds}s.
              </dd>
            </div>
            <div>
              <dt>Lift</dt>
              <dd>
                <code>P(behavior | condition) − P(behavior)</code>, always measured inside the same
                team, map, and side. Positive lift means the behavior happens more often under the
                condition than in that team&apos;s normal baseline.
              </dd>
            </div>
            <div>
              <dt>Tell</dt>
              <dd>
                A conditional habit with enough rounds in both splits and positive lift in the
                earlier discovery matches <strong>and</strong> in the later held-out matches.
              </dd>
            </div>
          </dl>
        </article>

        <article className="detail-card">
          <h3>Chronological Backtesting &amp; Uncertainty</h3>
          <dl className="method-list">
            <div>
              <dt>Split by Series Date (Never by Round)</dt>
              <dd>
                For every team, map, and side, matches are ordered by series date. The first{" "}
                {Math.round(thresholds.discovery_split_ratio * 100)}% of series form the{" "}
                <strong>Discovery</strong> set and the remaining later series form the{" "}
                <strong>Held-out</strong> set. Rounds from the same series never cross the split.
              </dd>
            </div>
            <div>
              <dt>Wilson 95% Confidence Interval</dt>
              <dd>
                Every rate shows exact <code>k/n</code> counts plus a Wilson 95% interval so small
                samples visibly show wide uncertainty instead of false precision.
              </dd>
            </div>
            <div>
              <dt>Status Labels &amp; Fixed Thresholds</dt>
              <dd>
                <strong>Held</strong>: discovery n ≥ {thresholds.min_discovery_n}, held-out n ≥{" "}
                {thresholds.min_heldout_n}, discovery lift ≥{" "}
                {(thresholds.min_discovery_lift * 100).toFixed(0)} pp, and held-out lift ≥{" "}
                {(thresholds.min_heldout_lift * 100).toFixed(0)} pp. <strong>Broke</strong>: enough
                rounds, but lift failed to hold on later matches. <strong>Insufficient data</strong>
                : too few rounds to judge. Thresholds live in one config file and are never tuned on
                the held-out set.
              </dd>
            </div>
            <div>
              <dt>Multiple Testing Transparency</dt>
              <dd>
                This dataset tested <strong>{hypothesesTested.toLocaleString("en-US")}</strong>{" "}
                candidate hypotheses across teams, maps, and sides. Always read held-out counts and
                Wilson intervals before acting on a single card.
              </dd>
            </div>
          </dl>
        </article>

        <article className="detail-card">
          <h3>Explicit Data Limitations</h3>
          <ul className="limitation-list">
            <li>
              <strong>Ability cast position is not landing position:</strong> GRID and the ability
              supplement record where a player stood when casting an ability, never where a smoke,
              flash, or molly landed. TELL always labels utility evidence as cast position only.
            </li>
            <li>
              <strong>Low-rate movement feeds:</strong> VCT Americas 2025 feeds sample movement at 1
              Hz instead of 5 Hz, making interpolated cast positions less precise.
            </li>
            <li>
              <strong>Rolled-back games and aborted rounds:</strong> Abandoned maps (
              <code>series-!started-game</code>), reversed <code>!</code> events, and aborted rounds
              without a winner are discarded before counting.
            </li>
            <li>
              <strong>Synthetic vs. Aggregate data:</strong> Public builds ship only a clearly
              labeled synthetic demo dataset plus optional aggregate outputs — never raw GRID match
              feeds.
            </li>
          </ul>
        </article>
      </div>
    </section>
  );
}

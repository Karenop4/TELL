import type { MetricEstimate, TellCardData, TellStatus } from "../contracts/types";
import { StatusBadge } from "./StatusBadge";

interface TellCardProps {
  readonly tell: TellCardData;
  readonly rank: number;
  readonly onInspect: (tell: TellCardData) => void;
  readonly triggersNow?: boolean;
}

export function formatPct(value: number | null): string {
  if (value === null) {
    return "n/a";
  }
  return `${(value * 100).toFixed(0)}%`;
}

export function formatLift(value: number | null): string {
  if (value === null) {
    return "n/a";
  }
  const pct = (value * 100).toFixed(1);
  return value >= 0 ? `+${pct} pp` : `${pct} pp`;
}

export function formatWilson(est: MetricEstimate): string {
  if (est.ci_low === null || est.ci_high === null) {
    return "95% CI: n/a";
  }
  return `95% CI: [${(est.ci_low * 100).toFixed(0)}%, ${(est.ci_high * 100).toFixed(0)}%]`;
}

const STATUS_VERDICT: Record<TellStatus, string> = {
  held: "Verified in later matches — actionable",
  broke: "Did not repeat later — ignore for prep",
  insufficient_data: "Too few rounds to trust yet",
};

function barWidth(rate: number | null): string {
  if (rate === null) {
    return "0%";
  }
  const clamped = Math.max(0, Math.min(1, rate));
  return `${Math.round(clamped * 100)}%`;
}

export function TellCard({ tell, rank, onInspect, triggersNow = false }: TellCardProps) {
  const heldLift = tell.heldout.lift;
  const liftTone =
    heldLift === null
      ? "lift-pill--neutral"
      : heldLift > 0
        ? "lift-pill--positive"
        : "lift-pill--negative";

  return (
    <article className={`tell-card tell-card--${tell.status}`}>
      <div className="tell-card__header">
        <div className="tell-card__meta">
          <div className="tell-card__rank-row">
            <span className="tell-rank">TELL #{rank}</span>
            {triggersNow && <span className="trigger-pill">● Triggers now</span>}
          </div>
          <span className="tell-verdict">{STATUS_VERDICT[tell.status]}</span>
        </div>
        <StatusBadge status={tell.status} />
      </div>

      <div className="tell-statement">
        <h3 className="tell-card__title">
          <span className="tell-tag">IF</span>
          <span>{tell.condition_label}</span>
        </h3>
        <p className="tell-card__behavior">
          <span className="tell-tag tell-tag--expect">EXPECT</span>
          <span>{tell.behavior_label}</span>
        </p>
      </div>

      {tell.position_semantics === "cast_position" && (
        <p className="cast-warning">Cast position only — landing locations are not in the data.</p>
      )}

      <div className="coach-proof">
        <div className="coach-proof__top">
          <span className="coach-proof__heading">Recent Held-Out Matches</span>
          <span className={`lift-pill ${liftTone}`}>{formatLift(heldLift)} vs usual</span>
        </div>

        <div className="rate-bars">
          <div className="rate-row">
            <div className="rate-row__labels">
              <span>When this happens</span>
              <strong>
                {formatPct(tell.heldout.conditional.rate)} ({tell.heldout.conditional.k}/
                {tell.heldout.conditional.n})
              </strong>
            </div>
            <div className="rate-track" aria-hidden="true">
              <div
                className="rate-fill rate-fill--cond"
                style={{ width: barWidth(tell.heldout.conditional.rate) }}
              />
            </div>
          </div>

          <div className="rate-row">
            <div className="rate-row__labels">
              <span>Normal baseline</span>
              <span>
                {formatPct(tell.heldout.baseline.rate)} ({tell.heldout.baseline.k}/
                {tell.heldout.baseline.n})
              </span>
            </div>
            <div className="rate-track" aria-hidden="true">
              <div
                className="rate-fill rate-fill--base"
                style={{ width: barWidth(tell.heldout.baseline.rate) }}
              />
            </div>
          </div>
        </div>

        <p className="coach-proof__ci">
          Held-out {formatWilson(tell.heldout.conditional)} · Earlier discovery:{" "}
          <strong>
            {tell.discovery.conditional.k}/{tell.discovery.conditional.n} (
            {formatPct(tell.discovery.conditional.rate)}, {formatLift(tell.discovery.lift)})
          </strong>{" "}
          · {formatWilson(tell.discovery.conditional)}
        </p>
      </div>

      <div className="tell-card__footer">
        <button
          type="button"
          className="btn-primary"
          onClick={() => {
            onInspect(tell);
          }}
        >
          Inspect Evidence &amp; Map →
        </button>
      </div>
    </article>
  );
}

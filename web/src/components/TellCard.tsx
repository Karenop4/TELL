import type { MetricEstimate, TellCardData } from "../contracts/types";
import { StatusBadge } from "./StatusBadge";

interface TellCardProps {
  readonly tell: TellCardData;
  readonly rank: number;
  readonly onInspect: (tell: TellCardData) => void;
}

export function formatPct(value: number | null): string {
  if (value === null) {
    return "n/a";
  }
  return `${(value * 100).toFixed(1)}%`;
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

export function TellCard({ tell, rank, onInspect }: TellCardProps) {
  return (
    <article className="tell-card">
      <div className="tell-card__header">
        <span className="tell-rank">#{rank}</span>
        <StatusBadge status={tell.status} />
      </div>

      <h3 className="tell-card__title">
        <span className="tell-card__when">When:</span> {tell.condition_label}
      </h3>
      <p className="tell-card__behavior">
        <span className="tell-card__then">They do:</span> {tell.behavior_label}
      </p>

      {tell.position_semantics === "cast_position" && (
        <p className="cast-warning">Cast position only — landing locations are not in the data.</p>
      )}

      <div className="tell-metrics-grid">
        <div className="metric-box">
          <span className="metric-box__label">Discovery (earlier series)</span>
          <strong className="metric-box__value">
            {tell.discovery.conditional.k}/{tell.discovery.conditional.n} (
            {formatPct(tell.discovery.conditional.rate)})
          </strong>
          <span className="metric-box__sub">
            Lift {formatLift(tell.discovery.lift)} · Base {formatPct(tell.discovery.baseline.rate)}
          </span>
          <span className="metric-box__ci">{formatWilson(tell.discovery.conditional)}</span>
        </div>

        <div className="metric-box">
          <span className="metric-box__label">Held-out (later series)</span>
          <strong className="metric-box__value">
            {tell.heldout.conditional.k}/{tell.heldout.conditional.n} (
            {formatPct(tell.heldout.conditional.rate)})
          </strong>
          <span className="metric-box__sub">
            Lift {formatLift(tell.heldout.lift)} · Base {formatPct(tell.heldout.baseline.rate)}
          </span>
          <span className="metric-box__ci">{formatWilson(tell.heldout.conditional)}</span>
        </div>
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

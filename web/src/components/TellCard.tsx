import type { MetricEstimate, TellCardData } from "../contracts/types";
import { StatusBadge } from "./StatusBadge";

interface TellCardProps {
  readonly tell: TellCardData;
  readonly rank: number;
  readonly onInspect: (tell: TellCardData) => void;
  readonly triggersNow?: boolean;
  readonly compact?: boolean;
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

function pctNumber(rate: number | null): number {
  if (rate === null) {
    return 0;
  }
  return Math.round(Math.max(0, Math.min(1, rate)) * 100);
}

function categoryBadge(tell: TellCardData): string {
  if (tell.behavior_id.startsWith("operator_") || tell.condition_id.startsWith("operator_")) {
    return "OPERATOR";
  }
  if (tell.position_semantics === "cast_position") {
    return "EARLY UTILITY";
  }
  if (tell.behavior_id.startsWith("defender_")) {
    return "DEFENSE 15S";
  }
  return "SITE HIT";
}

export function TellCard({
  tell,
  rank,
  onInspect,
  triggersNow = false,
  compact = false,
}: TellCardProps) {
  const heldLift = tell.heldout.lift;
  const liftTone =
    heldLift === null
      ? "lift-pill--neutral"
      : heldLift > 0
        ? "lift-pill--positive"
        : "lift-pill--negative";
  const category = categoryBadge(tell);

  if (compact) {
    return (
      <article className={`tell-row tell-row--${tell.status}`}>
        <div className="tell-row__main">
          <div className="tell-row__badges">
            <span className="tell-rank">#{rank}</span>
            <span className="category-tag">{category}</span>
            <StatusBadge status={tell.status} />
            {triggersNow && <span className="trigger-pill">● Triggers now</span>}
          </div>
          <p className="tell-row__text">
            <strong>IF</strong> {tell.condition_label} → <strong>EXPECT</strong>{" "}
            {tell.behavior_label}
          </p>
          <p className="tell-row__stats">
            Held-out:{" "}
            <strong>
              {tell.heldout.conditional.k}/{tell.heldout.conditional.n} (
              {formatPct(tell.heldout.conditional.rate)}, {formatLift(tell.heldout.lift)})
            </strong>{" "}
            · {formatWilson(tell.heldout.conditional)} · Discovery: {tell.discovery.conditional.k}/
            {tell.discovery.conditional.n} ({formatPct(tell.discovery.conditional.rate)},{" "}
            {formatLift(tell.discovery.lift)})
          </p>
          {tell.position_semantics === "cast_position" && (
            <p className="cast-warning cast-warning--inline">
              Cast position only — landing locations are not in the data.
            </p>
          )}
        </div>
        <button
          type="button"
          className="btn-secondary tell-row__cta"
          onClick={() => {
            onInspect(tell);
          }}
        >
          Inspect Evidence →
        </button>
      </article>
    );
  }

  return (
    <article className={`tell-card tell-card--${tell.status}`}>
      <div className="tell-card__header">
        <div className="tell-card__rank-row">
          <span className="tell-rank">#{rank}</span>
          <span className="category-tag">{category}</span>
          {triggersNow && <span className="trigger-pill">● Triggers now</span>}
        </div>
        <StatusBadge status={tell.status} />
      </div>

      <div className="tell-statement">
        <p className="tell-card__title">
          <span className="tell-tag">IF</span>
          <span>{tell.condition_label}</span>
        </p>
        <h3 className="tell-card__behavior">
          <span className="tell-tag tell-tag--expect">CALL</span>
          <span>{tell.behavior_label}</span>
        </h3>
      </div>

      {tell.position_semantics === "cast_position" && (
        <p className="cast-warning">Cast position only — landing locations are not in the data.</p>
      )}

      <div className="coach-proof">
        <div className="coach-proof__hero">
          <div className="hero-stat">
            <strong className="hero-stat__pct">{formatPct(tell.heldout.conditional.rate)}</strong>
            <span className="hero-stat__ratio">
              ({tell.heldout.conditional.k}/{tell.heldout.conditional.n} recent rounds)
            </span>
          </div>
          <span className={`lift-pill ${liftTone}`}>{formatLift(heldLift)} vs usual</span>
        </div>

        <div className="rate-bars">
          <div className="rate-row">
            <div className="rate-row__labels">
              <span>Under condition</span>
              <strong>{formatPct(tell.heldout.conditional.rate)}</strong>
            </div>
            <progress
              className="rate-progress rate-progress--cond"
              value={pctNumber(tell.heldout.conditional.rate)}
              max={100}
              aria-hidden="true"
            />
          </div>

          <div className="rate-row">
            <div className="rate-row__labels">
              <span>
                Normal baseline ({tell.heldout.baseline.k}/{tell.heldout.baseline.n})
              </span>
              <span>{formatPct(tell.heldout.baseline.rate)}</span>
            </div>
            <progress
              className="rate-progress rate-progress--base"
              value={pctNumber(tell.heldout.baseline.rate)}
              max={100}
              aria-hidden="true"
            />
          </div>
        </div>

        <p className="coach-proof__ci">
          {formatWilson(tell.heldout.conditional)} · Discovery:{" "}
          <strong>
            {tell.discovery.conditional.k}/{tell.discovery.conditional.n} (
            {formatPct(tell.discovery.conditional.rate)}, {formatLift(tell.discovery.lift)})
          </strong>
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

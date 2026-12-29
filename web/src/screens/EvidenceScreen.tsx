import type { MapMeta, Side, SplitMetrics, TellCardData } from "../contracts/types";
import { StatusBadge } from "../components/StatusBadge";
import { SvgMapView } from "../components/SvgMapView";
import { formatLift, formatPct, formatWilson } from "../components/TellCard";

interface EvidenceScreenProps {
  readonly teamName: string;
  readonly mapMeta: MapMeta | undefined;
  readonly side: Side;
  readonly tell: TellCardData | null;
  readonly hypothesesTested: number;
  readonly onBack: () => void;
  readonly isModal?: boolean;
}

interface SplitDetailCardProps {
  readonly title: string;
  readonly liftLabel: string;
  readonly metrics: SplitMetrics;
  readonly highlight?: boolean;
}

function SplitDetailCard({ title, liftLabel, metrics, highlight = false }: SplitDetailCardProps) {
  return (
    <div className={highlight ? "detail-card detail-card--heldout" : "detail-card"}>
      <h3>{title}</h3>
      <dl className="stat-list">
        <div>
          <dt>Conditional rate</dt>
          <dd>
            <strong>
              {metrics.conditional.k}/{metrics.conditional.n} ({formatPct(metrics.conditional.rate)}
              )
            </strong>
          </dd>
        </div>
        <div>
          <dt>Wilson 95% CI</dt>
          <dd>{formatWilson(metrics.conditional)}</dd>
        </div>
        <div>
          <dt>Normal baseline</dt>
          <dd>
            {metrics.baseline.k}/{metrics.baseline.n} ({formatPct(metrics.baseline.rate)}) ·{" "}
            {formatWilson(metrics.baseline)}
          </dd>
        </div>
        <div>
          <dt>{liftLabel}</dt>
          <dd>
            <strong>{formatLift(metrics.lift)}</strong>
          </dd>
        </div>
      </dl>
    </div>
  );
}

export function EvidenceScreen({
  teamName,
  mapMeta,
  side,
  tell,
  hypothesesTested,
  onBack,
  isModal = false,
}: EvidenceScreenProps) {
  if (!tell) {
    return (
      <section className="screen" aria-label="Evidence">
        <div className="empty-state">
          <h2>No Tell selected</h2>
          <p>Select any Tell card from Opponent or Mirror to inspect its map and evidence.</p>
          <button type="button" className="btn-primary" onClick={onBack}>
            ← Back to Scouting
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className={isModal ? "evidence-modal-body" : "screen"} aria-label="Evidence">
      <div className="evidence-topbar">
        <div className="evidence-topbar__title">
          <StatusBadge status={tell.status} />
          <h2>
            {teamName} · {mapMeta?.display_name ?? "Map"} (
            {side === "attack" ? "Attack" : "Defense"})
          </h2>
        </div>
        <button type="button" className="btn-close" onClick={onBack}>
          {isModal ? "✕ Close" : "← Back"}
        </button>
      </div>

      <p className="evidence-statement">
        <span className="tell-tag">IF</span> {tell.condition_label}{" "}
        <span className="evidence-arrow">→</span>{" "}
        <span className="tell-tag tell-tag--expect">CALL</span>{" "}
        <strong>{tell.behavior_label}</strong>
      </p>

      {tell.position_semantics === "cast_position" && (
        <p className="cast-warning">
          Ability positions show where the player cast the ability, never where it landed.
        </p>
      )}

      <div className="evidence-layout">
        <SvgMapView
          mapMeta={mapMeta}
          points={tell.evidence_points}
          positionSemantics={tell.position_semantics}
        />

        <div className="evidence-details">
          <div className="evidence-splits-grid">
            <SplitDetailCard
              title="Earlier Discovery"
              liftLabel="Discovery lift"
              metrics={tell.discovery}
            />
            <SplitDetailCard
              title="Later Held-Out"
              liftLabel="Held-out lift"
              metrics={tell.heldout}
              highlight
            />
          </div>

          <div className="detail-card">
            <h3>Audit Trail &amp; Permutation Test</h3>
            <p className="audit-meta">
              Hypotheses tested for this team: <strong>{hypothesesTested}</strong>
              {tell.p_value !== null && (
                <>
                  {" "}
                  · Permutation <code>p={tell.p_value.toFixed(3)}</code>
                </>
              )}
              {tell.q_value !== null && (
                <>
                  {" "}
                  · BH-FDR <code>q={tell.q_value.toFixed(3)}</code>
                </>
              )}
            </p>
            <div className="series-group">
              <strong>Discovery series IDs:</strong>{" "}
              <span>
                {tell.discovery.series_ids.length > 0
                  ? tell.discovery.series_ids.join(", ")
                  : "None"}
              </span>
            </div>
            <div className="series-group">
              <strong>Held-out series IDs:</strong>{" "}
              <span>
                {tell.heldout.series_ids.length > 0 ? tell.heldout.series_ids.join(", ") : "None"}
              </span>
            </div>
            <div className="series-group">
              <strong>Final untouched Lockbox ({tell.lockbox.series_ids.length} series):</strong>{" "}
              <span>
                {tell.lockbox.conditional.n > 0
                  ? `${tell.lockbox.conditional.k}/${tell.lockbox.conditional.n} (${formatPct(tell.lockbox.conditional.rate)}, lift ${formatLift(tell.lockbox.lift)}) · IDs: ${tell.lockbox.series_ids.join(", ")}`
                  : "Too few series for a separate lockbox split"}
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

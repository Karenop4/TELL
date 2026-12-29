import type { MapMeta, Side, TellCardData } from "../contracts/types";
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
        <StatusBadge status={tell.status} />
        <button type="button" className="btn-secondary" onClick={onBack}>
          {isModal ? "✕ Close (Esc)" : "← Back to Cards"}
        </button>
      </div>

      <header className="screen-header">
        <h2>
          {teamName} · {mapMeta?.display_name ?? "Map"} ({side === "attack" ? "Attack" : "Defense"})
        </h2>
        <p className="evidence-statement">
          <strong>When:</strong> {tell.condition_label} → <strong>They do:</strong>{" "}
          {tell.behavior_label}
        </p>
        {tell.position_semantics === "cast_position" && (
          <p className="cast-warning">
            Ability positions show where the player cast the ability, never where it landed.
          </p>
        )}
      </header>

      <div className="evidence-layout">
        <SvgMapView
          mapMeta={mapMeta}
          points={tell.evidence_points}
          positionSemantics={tell.position_semantics}
        />

        <div className="evidence-details">
          <div className="detail-card">
            <h3>Discovery Split (Earlier Series)</h3>
            <dl className="stat-list">
              <div>
                <dt>Conditional hits / opportunities</dt>
                <dd>
                  {tell.discovery.conditional.k}/{tell.discovery.conditional.n} (
                  {formatPct(tell.discovery.conditional.rate)})
                </dd>
              </div>
              <div>
                <dt>Wilson 95% interval</dt>
                <dd>{formatWilson(tell.discovery.conditional)}</dd>
              </div>
              <div>
                <dt>Baseline (same team, map, side)</dt>
                <dd>
                  {tell.discovery.baseline.k}/{tell.discovery.baseline.n} (
                  {formatPct(tell.discovery.baseline.rate)}) ·{" "}
                  {formatWilson(tell.discovery.baseline)}
                </dd>
              </div>
              <div>
                <dt>Discovery lift</dt>
                <dd>{formatLift(tell.discovery.lift)}</dd>
              </div>
            </dl>
          </div>

          <div className="detail-card">
            <h3>Held-out Split (Later Series — Never Used for Discovery)</h3>
            <dl className="stat-list">
              <div>
                <dt>Conditional hits / opportunities</dt>
                <dd>
                  {tell.heldout.conditional.k}/{tell.heldout.conditional.n} (
                  {formatPct(tell.heldout.conditional.rate)})
                </dd>
              </div>
              <div>
                <dt>Wilson 95% interval</dt>
                <dd>{formatWilson(tell.heldout.conditional)}</dd>
              </div>
              <div>
                <dt>Baseline (same team, map, side)</dt>
                <dd>
                  {tell.heldout.baseline.k}/{tell.heldout.baseline.n} (
                  {formatPct(tell.heldout.baseline.rate)}) · {formatWilson(tell.heldout.baseline)}
                </dd>
              </div>
              <div>
                <dt>Held-out lift</dt>
                <dd>{formatLift(tell.heldout.lift)}</dd>
              </div>
            </dl>
          </div>

          <div className="detail-card">
            <h3>Audit Trail</h3>
            <p className="audit-meta">
              Hypotheses tested for this team: <strong>{hypothesesTested}</strong>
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
          </div>
        </div>
      </div>
    </section>
  );
}

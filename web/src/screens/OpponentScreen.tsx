import type {
  MapMeta,
  Side,
  TeamManifestEntry,
  TeamTellsPayload,
  TellCardData,
} from "../contracts/types";
import { TellCard } from "../components/TellCard";

interface OpponentScreenProps {
  readonly teams: readonly TeamManifestEntry[];
  readonly maps: readonly MapMeta[];
  readonly selectedTeamId: string;
  readonly selectedMapId: string;
  readonly selectedSide: Side;
  readonly teamPayload: TeamTellsPayload | null;
  readonly loading: boolean;
  readonly error: string | null;
  readonly onSelectTeam: (teamId: string) => void;
  readonly onSelectMap: (mapId: string) => void;
  readonly onSelectSide: (side: Side) => void;
  readonly onInspectTell: (tell: TellCardData, mapId: string, side: Side) => void;
  readonly title?: string;
  readonly subtitle?: string;
}

export function OpponentScreen({
  teams,
  maps,
  selectedTeamId,
  selectedMapId,
  selectedSide,
  teamPayload,
  loading,
  error,
  onSelectTeam,
  onSelectMap,
  onSelectSide,
  onInspectTell,
  title = "Opponent Scouting",
  subtitle = "Pick a team, map, and side to see at most 5 ranked conditional habits.",
}: OpponentScreenProps) {
  const activeTeam = teams.find((t) => t.team_id === selectedTeamId);
  const availableMaps = maps.filter(
    (m) => !activeTeam || activeTeam.maps_played.includes(m.map_id),
  );
  const activeView = teamPayload?.views.find(
    (v) => v.map_id === selectedMapId && v.side === selectedSide,
  );
  const tells = (activeView?.tells ?? []).slice(0, 5);
  const heldCount = tells.filter((t) => t.status === "held").length;
  const brokeCount = tells.filter((t) => t.status === "broke").length;
  const insuffCount = tells.filter((t) => t.status === "insufficient_data").length;
  const coachTakeaway =
    heldCount > 0
      ? `Start with the ${heldCount} green Verified ${heldCount === 1 ? "Tell" : "Tells"} — ${heldCount === 1 ? "it" : "they"} repeated in later matches.`
      : "No habits held up on later matches here yet — avoid over-prepping on noise.";

  return (
    <section className="screen" aria-label={title}>
      <header className="screen-header">
        <h2>{title}</h2>
        <p className="screen-subtitle">{subtitle}</p>
      </header>

      <div className="controls-bar" role="region" aria-label="Filters">
        <label className="control-group">
          <span>Team</span>
          <select
            value={selectedTeamId}
            onChange={(e) => {
              onSelectTeam(e.target.value);
            }}
          >
            {teams.map((t) => (
              <option key={t.team_id} value={t.team_id}>
                {t.display_name} ({t.series_count} series)
              </option>
            ))}
          </select>
        </label>

        <label className="control-group">
          <span>Map</span>
          <select
            value={selectedMapId}
            onChange={(e) => {
              onSelectMap(e.target.value);
            }}
          >
            {availableMaps.map((m) => (
              <option key={m.map_id} value={m.map_id}>
                {m.display_name}
              </option>
            ))}
          </select>
        </label>

        <div className="control-group">
          <span>Side</span>
          <div className="side-toggle" role="group" aria-label="Side selector">
            <button
              type="button"
              className={`btn-toggle ${selectedSide === "attack" ? "btn-toggle--active" : ""}`}
              aria-pressed={selectedSide === "attack"}
              onClick={() => {
                onSelectSide("attack");
              }}
            >
              Attack
            </button>
            <button
              type="button"
              className={`btn-toggle ${selectedSide === "defense" ? "btn-toggle--active" : ""}`}
              aria-pressed={selectedSide === "defense"}
              onClick={() => {
                onSelectSide("defense");
              }}
            >
              Defense
            </button>
          </div>
        </div>
      </div>

      {loading && <p className="state-message">Loading team tells…</p>}
      {error && (
        <p className="state-message state-message--error" role="alert">
          {error}
        </p>
      )}

      {!loading && !error && tells.length === 0 && (
        <div className="empty-state">
          <h3>No Tells recorded for this view</h3>
          <p>
            This team has no evaluated conditional habits for <strong>{selectedMapId}</strong> on{" "}
            <strong>{selectedSide}</strong> in the current dataset. Try another map or switch sides.
          </p>
        </div>
      )}

      {!loading && !error && tells.length > 0 && (
        <>
          <div className="coach-summary" role="status">
            <div className="coach-summary__counts">
              <span className="summary-chip summary-chip--held">✓ {heldCount} Held</span>
              <span className="summary-chip summary-chip--broke">✕ {brokeCount} Broke</span>
              <span className="summary-chip summary-chip--insuff">
                ? {insuffCount} Insufficient data
              </span>
            </div>
            <p className="coach-summary__note">{coachTakeaway}</p>
          </div>

          <div className="tell-grid">
            {tells.map((tell, index) => (
              <TellCard
                key={tell.tell_id}
                tell={tell}
                rank={index + 1}
                onInspect={(item) => {
                  onInspectTell(item, selectedMapId, selectedSide);
                }}
              />
            ))}
          </div>
        </>
      )}
    </section>
  );
}

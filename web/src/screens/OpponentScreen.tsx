import { useState } from "react";
import type {
  MapMeta,
  Side,
  TeamManifestEntry,
  TeamTellsPayload,
  TellCardData,
} from "../contracts/types";
import {
  RoundSituationFilter,
  filterTellsBySituation,
  toggleRoundCondition,
} from "../components/RoundSituationFilter";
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

function liveCalloutMessage(heldCount: number): string {
  if (heldCount <= 0) {
    return "CAUTION: Matching patterns did not hold out-of-sample — do not gamble on them.";
  }
  const noun = heldCount === 1 ? "Tell triggers" : "Tells trigger";
  return `LIVE CALL: ${heldCount} verified ${noun} right now.`;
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
  subtitle = "Verified habits on top; noise and low-sample patterns collapsed below.",
}: OpponentScreenProps) {
  const [activeConditions, setActiveConditions] = useState<readonly string[]>([]);

  const activeTeam = teams.find((t) => t.team_id === selectedTeamId);
  const availableMaps = maps.filter(
    (m) => !activeTeam || activeTeam.maps_played.includes(m.map_id),
  );
  const activeView = teamPayload?.views.find(
    (v) => v.map_id === selectedMapId && v.side === selectedSide,
  );
  const allTells = (activeView?.tells ?? []).slice(0, 5);
  const isFiltering = activeConditions.length > 0;
  const visibleTells = filterTellsBySituation(allTells, activeConditions);

  const rankedVisible = visibleTells.map((tell, index) => ({ tell, rank: index + 1 }));
  const heldItems = rankedVisible.filter((item) => item.tell.status === "held");
  const filteredOutItems = rankedVisible.filter((item) => item.tell.status !== "held");

  const heldCount = heldItems.length;
  const brokeCount = visibleTells.filter((t) => t.status === "broke").length;
  const insuffCount = visibleTells.filter((t) => t.status === "insufficient_data").length;

  return (
    <section className="screen" aria-label={title}>
      <section className="controls-bar" aria-label="Filters">
        <div className="controls-bar__title">
          <h2>{title}</h2>
          <span className="controls-bar__sub">{subtitle}</span>
        </div>

        <div className="controls-bar__inputs">
          <label className="control-group">
            <span>Team</span>
            <select
              value={selectedTeamId}
              onChange={(e) => {
                setActiveConditions([]);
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
                setActiveConditions([]);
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
            <fieldset className="side-toggle">
              <legend className="sr-only">Side selector</legend>
              <button
                type="button"
                className={`btn-toggle ${selectedSide === "attack" ? "btn-toggle--active" : ""}`}
                aria-pressed={selectedSide === "attack"}
                onClick={() => {
                  setActiveConditions([]);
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
                  setActiveConditions([]);
                  onSelectSide("defense");
                }}
              >
                Defense
              </button>
            </fieldset>
          </div>
        </div>
      </section>

      {!loading && !error && allTells.length > 0 && (
        <RoundSituationFilter
          activeConditions={activeConditions}
          tells={allTells}
          onToggle={(cid) => {
            setActiveConditions((prev) => toggleRoundCondition(prev, cid));
          }}
          onClear={() => {
            setActiveConditions([]);
          }}
        />
      )}

      {loading && <p className="state-message">Loading team tells…</p>}
      {error && (
        <p className="state-message state-message--error" role="alert">
          {error}
        </p>
      )}

      {!loading && !error && allTells.length === 0 && (
        <div className="empty-state">
          <h3>No Tells recorded for this view</h3>
          <p>
            This team has no evaluated conditional habits for <strong>{selectedMapId}</strong> on{" "}
            <strong>{selectedSide}</strong> in the current dataset. Try another map or switch sides.
          </p>
        </div>
      )}

      {!loading && !error && allTells.length > 0 && visibleTells.length === 0 && (
        <div className="empty-state">
          <h3>No Tell triggered for this round situation</h3>
          <p>
            None of the top ranked habits on <strong>{selectedMapId}</strong> ({selectedSide}) match
            the selected round conditions. Play default or reset the situation filter.
          </p>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setActiveConditions([]);
            }}
          >
            Show all {allTells.length} Tells
          </button>
        </div>
      )}

      {!loading && !error && visibleTells.length > 0 && (
        <>
          {isFiltering && (
            <output
              className={`live-callout ${heldCount > 0 ? "live-callout--held" : "live-callout--warn"}`}
            >
              {liveCalloutMessage(heldCount)}
            </output>
          )}

          {heldItems.length > 0 && (
            <div className="tier-block">
              <div className="tier-header">
                <h3 className="tier-heading tier-heading--held">
                  ✓ Actionable Calls ({heldCount} Verified)
                </h3>
                <span className="tier-meta">
                  Held on later matches · Click any card for map &amp; proof
                </span>
              </div>
              <div className="tell-grid">
                {heldItems.map(({ tell, rank }) => (
                  <TellCard
                    key={tell.tell_id}
                    tell={tell}
                    rank={rank}
                    triggersNow={isFiltering}
                    onInspect={(item) => {
                      onInspectTell(item, selectedMapId, selectedSide);
                    }}
                  />
                ))}
              </div>
            </div>
          )}

          {filteredOutItems.length > 0 && (
            <div className="tier-block tier-block--filtered">
              <div className="tier-header">
                <h3 className="tier-heading">
                  Filtered Out ({brokeCount} Broke · {insuffCount} Insufficient data)
                </h3>
                <span className="tier-meta">
                  Shown compactly so you avoid over-prepping on noise
                </span>
              </div>
              <div className="tell-grid">
                {filteredOutItems.map(({ tell, rank }) => (
                  <TellCard
                    key={tell.tell_id}
                    tell={tell}
                    rank={rank}
                    muted
                    triggersNow={isFiltering}
                    onInspect={(item) => {
                      onInspectTell(item, selectedMapId, selectedSide);
                    }}
                  />
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}

import { useEffect, useMemo, useState } from "react";
import type {
  DatasetKind,
  Manifest,
  Side,
  TeamTellsPayload,
  TellCardData,
} from "./contracts/types";
import { fetchManifest, fetchTeamTells } from "./data/loader";
import { DatasetBanner } from "./components/DatasetBanner";
import { TellLogo } from "./components/TellLogo";
import { OpponentScreen } from "./screens/OpponentScreen";
import { EvidenceScreen } from "./screens/EvidenceScreen";
import { MirrorScreen } from "./screens/MirrorScreen";
import { MethodScreen } from "./screens/MethodScreen";

type ActiveTab = "opponent" | "evidence" | "mirror" | "method";

interface InspectedEvidence {
  readonly teamName: string;
  readonly mapId: string;
  readonly side: Side;
  readonly tell: TellCardData;
  readonly hypothesesTested: number;
  readonly returnTab: "opponent" | "mirror";
}

export function App() {
  const [datasetKind, setDatasetKind] = useState<DatasetKind>("synthetic");
  const [activeTab, setActiveTab] = useState<ActiveTab>("opponent");
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [manifestError, setManifestError] = useState<string | null>(null);

  const [selectedTeamId, setSelectedTeamId] = useState<string>("");
  const [selectedMapId, setSelectedMapId] = useState<string>("");
  const [selectedSide, setSelectedSide] = useState<Side>("attack");

  const [mirrorTeamId, setMirrorTeamId] = useState<string>("");
  const [mirrorMapId, setMirrorMapId] = useState<string>("");
  const [mirrorSide, setMirrorSide] = useState<Side>("attack");

  const [teamCache, setTeamCache] = useState<Record<string, TeamTellsPayload>>({});
  const [teamError, setTeamError] = useState<string | null>(null);
  const [inspected, setInspected] = useState<InspectedEvidence | null>(null);

  const handleSwitchDataset = (next: DatasetKind) => {
    setDatasetKind(next);
    setManifestError(null);
    setTeamCache({});
    setTeamError(null);
    setInspected(null);
  };

  useEffect(() => {
    let cancelled = false;

    fetchManifest(datasetKind)
      .then((loaded) => {
        if (cancelled) {
          return;
        }
        setManifestError(null);
        setManifest(loaded);
        const firstTeam = loaded.teams[0];
        if (firstTeam) {
          setSelectedTeamId(firstTeam.team_id);
          setSelectedMapId(firstTeam.maps_played[0] ?? loaded.maps[0]?.map_id ?? "");
        }
        const mirrorIds = [loaded.mirror_team_ids.cloud9, loaded.mirror_team_ids.cloud9_gc].filter(
          (id): id is string => id !== null,
        );
        const firstMirror = loaded.teams.find((t) => mirrorIds.includes(t.team_id));
        if (firstMirror) {
          setMirrorTeamId(firstMirror.team_id);
          setMirrorMapId(firstMirror.maps_played[0] ?? loaded.maps[0]?.map_id ?? "");
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setManifest(null);
          setManifestError(err instanceof Error ? err.message : "Failed to load dataset");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [datasetKind]);

  const activeTeamId = activeTab === "mirror" ? mirrorTeamId : selectedTeamId;
  const activeTeamEntry = useMemo(
    () => manifest?.teams.find((t) => t.team_id === activeTeamId),
    [manifest, activeTeamId],
  );

  useEffect(() => {
    if (!activeTeamEntry) {
      return;
    }
    const cacheKey = `${datasetKind}:${activeTeamEntry.team_id}`;
    if (teamCache[cacheKey]) {
      return;
    }
    let cancelled = false;

    fetchTeamTells(datasetKind, activeTeamEntry.data_file)
      .then((payload) => {
        if (!cancelled) {
          setTeamError(null);
          setTeamCache((prev) => ({ ...prev, [cacheKey]: payload }));
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setTeamError(err instanceof Error ? err.message : "Failed to load team tells");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [datasetKind, activeTeamEntry, teamCache]);

  const mirrorTeams = useMemo(() => {
    if (!manifest) {
      return [];
    }
    const ids = new Set(
      [manifest.mirror_team_ids.cloud9, manifest.mirror_team_ids.cloud9_gc].filter(
        (id): id is string => id !== null,
      ),
    );
    return manifest.teams.filter((t) => ids.has(t.team_id));
  }, [manifest]);

  const currentTeamPayload = activeTeamEntry
    ? (teamCache[`${datasetKind}:${activeTeamEntry.team_id}`] ?? null)
    : null;
  const teamLoading = Boolean(activeTeamEntry) && currentTeamPayload === null && teamError === null;

  return (
    <div className="app-shell">
      <header className="top-nav">
        <div className="brand">
          <TellLogo size={40} />
          <div className="brand__text">
            <h1>TELL</h1>
            <span className="brand__tag">VALORANT Conditional Habit Backtester</span>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="Primary screens">
          {(
            [
              ["opponent", "Opponent"],
              ["evidence", "Evidence"],
              ["mirror", "Mirror"],
              ["method", "Method"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={`nav-tab ${activeTab === id ? "nav-tab--active" : ""}`}
              aria-current={activeTab === id ? "page" : undefined}
              onClick={() => {
                setActiveTab(id);
              }}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      {manifest && (
        <DatasetBanner
          datasetKind={manifest.dataset_kind}
          datasetLabel={manifest.dataset_label}
          hypothesesTested={manifest.hypotheses_tested}
          onSwitchDataset={handleSwitchDataset}
        />
      )}

      <main className="main-content">
        {manifestError && (
          <div className="empty-state" role="alert">
            <h2>Dataset unavailable</h2>
            <p>{manifestError}</p>
            {datasetKind !== "synthetic" && (
              <button
                type="button"
                className="btn-primary"
                onClick={() => {
                  handleSwitchDataset("synthetic");
                }}
              >
                Switch back to Synthetic Demo
              </button>
            )}
          </div>
        )}

        {!manifestError && !manifest && (
          <p className="state-message">Loading TELL dataset manifest…</p>
        )}

        {manifest && activeTab === "opponent" && (
          <OpponentScreen
            teams={manifest.teams}
            maps={manifest.maps}
            selectedTeamId={selectedTeamId}
            selectedMapId={selectedMapId}
            selectedSide={selectedSide}
            teamPayload={currentTeamPayload}
            loading={teamLoading}
            error={teamError}
            onSelectTeam={(tid) => {
              setSelectedTeamId(tid);
              const t = manifest.teams.find((x) => x.team_id === tid);
              if (t && !t.maps_played.includes(selectedMapId)) {
                setSelectedMapId(t.maps_played[0] ?? manifest.maps[0]?.map_id ?? "");
              }
            }}
            onSelectMap={setSelectedMapId}
            onSelectSide={setSelectedSide}
            onInspectTell={(tell, mapId, side) => {
              setInspected({
                teamName: currentTeamPayload?.display_name ?? activeTeamEntry?.display_name ?? "",
                mapId,
                side,
                tell,
                hypothesesTested:
                  currentTeamPayload?.hypotheses_tested ?? manifest.hypotheses_tested,
                returnTab: "opponent",
              });
              setActiveTab("evidence");
            }}
          />
        )}

        {manifest && activeTab === "mirror" && (
          <MirrorScreen
            mirrorTeams={mirrorTeams}
            maps={manifest.maps}
            selectedTeamId={mirrorTeamId}
            selectedMapId={mirrorMapId}
            selectedSide={mirrorSide}
            teamPayload={currentTeamPayload}
            loading={teamLoading}
            error={teamError}
            onSelectTeam={(tid) => {
              setMirrorTeamId(tid);
              const t = manifest.teams.find((x) => x.team_id === tid);
              if (t && !t.maps_played.includes(mirrorMapId)) {
                setMirrorMapId(t.maps_played[0] ?? manifest.maps[0]?.map_id ?? "");
              }
            }}
            onSelectMap={setMirrorMapId}
            onSelectSide={setMirrorSide}
            onInspectTell={(tell, mapId, side) => {
              setInspected({
                teamName: currentTeamPayload?.display_name ?? activeTeamEntry?.display_name ?? "",
                mapId,
                side,
                tell,
                hypothesesTested:
                  currentTeamPayload?.hypotheses_tested ?? manifest.hypotheses_tested,
                returnTab: "mirror",
              });
              setActiveTab("evidence");
            }}
          />
        )}

        {manifest && activeTab === "evidence" && (
          <EvidenceScreen
            teamName={inspected?.teamName ?? ""}
            mapMeta={manifest.maps.find((m) => m.map_id === inspected?.mapId)}
            side={inspected?.side ?? "attack"}
            tell={inspected?.tell ?? null}
            hypothesesTested={inspected?.hypothesesTested ?? manifest.hypotheses_tested}
            onBack={() => {
              setActiveTab(inspected?.returnTab ?? "opponent");
            }}
          />
        )}

        {manifest && activeTab === "method" && (
          <MethodScreen
            thresholds={manifest.thresholds}
            hypothesesTested={manifest.hypotheses_tested}
          />
        )}
      </main>
    </div>
  );
}

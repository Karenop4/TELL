import type {
  MapMeta,
  Side,
  TeamManifestEntry,
  TeamTellsPayload,
  TellCardData,
} from "../contracts/types";
import { OpponentScreen } from "./OpponentScreen";

interface MirrorScreenProps {
  readonly mirrorTeams: readonly TeamManifestEntry[];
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
}

export function MirrorScreen(props: MirrorScreenProps) {
  if (props.mirrorTeams.length === 0) {
    return (
      <section className="screen" aria-label="Mirror">
        <div className="empty-state">
          <h2>Cloud9 / Cloud9 GC not found in this dataset</h2>
          <p>Switch to the Synthetic Demo dataset or export a local aggregate including Cloud9.</p>
        </div>
      </section>
    );
  }

  return (
    <OpponentScreen
      teams={props.mirrorTeams}
      maps={props.maps}
      selectedTeamId={props.selectedTeamId}
      selectedMapId={props.selectedMapId}
      selectedSide={props.selectedSide}
      teamPayload={props.teamPayload}
      loading={props.loading}
      error={props.error}
      onSelectTeam={props.onSelectTeam}
      onSelectMap={props.onSelectMap}
      onSelectSide={props.onSelectSide}
      onInspectTell={props.onInspectTell}
      title="Mirror — Cloud9 & Cloud9 GC"
      subtitle="The exact same backtest run on our own teams: what opponents can learn about us."
    />
  );
}

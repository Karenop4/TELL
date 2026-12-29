import type { MapMeta, Side, TellCardData } from "../contracts/types";
import { EvidenceScreen } from "../screens/EvidenceScreen";
import { ModalDialog } from "./ModalDialog";

interface EvidenceModalProps {
  readonly teamName: string;
  readonly mapMeta: MapMeta | undefined;
  readonly side: Side;
  readonly tell: TellCardData;
  readonly hypothesesTested: number;
  readonly onClose: () => void;
}

export function EvidenceModal({
  teamName,
  mapMeta,
  side,
  tell,
  hypothesesTested,
  onClose,
}: EvidenceModalProps) {
  return (
    <ModalDialog ariaLabel={`Evidence for ${tell.condition_label}`} onClose={onClose}>
      <EvidenceScreen
        teamName={teamName}
        mapMeta={mapMeta}
        side={side}
        tell={tell}
        hypothesesTested={hypothesesTested}
        onBack={onClose}
        isModal
      />
    </ModalDialog>
  );
}

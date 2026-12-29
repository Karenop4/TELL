import { useEffect } from "react";
import { createPortal } from "react-dom";
import type { MapMeta, Side, TellCardData } from "../contracts/types";
import { EvidenceScreen } from "../screens/EvidenceScreen";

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
  useEffect(() => {
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [onClose]);

  return createPortal(
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        className="modal-dialog"
        role="dialog"
        aria-modal="true"
        aria-label={`Evidence for ${tell.condition_label}`}
      >
        <EvidenceScreen
          teamName={teamName}
          mapMeta={mapMeta}
          side={side}
          tell={tell}
          hypothesesTested={hypothesesTested}
          onBack={onClose}
          isModal
        />
      </div>
    </div>,
    document.body,
  );
}

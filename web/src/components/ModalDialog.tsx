import { type ReactNode, useEffect } from "react";
import { createPortal } from "react-dom";

interface ModalDialogProps {
  readonly ariaLabel: string;
  readonly onClose: () => void;
  readonly className?: string;
  readonly children: ReactNode;
}

export function ModalDialog({ ariaLabel, onClose, className = "", children }: ModalDialogProps) {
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

  const dialogClass = className ? `modal-dialog ${className}` : "modal-dialog";

  return createPortal(
    <div className="modal-backdrop">
      <button
        type="button"
        className="modal-backdrop__dismiss"
        aria-label="Close modal backdrop"
        onClick={onClose}
      />
      <dialog open aria-modal="true" aria-label={ariaLabel} className={dialogClass}>
        {children}
      </dialog>
    </div>,
    document.body,
  );
}

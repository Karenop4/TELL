import type { TellStatus } from "../contracts/types";

interface StatusBadgeProps {
  readonly status: TellStatus;
}

const STATUS_META: Record<
  TellStatus,
  { readonly icon: string; readonly label: string; readonly className: string }
> = {
  held: {
    icon: "✓",
    label: "Held",
    className: "status-badge status-badge--held",
  },
  broke: {
    icon: "✕",
    label: "Broke",
    className: "status-badge status-badge--broke",
  },
  insufficient_data: {
    icon: "?",
    label: "Insufficient data",
    className: "status-badge status-badge--insufficient",
  },
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const meta = STATUS_META[status];
  return (
    <span className={meta.className} aria-label={`Status: ${meta.label}`}>
      <span className="status-badge__icon" aria-hidden="true">
        {meta.icon}
      </span>
      <span>{meta.label}</span>
    </span>
  );
}

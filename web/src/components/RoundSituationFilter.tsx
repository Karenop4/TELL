import type { TellCardData } from "../contracts/types";

export interface SituationOption {
  readonly id: string;
  readonly label: string;
  readonly group: string;
  readonly conflictsWith?: string;
}

export const ROUND_SITUATION_OPTIONS: readonly SituationOption[] = [
  {
    id: "prev_round_won",
    label: "Won prev round",
    group: "Prev round",
    conflictsWith: "prev_round_lost",
  },
  {
    id: "prev_round_lost",
    label: "Lost prev round",
    group: "Prev round",
    conflictsWith: "prev_round_won",
  },
  {
    id: "economy_low_buy",
    label: "Low buy (<15k)",
    group: "Economy",
    conflictsWith: "economy_full_buy",
  },
  {
    id: "economy_full_buy",
    label: "Full buy (18k+)",
    group: "Economy",
    conflictsWith: "economy_low_buy",
  },
  {
    id: "score_leading",
    label: "Leading score",
    group: "Score",
    conflictsWith: "score_trailing",
  },
  {
    id: "score_trailing",
    label: "Trailing score",
    group: "Score",
    conflictsWith: "score_leading",
  },
  {
    id: "operator_owned",
    label: "Holding Operator",
    group: "Operator",
    conflictsWith: "operator_lost_prev",
  },
  {
    id: "operator_lost_prev",
    label: "Lost Operator prev",
    group: "Operator",
    conflictsWith: "operator_owned",
  },
  {
    id: "pistol_won_aftermath",
    label: "Post-win pistol",
    group: "Pistol",
    conflictsWith: "pistol_lost_aftermath",
  },
  {
    id: "pistol_lost_aftermath",
    label: "Post-loss pistol",
    group: "Pistol",
    conflictsWith: "pistol_won_aftermath",
  },
];

export function toggleRoundCondition(
  activeIds: readonly string[],
  conditionId: string,
): readonly string[] {
  if (activeIds.includes(conditionId)) {
    return activeIds.filter((id) => id !== conditionId);
  }
  const option = ROUND_SITUATION_OPTIONS.find((opt) => opt.id === conditionId);
  const withoutConflict = option?.conflictsWith
    ? activeIds.filter((id) => id !== option.conflictsWith)
    : activeIds;
  return [...withoutConflict, conditionId];
}

export function filterTellsBySituation(
  tells: readonly TellCardData[],
  activeConditions: readonly string[],
): readonly TellCardData[] {
  if (activeConditions.length === 0) {
    return tells;
  }
  const activeSet = new Set(activeConditions);
  return tells.filter((t) => activeSet.has(t.condition_id));
}

interface RoundSituationFilterProps {
  readonly activeConditions: readonly string[];
  readonly tells: readonly TellCardData[];
  readonly onToggle: (conditionId: string) => void;
  readonly onClear: () => void;
}

export function RoundSituationFilter({
  activeConditions,
  tells,
  onToggle,
  onClear,
}: RoundSituationFilterProps) {
  const presentConditions = new Set(tells.map((t) => t.condition_id));
  const heldConditions = new Set(
    tells.filter((t) => t.status === "held").map((t) => t.condition_id),
  );
  // Put conditions with actual Tells on this map/side first so coaches spot active intel immediately
  const orderedOptions = [...ROUND_SITUATION_OPTIONS].sort((a, b) => {
    const score = (id: string) => (heldConditions.has(id) ? 0 : presentConditions.has(id) ? 1 : 2);
    return score(a.id) - score(b.id);
  });

  return (
    <section className="situation-bar" aria-label="Live round situation filter">
      <div className="situation-bar__row">
        <span className="situation-bar__kicker">ROUND STATE:</span>
        <div className="situation-chips" role="group" aria-label="Round conditions">
          {orderedOptions.map((opt) => {
            const isActive = activeConditions.includes(opt.id);
            const hasHeld = heldConditions.has(opt.id);
            const hasAny = presentConditions.has(opt.id);
            const isDisabled = !hasAny;
            return (
              <button
                key={opt.id}
                type="button"
                disabled={isDisabled}
                title={
                  hasHeld
                    ? "Verified Tell available for this round condition"
                    : hasAny
                      ? "Recorded pattern available (non-held / low sample)"
                      : "Does not apply — no recorded habit on this map and side"
                }
                className={[
                  "situation-chip",
                  isActive ? "situation-chip--active" : "",
                  hasHeld
                    ? "situation-chip--has-held"
                    : hasAny
                      ? "situation-chip--has-data"
                      : "situation-chip--disabled",
                ]
                  .filter(Boolean)
                  .join(" ")}
                aria-pressed={isActive}
                onClick={() => {
                  onToggle(opt.id);
                }}
              >
                <span>{opt.label}</span>
                {hasHeld && (
                  <span className="situation-chip__dot" aria-hidden="true">
                    ✓
                  </span>
                )}
              </button>
            );
          })}
        </div>
        {activeConditions.length > 0 && (
          <button type="button" className="btn-secondary btn-compact" onClick={onClear}>
            Reset ({activeConditions.length})
          </button>
        )}
      </div>
    </section>
  );
}

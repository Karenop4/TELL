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

function conditionSortScore(
  id: string,
  heldConditions: ReadonlySet<string>,
  presentConditions: ReadonlySet<string>,
): number {
  if (heldConditions.has(id)) {
    return 0;
  }
  if (presentConditions.has(id)) {
    return 1;
  }
  return 2;
}

function chipTitle(hasHeld: boolean, hasAny: boolean): string {
  if (hasHeld) {
    return "Verified Tell available for this round condition";
  }
  if (hasAny) {
    return "Recorded pattern available (non-held / low sample)";
  }
  return "Does not apply — no recorded habit on this map and side";
}

function chipClassName(isActive: boolean, hasHeld: boolean, hasAny: boolean): string {
  const classes = ["situation-chip"];
  if (isActive) {
    classes.push("situation-chip--active");
  }
  if (hasHeld) {
    classes.push("situation-chip--has-held");
  } else if (hasAny) {
    classes.push("situation-chip--has-data");
  } else {
    classes.push("situation-chip--disabled");
  }
  return classes.join(" ");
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
  const orderedOptions = [...ROUND_SITUATION_OPTIONS].sort(
    (a, b) =>
      conditionSortScore(a.id, heldConditions, presentConditions) -
      conditionSortScore(b.id, heldConditions, presentConditions),
  );

  return (
    <section className="situation-bar" aria-label="Live round situation filter">
      <div className="situation-bar__row">
        <span className="situation-bar__kicker">ROUND STATE:</span>
        <fieldset className="situation-chips">
          <legend className="sr-only">Round conditions</legend>
          {orderedOptions.map((opt) => {
            const isActive = activeConditions.includes(opt.id);
            const hasHeld = heldConditions.has(opt.id);
            const hasAny = presentConditions.has(opt.id);
            return (
              <button
                key={opt.id}
                type="button"
                disabled={!hasAny}
                title={chipTitle(hasHeld, hasAny)}
                className={chipClassName(isActive, hasHeld, hasAny)}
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
        </fieldset>
        {activeConditions.length > 0 && (
          <button type="button" className="btn-secondary btn-compact" onClick={onClear}>
            Reset ({activeConditions.length})
          </button>
        )}
      </div>
    </section>
  );
}

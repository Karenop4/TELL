import type { DatasetKind } from "../contracts/types";

interface DatasetBannerProps {
  readonly datasetKind: DatasetKind;
  readonly datasetLabel: string;
  readonly hypothesesTested: number;
  readonly aggregateAvailable: boolean;
  readonly onSwitchDataset: (next: DatasetKind) => void;
}

export function DatasetBanner({
  datasetKind,
  datasetLabel,
  hypothesesTested,
  aggregateAvailable,
  onSwitchDataset,
}: DatasetBannerProps) {
  const isSynthetic = datasetKind === "synthetic";
  return (
    <section
      className={`dataset-banner ${isSynthetic ? "dataset-banner--synthetic" : "dataset-banner--aggregate"}`}
      aria-label="Active dataset notice"
    >
      <div className="dataset-banner__text">
        <span className="dataset-pill">
          {isSynthetic ? "SYNTHETIC DEMO" : "GRID AGGREGATE DATA"}
        </span>
        <div className="dataset-banner__details">
          <strong>{datasetLabel}</strong>
          <span className="dataset-meta">
            {isSynthetic
              ? "Public demo fixtures (run `make real` locally for official GRID feeds) · "
              : "Computed locally from official GRID VALORANT feeds · "}
            Hypotheses tested: <strong>{hypothesesTested.toLocaleString("en-US")}</strong>
          </span>
        </div>
      </div>
      {aggregateAvailable && (
        <fieldset className="dataset-switcher">
          <legend className="sr-only">Dataset selector</legend>
          <button
            type="button"
            className={`btn-toggle ${isSynthetic ? "btn-toggle--active" : ""}`}
            aria-pressed={isSynthetic}
            onClick={() => {
              onSwitchDataset("synthetic");
            }}
          >
            Synthetic Demo
          </button>
          <button
            type="button"
            className={`btn-toggle ${!isSynthetic ? "btn-toggle--active" : ""}`}
            aria-pressed={!isSynthetic}
            onClick={() => {
              onSwitchDataset("aggregate");
            }}
          >
            Aggregate
          </button>
        </fieldset>
      )}
    </section>
  );
}

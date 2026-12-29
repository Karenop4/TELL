import type { DatasetKind } from "../contracts/types";

interface DatasetBannerProps {
  readonly datasetKind: DatasetKind;
  readonly datasetLabel: string;
  readonly hypothesesTested: number;
  readonly onSwitchDataset: (next: DatasetKind) => void;
}

export function DatasetBanner({
  datasetKind,
  datasetLabel,
  hypothesesTested,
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
              ? "Built-in demo fixtures (no raw GRID data) · "
              : "Computed locally from official GRID VALORANT feeds · "}
            Hypotheses tested: <strong>{hypothesesTested.toLocaleString("en-US")}</strong>
          </span>
        </div>
      </div>
      <div className="dataset-switcher" role="group" aria-label="Dataset selector">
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
      </div>
    </section>
  );
}

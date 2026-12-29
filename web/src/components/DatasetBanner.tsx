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
        <span className="dataset-pill">{isSynthetic ? "SYNTHETIC DEMO" : "AGGREGATE DATA"}</span>
        <strong>{datasetLabel}</strong>
        <span className="dataset-meta">
          Hypotheses tested: <strong>{hypothesesTested.toLocaleString("en-US")}</strong>
        </span>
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

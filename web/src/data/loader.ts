import {
  type DatasetKind,
  type Manifest,
  type TeamTellsPayload,
  parseManifest,
  parseTeamTellsPayload,
} from "../contracts/types";

function datasetBasePath(dataset: DatasetKind): string {
  const rawBase = import.meta.env.BASE_URL || "/";
  const normalizedBase = rawBase.endsWith("/") ? rawBase : `${rawBase}/`;
  return `${normalizedBase}data/${dataset}`;
}

export async function checkAggregateAvailable(): Promise<boolean> {
  try {
    const base = datasetBasePath("aggregate");
    const resp = await fetch(`${base}/manifest.json`, {
      method: "HEAD",
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!resp.ok) {
      return false;
    }
    const contentType = resp.headers.get("content-type") ?? "";
    return contentType.includes("application/json");
  } catch {
    return false;
  }
}

export async function fetchManifest(dataset: DatasetKind): Promise<Manifest> {
  const base = datasetBasePath(dataset);
  const resp = await fetch(`${base}/manifest.json`, {
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  if (!resp.ok) {
    throw new Error(
      dataset === "aggregate"
        ? "Aggregate dataset is not present locally. Run `make real` (using external STL_DATA_DIR) or use the Synthetic Demo dataset."
        : `Failed to load manifest (${resp.status})`,
    );
  }
  const raw: unknown = await resp.json();
  return parseManifest(raw);
}

export async function fetchTeamTells(
  dataset: DatasetKind,
  dataFile: string,
): Promise<TeamTellsPayload> {
  const base = datasetBasePath(dataset);
  const resp = await fetch(`${base}/${dataFile}`, {
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  if (!resp.ok) {
    throw new Error(`Failed to load team tells (${resp.status})`);
  }
  const raw: unknown = await resp.json();
  return parseTeamTellsPayload(raw);
}

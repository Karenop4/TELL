export type DatasetKind = "aggregate" | "synthetic";
export type Side = "attack" | "defense";
export type TellStatus = "held" | "broke" | "insufficient_data";
export type PositionSemantics = "cast_position" | "contact_or_plant" | "player_position";

export interface ThresholdsSnapshot {
  readonly schema_version: "1.0.0";
  readonly discovery_split_ratio: number;
  readonly heldout_split_ratio: number;
  readonly lockbox_split_ratio: number;
  readonly min_discovery_n: number;
  readonly min_heldout_n: number;
  readonly min_discovery_lift: number;
  readonly min_heldout_lift: number;
  readonly permutation_count: number;
  readonly max_fdr_q: number;
  readonly max_tells_per_view: number;
  readonly defender_snapshot_seconds: number;
  readonly early_utility_window_seconds: number;
}

export interface MapZone {
  readonly zone_id: string;
  readonly label: string;
  readonly x_min: number;
  readonly x_max: number;
  readonly y_min: number;
  readonly y_max: number;
}

export interface MapMeta {
  readonly map_id: string;
  readonly display_name: string;
  readonly coordinate_bounds: {
    readonly min_x: number;
    readonly max_x: number;
    readonly min_y: number;
    readonly max_y: number;
  };
  readonly zones: readonly MapZone[];
}

export interface TeamManifestEntry {
  readonly team_id: string;
  readonly display_name: string;
  readonly series_count: number;
  readonly maps_played: readonly string[];
  readonly data_file: string;
}

export interface Manifest {
  readonly schema_version: "1.0.0";
  readonly pipeline_version: string;
  readonly dataset_kind: DatasetKind;
  readonly dataset_label: string;
  readonly hypotheses_tested: number;
  readonly thresholds: ThresholdsSnapshot;
  readonly mirror_team_ids: {
    readonly cloud9: string | null;
    readonly cloud9_gc: string | null;
  };
  readonly maps: readonly MapMeta[];
  readonly teams: readonly TeamManifestEntry[];
}

export interface MetricEstimate {
  readonly k: number;
  readonly n: number;
  readonly rate: number | null;
  readonly ci_low: number | null;
  readonly ci_high: number | null;
}

export interface SplitMetrics {
  readonly baseline: MetricEstimate;
  readonly conditional: MetricEstimate;
  readonly lift: number | null;
  readonly series_ids: readonly string[];
}

export interface EvidencePoint {
  readonly x: number;
  readonly y: number;
  readonly split: "discovery" | "heldout";
  readonly zone_id: string;
  readonly kind: string;
}

export interface TellCardData {
  readonly tell_id: string;
  readonly condition_id: string;
  readonly condition_label: string;
  readonly behavior_id: string;
  readonly behavior_label: string;
  readonly position_semantics: PositionSemantics;
  readonly status: TellStatus;
  readonly p_value: number | null;
  readonly q_value: number | null;
  readonly discovery: SplitMetrics;
  readonly heldout: SplitMetrics;
  readonly lockbox: SplitMetrics;
  readonly evidence_points: readonly EvidencePoint[];
}

export interface TeamView {
  readonly map_id: string;
  readonly side: Side;
  readonly tells: readonly TellCardData[];
}

export interface TeamTellsPayload {
  readonly schema_version: "1.0.0";
  readonly dataset_kind: DatasetKind;
  readonly team_id: string;
  readonly display_name: string;
  readonly hypotheses_tested: number;
  readonly views: readonly TeamView[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function assertString(value: unknown, field: string): string {
  if (typeof value !== "string" || value.length === 0) {
    throw new Error(`Invalid contract field "${field}": expected non-empty string`);
  }
  return value;
}

function assertNumber(value: unknown, field: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`Invalid contract field "${field}": expected finite number`);
  }
  return value;
}

function assertNullableNumber(value: unknown, field: string): number | null {
  if (value === null) {
    return null;
  }
  return assertNumber(value, field);
}

function parseMetricEstimate(raw: unknown, prefix: string): MetricEstimate {
  if (!isRecord(raw)) {
    throw new Error(`Invalid "${prefix}": expected object`);
  }
  return {
    k: assertNumber(raw.k, `${prefix}.k`),
    n: assertNumber(raw.n, `${prefix}.n`),
    rate: assertNullableNumber(raw.rate, `${prefix}.rate`),
    ci_low: assertNullableNumber(raw.ci_low, `${prefix}.ci_low`),
    ci_high: assertNullableNumber(raw.ci_high, `${prefix}.ci_high`),
  };
}

function parseSplitMetrics(raw: unknown, prefix: string): SplitMetrics {
  if (!isRecord(raw) || !Array.isArray(raw.series_ids)) {
    throw new Error(`Invalid "${prefix}": expected split metrics object`);
  }
  return {
    baseline: parseMetricEstimate(raw.baseline, `${prefix}.baseline`),
    conditional: parseMetricEstimate(raw.conditional, `${prefix}.conditional`),
    lift: assertNullableNumber(raw.lift, `${prefix}.lift`),
    series_ids: raw.series_ids.map((id, i) => assertString(id, `${prefix}.series_ids[${i}]`)),
  };
}

const SAFE_DATA_FILE_RE = /^teams\/[A-Za-z0-9_-]+\.json$/;

export function parseManifest(raw: unknown): Manifest {
  if (!isRecord(raw)) {
    throw new Error("Invalid manifest: expected JSON object");
  }
  if (raw.schema_version !== "1.0.0") {
    throw new Error("Unsupported manifest schema_version");
  }
  const datasetKind = raw.dataset_kind;
  if (datasetKind !== "aggregate" && datasetKind !== "synthetic") {
    throw new Error("Invalid manifest dataset_kind");
  }
  if (!isRecord(raw.thresholds) || !isRecord(raw.mirror_team_ids)) {
    throw new Error("Invalid manifest thresholds or mirror_team_ids");
  }
  if (!Array.isArray(raw.maps) || !Array.isArray(raw.teams)) {
    throw new Error("Invalid manifest maps or teams arrays");
  }

  const maps: MapMeta[] = raw.maps.map((m, idx) => {
    if (!isRecord(m) || !isRecord(m.coordinate_bounds) || !Array.isArray(m.zones)) {
      throw new Error(`Invalid manifest.maps[${idx}]`);
    }
    return {
      map_id: assertString(m.map_id, `maps[${idx}].map_id`),
      display_name: assertString(m.display_name, `maps[${idx}].display_name`),
      coordinate_bounds: {
        min_x: assertNumber(m.coordinate_bounds.min_x, `maps[${idx}].min_x`),
        max_x: assertNumber(m.coordinate_bounds.max_x, `maps[${idx}].max_x`),
        min_y: assertNumber(m.coordinate_bounds.min_y, `maps[${idx}].min_y`),
        max_y: assertNumber(m.coordinate_bounds.max_y, `maps[${idx}].max_y`),
      },
      zones: m.zones.map((z, zIdx) => {
        if (!isRecord(z)) {
          throw new Error(`Invalid zone at maps[${idx}].zones[${zIdx}]`);
        }
        return {
          zone_id: assertString(z.zone_id, "zone.zone_id"),
          label: assertString(z.label, "zone.label"),
          x_min: assertNumber(z.x_min, "zone.x_min"),
          x_max: assertNumber(z.x_max, "zone.x_max"),
          y_min: assertNumber(z.y_min, "zone.y_min"),
          y_max: assertNumber(z.y_max, "zone.y_max"),
        };
      }),
    };
  });

  const teams: TeamManifestEntry[] = raw.teams.map((t, idx) => {
    if (!isRecord(t) || !Array.isArray(t.maps_played)) {
      throw new Error(`Invalid manifest.teams[${idx}]`);
    }
    const dataFile = assertString(t.data_file, `teams[${idx}].data_file`);
    if (!SAFE_DATA_FILE_RE.test(dataFile)) {
      throw new Error(`Unsafe data_file path in manifest: ${dataFile}`);
    }
    return {
      team_id: assertString(t.team_id, `teams[${idx}].team_id`),
      display_name: assertString(t.display_name, `teams[${idx}].display_name`),
      series_count: assertNumber(t.series_count, `teams[${idx}].series_count`),
      maps_played: t.maps_played.map((mp, mIdx) =>
        assertString(mp, `teams[${idx}].maps_played[${mIdx}]`),
      ),
      data_file: dataFile,
    };
  });

  const c9 = raw.mirror_team_ids.cloud9;
  const c9gc = raw.mirror_team_ids.cloud9_gc;
  if (c9 !== null && typeof c9 !== "string") {
    throw new Error("Invalid mirror_team_ids.cloud9");
  }
  if (c9gc !== null && typeof c9gc !== "string") {
    throw new Error("Invalid mirror_team_ids.cloud9_gc");
  }

  return {
    schema_version: "1.0.0",
    pipeline_version: assertString(raw.pipeline_version, "pipeline_version"),
    dataset_kind: datasetKind,
    dataset_label: assertString(raw.dataset_label, "dataset_label"),
    hypotheses_tested: assertNumber(raw.hypotheses_tested, "hypotheses_tested"),
    thresholds: {
      schema_version: "1.0.0",
      discovery_split_ratio: assertNumber(
        raw.thresholds.discovery_split_ratio,
        "thresholds.discovery_split_ratio",
      ),
      heldout_split_ratio: assertNumber(
        raw.thresholds.heldout_split_ratio,
        "thresholds.heldout_split_ratio",
      ),
      lockbox_split_ratio: assertNumber(
        raw.thresholds.lockbox_split_ratio,
        "thresholds.lockbox_split_ratio",
      ),
      min_discovery_n: assertNumber(raw.thresholds.min_discovery_n, "thresholds.min_discovery_n"),
      min_heldout_n: assertNumber(raw.thresholds.min_heldout_n, "thresholds.min_heldout_n"),
      min_discovery_lift: assertNumber(
        raw.thresholds.min_discovery_lift,
        "thresholds.min_discovery_lift",
      ),
      min_heldout_lift: assertNumber(
        raw.thresholds.min_heldout_lift,
        "thresholds.min_heldout_lift",
      ),
      permutation_count: assertNumber(
        raw.thresholds.permutation_count,
        "thresholds.permutation_count",
      ),
      max_fdr_q: assertNumber(raw.thresholds.max_fdr_q, "thresholds.max_fdr_q"),
      max_tells_per_view: assertNumber(
        raw.thresholds.max_tells_per_view,
        "thresholds.max_tells_per_view",
      ),
      defender_snapshot_seconds: assertNumber(
        raw.thresholds.defender_snapshot_seconds,
        "thresholds.defender_snapshot_seconds",
      ),
      early_utility_window_seconds: assertNumber(
        raw.thresholds.early_utility_window_seconds,
        "thresholds.early_utility_window_seconds",
      ),
    },
    mirror_team_ids: { cloud9: c9, cloud9_gc: c9gc },
    maps,
    teams,
  };
}

export function parseTeamTellsPayload(raw: unknown): TeamTellsPayload {
  if (!isRecord(raw) || !Array.isArray(raw.views)) {
    throw new Error("Invalid team tells payload");
  }
  if (raw.schema_version !== "1.0.0") {
    throw new Error("Unsupported team tells schema_version");
  }
  const datasetKind = raw.dataset_kind;
  if (datasetKind !== "aggregate" && datasetKind !== "synthetic") {
    throw new Error("Invalid team tells dataset_kind");
  }

  const views: TeamView[] = raw.views.map((v, vIdx) => {
    if (!isRecord(v) || !Array.isArray(v.tells)) {
      throw new Error(`Invalid views[${vIdx}]`);
    }
    const side = v.side;
    if (side !== "attack" && side !== "defense") {
      throw new Error(`Invalid views[${vIdx}].side`);
    }
    const tells: TellCardData[] = v.tells.slice(0, 5).map((t, tIdx) => {
      if (!isRecord(t) || !Array.isArray(t.evidence_points)) {
        throw new Error(`Invalid tell at views[${vIdx}].tells[${tIdx}]`);
      }
      const status = t.status;
      if (status !== "held" && status !== "broke" && status !== "insufficient_data") {
        throw new Error(`Invalid tell status`);
      }
      const semantics = t.position_semantics;
      if (
        semantics !== "cast_position" &&
        semantics !== "contact_or_plant" &&
        semantics !== "player_position"
      ) {
        throw new Error(`Invalid position_semantics`);
      }
      const points: EvidencePoint[] = t.evidence_points.map((p, pIdx) => {
        if (!isRecord(p)) {
          throw new Error(`Invalid evidence point [${pIdx}]`);
        }
        const split = p.split;
        if (split !== "discovery" && split !== "heldout") {
          throw new Error(`Invalid evidence point split`);
        }
        return {
          x: assertNumber(p.x, "point.x"),
          y: assertNumber(p.y, "point.y"),
          split,
          zone_id: assertString(p.zone_id, "point.zone_id"),
          kind: assertString(p.kind, "point.kind"),
        };
      });
      return {
        tell_id: assertString(t.tell_id, "tell.tell_id"),
        condition_id: assertString(t.condition_id, "tell.condition_id"),
        condition_label: assertString(t.condition_label, "tell.condition_label"),
        behavior_id: assertString(t.behavior_id, "tell.behavior_id"),
        behavior_label: assertString(t.behavior_label, "tell.behavior_label"),
        position_semantics: semantics,
        status,
        p_value: assertNullableNumber(t.p_value, "tell.p_value"),
        q_value: assertNullableNumber(t.q_value, "tell.q_value"),
        discovery: parseSplitMetrics(t.discovery, "tell.discovery"),
        heldout: parseSplitMetrics(t.heldout, "tell.heldout"),
        lockbox: parseSplitMetrics(t.lockbox, "tell.lockbox"),
        evidence_points: points,
      };
    });
    return {
      map_id: assertString(v.map_id, `views[${vIdx}].map_id`),
      side,
      tells,
    };
  });

  return {
    schema_version: "1.0.0",
    dataset_kind: datasetKind,
    team_id: assertString(raw.team_id, "team_id"),
    display_name: assertString(raw.display_name, "display_name"),
    hypotheses_tested: assertNumber(raw.hypotheses_tested, "hypotheses_tested"),
    views,
  };
}

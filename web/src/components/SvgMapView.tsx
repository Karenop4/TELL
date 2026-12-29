import type { EvidencePoint, MapMeta, PositionSemantics } from "../contracts/types";

interface SvgMapViewProps {
  readonly mapMeta: MapMeta | undefined;
  readonly points: readonly EvidencePoint[];
  readonly positionSemantics: PositionSemantics;
}

const VIEW_SIZE = 320;
const PAD = 24;
const INNER = VIEW_SIZE - PAD * 2;

function toSvgX(nx: number): number {
  return PAD + nx * INNER;
}

function toSvgY(ny: number): number {
  return PAD + (1 - ny) * INNER;
}

export function SvgMapView({ mapMeta, points, positionSemantics }: SvgMapViewProps) {
  const zones = mapMeta?.zones ?? [];
  const mapTitle = mapMeta?.display_name ?? "Coordinate Map";

  const discoveryCount = points.filter((p) => p.split === "discovery").length;
  const heldoutCount = points.filter((p) => p.split === "heldout").length;

  return (
    <div className="map-panel">
      <div className="map-panel__header">
        <h4>{mapTitle} — Coordinate Zone View</h4>
        <span className="map-panel__semantics">
          {positionSemantics === "cast_position"
            ? "Ability cast position (never landing spot)"
            : positionSemantics === "contact_or_plant"
              ? "First contact / bomb plant position"
              : "Player position"}
        </span>
      </div>

      <svg
        viewBox={`0 0 ${VIEW_SIZE} ${VIEW_SIZE}`}
        className="svg-map"
        role="img"
        aria-label={`${mapTitle} coordinate plot with ${points.length} evidence points`}
      >
        <text x={VIEW_SIZE / 2} y={14} className="svg-map__compass">
          NORTH
        </text>
        <text x={VIEW_SIZE / 2} y={VIEW_SIZE - 6} className="svg-map__compass">
          SOUTH
        </text>
        <text x={10} y={VIEW_SIZE / 2} className="svg-map__compass">
          W
        </text>
        <text x={VIEW_SIZE - 10} y={VIEW_SIZE / 2} className="svg-map__compass">
          E
        </text>

        <rect x={PAD} y={PAD} width={INNER} height={INNER} rx={6} className="svg-map__frame" />

        {zones.map((z) => {
          const x = toSvgX(z.x_min);
          const y = toSvgY(z.y_max);
          const w = (z.x_max - z.x_min) * INNER;
          const h = (z.y_max - z.y_min) * INNER;
          const zoneHits = points.filter(
            (pt) => pt.x >= z.x_min && pt.x <= z.x_max && pt.y >= z.y_min && pt.y <= z.y_max,
          ).length;
          return (
            <g key={z.zone_id}>
              <rect
                x={x}
                y={y}
                width={w}
                height={h}
                className={zoneHits > 0 ? "svg-map__zone svg-map__zone--active" : "svg-map__zone"}
              />
              <text
                x={x + w / 2}
                y={y + h / 2 - (zoneHits > 0 ? 6 : 0)}
                className="svg-map__zone-label"
              >
                {z.label}
              </text>
              {zoneHits > 0 && (
                <text x={x + w / 2} y={y + h / 2 + 9} className="svg-map__zone-count">
                  {zoneHits} {zoneHits === 1 ? "pt" : "pts"}
                </text>
              )}
            </g>
          );
        })}

        {points.map((pt, idx) => {
          const cx = toSvgX(pt.x);
          const cy = toSvgY(pt.y);
          if (pt.split === "heldout") {
            // Diamond shape for held-out points so color is never the sole indicator
            const r = 6;
            const d = `M ${cx} ${cy - r} L ${cx + r} ${cy} L ${cx} ${cy + r} L ${cx - r} ${cy} Z`;
            return (
              <path key={`pt-${idx}`} d={d} className="svg-map__point svg-map__point--heldout">
                <title>{`Held-out (${pt.kind}, ${pt.zone_id})`}</title>
              </path>
            );
          }
          return (
            <circle
              key={`pt-${idx}`}
              cx={cx}
              cy={cy}
              r={5}
              className="svg-map__point svg-map__point--discovery"
            >
              <title>{`Discovery (${pt.kind}, ${pt.zone_id})`}</title>
            </circle>
          );
        })}
      </svg>

      <div className="map-legend" aria-label="Map legend">
        <span className="legend-item">
          <span className="legend-swatch legend-swatch--discovery" aria-hidden="true">
            ●
          </span>
          Discovery ({discoveryCount})
        </span>
        <span className="legend-item">
          <span className="legend-swatch legend-swatch--heldout" aria-hidden="true">
            ◆
          </span>
          Held-out ({heldoutCount})
        </span>
      </div>
    </div>
  );
}

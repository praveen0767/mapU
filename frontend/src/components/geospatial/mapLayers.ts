import type * as maplibregl from 'maplibre-gl';
import type {
  ActiveMarkerMode,
  BoothGeospatialOut,
  BoothOperationalMapItemOut,
  ConstituencyCadreGeospatialOut,
  ConstituencyGeometryOut,
} from './types';

export const OPENFREEMAP_POSITRON_STYLE = 'https://tiles.openfreemap.org/styles/positron';

export const SOURCE_OUTSIDE_MASK = 'mapu-outside-mask';
export const SOURCE_BOUNDARY = 'mapu-constituency-boundary';
export const SOURCE_BOOTH_VERIFIED = 'mapu-booth-verified-points';
export const SOURCE_BOOTH_CANDIDATE = 'mapu-booth-candidate-points';
export const SOURCE_CADRE_PRESENCE = 'mapu-cadre-presence-points';

export const LAYER_OUTSIDE_MASK = 'mapu-outside-mask-fill';
export const LAYER_BOUNDARY_FILL = 'mapu-boundary-fill';
export const LAYER_BOUNDARY_OUTLINE = 'mapu-boundary-outline';
export const LAYER_BOUNDARY_ACCENT = 'mapu-boundary-accent';
export const LAYER_BOOTH_HALO = 'mapu-booth-halo';
export const LAYER_BOOTH_CIRCLES = 'mapu-booth-circles';
export const LAYER_BOOTH_LABELS = 'mapu-booth-labels';
export const LAYER_CANDIDATE_RING = 'mapu-candidate-ring';
export const LAYER_CANDIDATE_DOT = 'mapu-candidate-dot';
export const LAYER_CADRE_RING = 'mapu-cadre-ring';
export const LAYER_CADRE_BADGE = 'mapu-cadre-badge';
export const LAYER_CADRE_LABELS = 'mapu-cadre-count-labels';

function signedRingArea(ring: GeoJSON.Position[]): number {
  let area = 0;
  for (let i = 0; i < ring.length - 1; i++) {
    area += (ring[i + 1][0] - ring[i][0]) * (ring[i + 1][1] + ring[i][1]);
  }
  return area;
}

/**
 * Builds an inverse world mask polygon ("World minus Constituency") so everything
 * outside the active constituency boundary is cleanly hidden behind a solid canvas mask,
 * leaving ONLY the active constituency visible on the map.
 */
export function buildOutsideMaskFeatureCollection(
  geometryData: ConstituencyGeometryOut | null
): GeoJSON.FeatureCollection {
  if (!geometryData || !geometryData.geometry || !geometryData.geometry_valid) {
    return { type: 'FeatureCollection', features: [] };
  }

  // Counter-clockwise outer world ring
  const worldRing: GeoJSON.Position[] = [
    [-180, -85],
    [180, -85],
    [180, 85],
    [-180, 85],
    [-180, -85],
  ];

  const holes: GeoJSON.Position[][] = [];
  const geom = geometryData.geometry;
  const outerRings =
    geom.type === 'Polygon'
      ? [geom.coordinates[0]]
      : geom.coordinates.map((poly) => poly[0]);

  for (const ring of outerRings) {
    if (!ring || ring.length < 4) continue;
    // Ensure hole has opposite winding (clockwise) from the CCW world ring
    const oriented = signedRingArea(ring) > 0 ? ring : [...ring].reverse();
    holes.push(oriented);
  }

  if (holes.length === 0) {
    return { type: 'FeatureCollection', features: [] };
  }

  return {
    type: 'FeatureCollection',
    features: [
      {
        type: 'Feature',
        id: 'outside-mask',
        geometry: {
          type: 'Polygon',
          coordinates: [worldRing, ...holes],
        },
        properties: { role: 'outside-mask' },
      },
    ],
  };
}

export function buildBoundaryFeatureCollection(
  geometryData: ConstituencyGeometryOut | null
): GeoJSON.FeatureCollection {
  if (!geometryData || !geometryData.geometry || !geometryData.geometry_valid) {
    return { type: 'FeatureCollection', features: [] };
  }
  return {
    type: 'FeatureCollection',
    features: [
      {
        type: 'Feature',
        id: geometryData.constituency_id,
        geometry: geometryData.geometry,
        properties: {
          id: geometryData.constituency_id,
          constituency_code: geometryData.constituency_code,
          constituency_name: geometryData.constituency_name,
          feature_id: geometryData.feature_id || '',
          verification_status: geometryData.verification_status,
        },
      },
    ],
  };
}

function extractBoothShortNumber(code: string): string {
  const m = code.match(/(\d+)$/);
  return m ? String(Number(m[1])) : code;
}

export function buildVerifiedBoothFeatureCollection(
  booths: BoothGeospatialOut[],
  operationalByBoothId: Record<string, BoothOperationalMapItemOut>
): GeoJSON.FeatureCollection {
  const features: GeoJSON.Feature[] = [];
  for (const b of booths) {
    if (
      b.coordinate_status !== 'verified' ||
      b.longitude === null ||
      b.latitude === null ||
      !b.geometry
    ) {
      continue;
    }
    const op = operationalByBoothId[b.booth_id];
    features.push({
      type: 'Feature',
      id: b.booth_id,
      geometry: {
        type: 'Point',
        coordinates: [b.longitude, b.latitude],
      },
      properties: {
        id: b.booth_id,
        booth_id: b.booth_id,
        booth_code: b.booth_code,
        booth_num: extractBoothShortNumber(b.booth_code),
        polling_station_name: b.polling_station_name,
        coordinate_status: b.coordinate_status,
        within_boundary: b.within_constituency_boundary === false ? 0 : 1,
        operational_state: op?.operational_state || 'no_operational_data',
        assigned_references: op?.assigned_references ?? 0,
        submitted_v1: op?.submitted_v1 ?? 0,
        submitted_v2: op?.submitted_v2 ?? 0,
        visit_1_pct: op?.visit_1_pct ?? -1,
        visit_2_pct: op?.visit_2_pct ?? -1,
        overall_pct: op?.overall_completion_pct ?? -1,
        male_count: b.voter_summary?.male_count ?? 0,
        female_count: b.voter_summary?.female_count ?? 0,
        total_voters: b.voter_summary?.total_voters ?? 0,
      },
    });
  }
  return { type: 'FeatureCollection', features };
}

export function buildCadrePresenceFeatureCollection(
  cadreData: ConstituencyCadreGeospatialOut | null | undefined
): GeoJSON.FeatureCollection {
  const features: GeoJSON.Feature[] = [];
  for (const b of cadreData?.booths || []) {
    if (
      b.coordinate_status !== 'verified' ||
      b.longitude === null ||
      b.latitude === null ||
      b.cadre_count <= 0
    ) {
      continue;
    }
    features.push({
      type: 'Feature',
      id: b.booth_id,
      geometry: {
        type: 'Point',
        coordinates: [b.longitude, b.latitude],
      },
      properties: {
        id: b.booth_id,
        booth_id: b.booth_id,
        booth_code: b.booth_code,
        booth_num: String(b.booth_number),
        cadre_count: b.cadre_count,
        villages: b.villages.join(', '),
      },
    });
  }
  return { type: 'FeatureCollection', features };
}

export function getCadreBadgeColorExpression(): maplibregl.ExpressionSpecification {
  return ['step', ['get', 'cadre_count'], '#7C3AED', 5, '#6D28D9', 15, '#4C1D95'];
}

export function getCadreBadgeRadiusExpression(): maplibregl.ExpressionSpecification {
  return ['step', ['get', 'cadre_count'], 8, 5, 9, 15, 10.5];
}

export function cadreDensityColor(count: number): string {
  if (count >= 15) return '#4C1D95';
  if (count >= 5) return '#6D28D9';
  return '#7C3AED';
}

export function buildCandidateBoothFeatureCollection(
  booths: BoothGeospatialOut[],
  previewPin: { boothId: string; boothCode: string; longitude: number; latitude: number } | null
): GeoJSON.FeatureCollection {
  const features: GeoJSON.Feature[] = [];
  const seen = new Set<string>();

  if (previewPin) {
    seen.add(previewPin.boothId);
    features.push({
      type: 'Feature',
      id: previewPin.boothId,
      geometry: {
        type: 'Point',
        coordinates: [previewPin.longitude, previewPin.latitude],
      },
      properties: {
        id: previewPin.boothId,
        booth_id: previewPin.boothId,
        booth_code: previewPin.boothCode,
        is_preview: 1,
      },
    });
  }

  for (const b of booths) {
    if (seen.has(b.booth_id) || !b.candidate) continue;
    features.push({
      type: 'Feature',
      id: b.booth_id,
      geometry: {
        type: 'Point',
        coordinates: [b.candidate.longitude, b.candidate.latitude],
      },
      properties: {
        id: b.booth_id,
        booth_id: b.booth_id,
        booth_code: b.booth_code,
        is_preview: 0,
      },
    });
  }
  return { type: 'FeatureCollection', features };
}

export function getMarkerColorExpression(
  mode: ActiveMarkerMode
): maplibregl.ExpressionSpecification {
  if (mode === 'quality') {
    return ['case', ['==', ['get', 'within_boundary'], 0], '#DC2626', '#059669'];
  }
  if (mode === 'visit_1' || mode === 'visit_2' || mode === 'overall') {
    const prop =
      mode === 'visit_1' ? 'visit_1_pct' : mode === 'visit_2' ? 'visit_2_pct' : 'overall_pct';
    return [
      'case',
      ['<', ['get', prop], 0],
      '#0B1F49',
      ['>=', ['get', prop], 75],
      '#059669',
      ['>=', ['get', prop], 25],
      '#2563EB',
      ['>', ['get', prop], 0],
      '#D97706',
      '#64748B',
    ];
  }
  // Operational coverage mode (clear navy pins even before assignments start, distinct status hues)
  return [
    'match',
    ['get', 'operational_state'],
    'completed',
    '#059669',
    'in_progress',
    '#2563EB',
    'assigned',
    '#D97706',
    'unassigned',
    '#475569',
    '#0B1F49',
  ];
}

export function getConstrainedMaxBounds(
  bbox: [number, number, number, number] | null | undefined
): [[number, number], [number, number]] | null {
  if (!bbox || bbox.length !== 4) return null;
  const [minLon, minLat, maxLon, maxLat] = bbox;
  const padLon = Math.max((maxLon - minLon) * 0.22, 0.02);
  const padLat = Math.max((maxLat - minLat) * 0.22, 0.02);
  return [
    [minLon - padLon, minLat - padLat],
    [maxLon + padLon, maxLat + padLat],
  ];
}

export function fitConstituencyBounds(
  map: maplibregl.Map,
  bbox: [number, number, number, number] | null | undefined,
  animate = true
): boolean {
  if (!bbox || bbox.length !== 4) return false;
  const [minLon, minLat, maxLon, maxLat] = bbox;
  if (
    !Number.isFinite(minLon) ||
    !Number.isFinite(minLat) ||
    !Number.isFinite(maxLon) ||
    !Number.isFinite(maxLat) ||
    minLon < -180 ||
    maxLon > 180 ||
    minLat < -90 ||
    maxLat > 90 ||
    minLon >= maxLon ||
    minLat >= maxLat
  ) {
    return false;
  }
  map.fitBounds(
    [
      [minLon, minLat],
      [maxLon, maxLat],
    ],
    {
      padding: { top: 36, bottom: 36, left: 36, right: 36 },
      maxZoom: 13.8,
      duration: animate ? 450 : 0,
    }
  );
  return true;
}

export function operationalStateLabel(state: string): string {
  switch (state) {
    case 'completed':
      return 'Completed';
    case 'in_progress':
      return 'Work in Progress';
    case 'assigned':
      return 'Assigned (Pending)';
    case 'unassigned':
      return 'Unassigned';
    default:
      return 'No Operational Data';
  }
}

export function operationalStateColor(state: string): string {
  switch (state) {
    case 'completed':
      return '#059669';
    case 'in_progress':
      return '#2563EB';
    case 'assigned':
      return '#D97706';
    case 'unassigned':
      return '#475569';
    default:
      return '#0B1F49';
  }
}

/**
 * Resolves the same marker colour used by MapLibre for a booth in the active
 * analytical/colour-grading mode, for use in lists and legends.
 */
export function getBoothMarkerColor(
  mode: ActiveMarkerMode,
  booth: BoothGeospatialOut,
  operational: BoothOperationalMapItemOut | undefined
): string {
  if (mode === 'quality') {
    return booth.within_constituency_boundary === false ? '#DC2626' : '#059669';
  }
  if (mode === 'visit_1' || mode === 'visit_2' || mode === 'overall') {
    const pct =
      mode === 'visit_1'
        ? operational?.visit_1_pct
        : mode === 'visit_2'
          ? operational?.visit_2_pct
          : operational?.overall_completion_pct;
    if (pct === null || pct === undefined || pct < 0) return '#0B1F49';
    if (pct >= 75) return '#059669';
    if (pct >= 25) return '#2563EB';
    if (pct > 0) return '#D97706';
    return '#64748B';
  }
  return operationalStateColor(operational?.operational_state || 'no_operational_data');
}

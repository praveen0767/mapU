export type CoordinateStatus = 'unavailable' | 'candidate' | 'verified' | 'rejected';
export type BoundaryVerificationStatus = 'verified' | 'provisional' | 'unverified' | 'unavailable';
export type BoothOperationalState =
  | 'no_operational_data'
  | 'unassigned'
  | 'assigned'
  | 'in_progress'
  | 'completed';

export interface ConstituencyGeometryOut {
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  feature_id: string | null;
  geometry_type: string | null;
  srid: number;
  geometry: GeoJSON.Polygon | GeoJSON.MultiPolygon | null;
  bbox: [number, number, number, number] | null;
  center: [number, number] | null;
  verification_status: BoundaryVerificationStatus;
  source: string | null;
  source_reference: string | null;
  source_license: string | null;
  geometry_valid: boolean;
  validation_issues: string[];
  verified_at: string | null;
  updated_at: string | null;
}

export interface BoothCandidateCoordinateOut {
  longitude: number;
  latitude: number;
  source: string | null;
  source_reference: string | null;
  submitted_by_name: string | null;
  submitted_at: string | null;
  within_constituency_boundary: boolean | null;
}

export interface BoothVoterSummaryOut {
  total_voters: number;
  male_count: number;
  female_count: number;
  other_count: number;
  male_voter_names: string[];
  female_voter_names: string[];
}

export interface BoothVoterListItemOut {
  id: string;
  serial_number: number;
  full_name: string;
  gender: string | null;
  age: number | null;
  relative_name: string | null;
  house_no: string | null;
}

export interface BoothVoterListOut {
  booth_id: string;
  booth_code: string;
  polling_station_name: string;
  total: number;
  male_count: number;
  female_count: number;
  limit: number;
  offset: number;
  items: BoothVoterListItemOut[];
}

export interface CadreGeospatialMemberOut {
  id: string;
  serial_number: number;
  full_name: string;
  village: string;
  phone_number: string;
  source_reference: string | null;
  updated_at: string;
}

export interface BoothCadreGeospatialOut {
  booth_id: string;
  booth_code: string;
  booth_number: number;
  polling_station_name: string;
  booth_short: string;
  longitude: number | null;
  latitude: number | null;
  coordinate_status: CoordinateStatus;
  within_constituency_boundary: boolean | null;
  cadre_count: number;
  villages: string[];
  cadres: CadreGeospatialMemberOut[];
}

export interface ConstituencyCadreGeospatialOut {
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  generated_at: string;
  total_cadres: number;
  booths_with_cadres: number;
  mapped_booths: number;
  unmapped_booths: number;
  villages: string[];
  booths: BoothCadreGeospatialOut[];
}

export interface BoothGeospatialOut {
  booth_id: string;
  constituency_id: string;
  constituency_code: string;
  booth_code: string;
  polling_station_name: string;
  booth_short: string;
  status: string;
  geometry_type: string;
  srid: number;
  geometry: GeoJSON.Point | null;
  longitude: number | null;
  latitude: number | null;
  coordinate_status: CoordinateStatus;
  coordinate_source: string | null;
  source_reference: string | null;
  booth_source_reference: string | null;
  within_constituency_boundary: boolean | null;
  candidate: BoothCandidateCoordinateOut | null;
  voter_summary?: BoothVoterSummaryOut;
  review_notes: string | null;
  verified_by_name: string | null;
  verified_at: string | null;
  updated_at: string | null;
}

export interface ConstituencyBoothsGeospatialOut {
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  total_booths: number;
  verified_count: number;
  candidate_count: number;
  unavailable_count: number;
  rejected_count: number;
  booths: BoothGeospatialOut[];
}

export interface BoothOperationalMapItemOut {
  booth_id: string;
  booth_code: string;
  polling_station_name: string;
  booth_short: string;
  operational_state: BoothOperationalState;
  total_references: number;
  unassigned_references: number;
  assigned_references: number;
  pending_assignments: number;
  declined_assignments: number;
  draft_visits: number;
  submitted_v1: number;
  eligible_v2: number;
  submitted_v2: number;
  visit_1_pct: number | null;
  visit_2_pct: number | null;
  overall_completion_pct: number | null;
  data_availability: 'available' | 'no_records';
  last_activity_at: string | null;
}

export interface ConstituencyElectorAggregateOut {
  available: boolean;
  geographic_level: 'constituency';
  roll_year: number | null;
  roll_type: string | null;
  publication_date: string | null;
  total_electors: number | null;
  male_electors: number | null;
  female_electors: number | null;
  third_gender_electors: number | null;
  publisher: string | null;
  source_url: string | null;
  verification_status: string | null;
  note: string;
}

export interface ConstituencyOperationalMapOut {
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  generated_at: string;
  period_start: string | null;
  period_end: string | null;
  total_booths: number;
  assigned_booths: number;
  unassigned_booths: number;
  booths_in_progress: number;
  completed_booths: number;
  no_data_booths: number;
  total_references: number;
  assigned_references: number;
  pending_assignments: number;
  declined_assignments: number;
  draft_visits: number;
  submitted_v1: number;
  eligible_v2: number;
  submitted_v2: number;
  visit_1_completion_pct: number | null;
  visit_2_completion_pct: number | null;
  overall_completion_pct: number | null;
  elector_summary: ConstituencyElectorAggregateOut;
  booths: BoothOperationalMapItemOut[];
}

export interface DuplicateCoordinateGroupOut {
  longitude: number;
  latitude: number;
  booth_codes: string[];
}

export interface GeographicQualityOut {
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  generated_at: string;
  postgis_available: boolean;
  storage_mode: string;
  boundary_verification_status: BoundaryVerificationStatus;
  boundary_source: string | null;
  boundary_valid: boolean;
  boundary_issues: string[];
  total_booths: number;
  verified_coordinates: number;
  candidate_coordinates: number;
  unavailable_coordinates: number;
  rejected_coordinates: number;
  coordinate_completeness_pct: number | null;
  duplicate_coordinate_groups: DuplicateCoordinateGroupOut[];
  outside_boundary_booths: string[];
  missing_source_metadata_booths: string[];
  missing_location_booth_codes: string[];
  source_freshness_at: string | null;
  limitations: string[];
}

export interface MapLayerLegendItemOut {
  label: string;
  color: string;
  shape: 'polygon' | 'circle' | 'ring' | 'dashed';
}

export interface MapLayerConfigOut {
  layer_id: string;
  code: string;
  title: string;
  description: string;
  geographic_level: 'constituency' | 'booth';
  default_visible: boolean;
  available: boolean;
  feature_count: number;
  attributes: string[];
  unavailable_reason: string | null;
  legend: MapLayerLegendItemOut[];
}

export interface ConstituencyLayersOut {
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  generated_at: string;
  layers: MapLayerConfigOut[];
}

export type ActiveMarkerMode = 'operational' | 'visit_1' | 'visit_2' | 'overall' | 'quality';

export interface LayerVisibilityState {
  constituency_boundary: boolean;
  polling_station_markers: boolean;
  operational_coverage: boolean;
  visit_progression: boolean;
  elector_aggregates: boolean;
  data_quality: boolean;
  cadre_locations: boolean;
}

export interface HoveredFeatureInfo {
  kind: 'booth' | 'candidate' | 'constituency' | 'cadre';
  x: number;
  y: number;
  containerWidth?: number;
  containerHeight?: number;
  booth?: BoothGeospatialOut;
  operational?: BoothOperationalMapItemOut;
  constituency?: ConstituencyGeometryOut;
  cadre?: BoothCadreGeospatialOut;
}

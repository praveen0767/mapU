export type RoleCode =
  | 'ADMIN'
  | 'RESEARCHER'
  | 'CANDIDATE'
  | 'COORDINATOR'
  | 'FIELD_WORKER'
  | 'AUDITOR';

export type QuestionType =
  | 'single_choice'
  | 'multiple_choice'
  | 'yes_no'
  | 'numeric'
  | 'short_structured';

export type VisitStage = 'visit_1' | 'visit_2' | 'both';

export interface ScopeSummary {
  id: string;
  constituency_id: string;
  booth_id: string | null;
  expires_at: string | null;
}

export interface Principal {
  id: string;
  email: string | null;
  username?: string | null;
  display_name: string;
  status: string;
  must_change_password?: boolean;
  roles: RoleCode[];
  permissions: string[];
  scopes: ScopeSummary[];
  mfa_enabled: boolean;
  mfa_verified: boolean;
}

export interface SessionOut {
  session_id: string;
  expires_at: string;
  mfa_verified: boolean;
  user: Principal;
}

export interface LoginResponse {
  mfa_required: boolean;
  user: Principal;
}

export interface UserAccount {
  id: string;
  email: string;
  display_name: string;
  status: 'pending' | 'active' | 'deactivated';
  created_at: string;
  updated_at: string;
  roles: RoleCode[];
}

export interface UserListOut {
  items: UserAccount[];
  total: number;
  limit: number;
  offset: number;
}

export interface Constituency {
  id: string;
  code: string;
  name: string;
  status: 'active' | 'inactive';
  source_reference: string | null;
  created_at: string;
  updated_at: string;
}

export interface Booth {
  id: string;
  constituency_id: string;
  code: string;
  display_name: string;
  status: 'active' | 'inactive';
  source_reference: string | null;
  created_at: string;
  updated_at: string;
}

export interface QuestionOption {
  id?: string;
  option_code: string;
  option_label: string;
  display_order: number;
}

export interface Question {
  id?: string;
  question_key: string;
  prompt_text: string;
  question_type: QuestionType;
  visit_stage: VisitStage;
  display_order: number;
  is_required: boolean;
  validation_rules: Record<string, unknown> | null;
  options: QuestionOption[];
}

export interface FamilyAnswerInput {
  question_id: string;
  elector_id: string | null;
  option_ids: string[];
  yes_no_value: boolean | null;
  numeric_value: number | null;
  text_value: string | null;
}

export interface FamilyAnswerOut extends FamilyAnswerInput {}

export interface WorkflowConfig {
  workflow_mode: 'single_visit' | 'two_visit';
  visit_count: 1 | 2;
  active_visit_stage: 'visit_1';
  required_visit_stages: string[];
  requires_visit_2: boolean;
  final_submission_stage: 'visit_1' | 'visit_2';
}

export interface SurveyVersionSummary {
  id: string;
  code: string;
  version_number: number;
  title: string;
  description: string | null;
  status: 'draft' | 'in_review' | 'published' | 'retired';
  created_by: string;
  submitted_for_review_at: string | null;
  published_by: string | null;
  published_at: string | null;
  created_at: string;
  updated_at: string;
  question_count: number;
  workflow?: WorkflowConfig | null;
}

export interface SurveyVersionDetail extends SurveyVersionSummary {
  questions: Question[];
}

export interface QuestionnaireValidation {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

export interface HouseholdReference {
  id: string;
  booth_id: string;
  reference_code: string;
  status: 'available' | 'assigned' | 'in_progress' | 'completed' | 'declined' | 'inactive';
  is_synthetic: boolean;
  created_at: string;
  updated_at: string;
}

export interface Assignment {
  id: string;
  household_reference_id: string;
  reference_code: string | null;
  booth_id: string;
  booth_code: string | null;
  booth_short?: string | null;
  elector_id?: string | null;
  elector_serial?: number | null;
  elector_name?: string | null;
  elector_address?: string | null;
  short_address?: string | null;
  field_worker_id: string;
  field_worker_name: string | null;
  assigned_by: string;
  status: string;
  valid_from: string;
  valid_to: string | null;
  created_at: string;
  updated_at: string;
  consent_outcome: 'granted' | 'declined' | null;
  visit1_status: 'draft' | 'submitted' | null;
  visit2_status: 'draft' | 'submitted' | null;
}

export interface FieldWorkerOption {
  id: string;
  display_name: string;
  email: string;
}

export interface ConsentVersion {
  id: string;
  version: string;
  locale: string;
  title: string;
  notice_text: string;
  content_hash: string;
  approved_at: string;
}

export interface AnswerPayload {
  question_id: string;
  option_ids: string[];
  yes_no_value: boolean | null;
  numeric_value: number | null;
  text_value: string | null;
}

export interface VisitDetail {
  id: string;
  household_reference_id: string;
  reference_code: string | null;
  booth_id?: string | null;
  booth_code?: string | null;
  booth_name?: string | null;
  booth_short?: string | null;
  elector_id?: string | null;
  elector_serial?: number | null;
  elector_name?: string | null;
  elector_address?: string | null;
  short_address?: string | null;
  assignment_id: string;
  survey_version_id: string;
  consent_version_id: string;
  respondent_name: string | null;
  respondent_name_consent_at: string | null;
  visit_number: 1 | 2;
  status: 'draft' | 'submitted';
  version_lock: number;
  consented_at: string;
  started_at: string;
  last_saved_at: string;
  submitted_at: string | null;
  answers: AnswerPayload[];
  workflow_mode?: 'single_visit' | 'two_visit';
  visit_count?: 1 | 2;
  requires_visit_2?: boolean;
}

export interface VisitSubmitReceipt {
  visit_id: string;
  household_reference_id: string;
  visit_number: 1 | 2;
  status: string;
  survey_version_id: string;
  submitted_at: string;
  workflow_mode?: 'single_visit' | 'two_visit';
  visit_count?: 1 | 2;
  requires_visit_2?: boolean;
  assignment_completed?: boolean;
}

export interface SubmissionSummary {
  visit_id: string;
  household_reference_id: string;
  reference_code: string;
  booth_id: string;
  booth_code: string;
  assignment_id: string;
  field_worker_id: string;
  survey_version_id: string;
  survey_title: string;
  survey_version_number: number;
  visit_number: 1 | 2;
  status: 'draft' | 'submitted';
  started_at: string;
  last_saved_at: string;
  submitted_at: string | null;
  next_action: string;
  workflow_mode?: 'single_visit' | 'two_visit';
  requires_visit_2?: boolean;
  elector_name?: string | null;
  short_address?: string | null;
}

export interface AuditEvent {
  id: string;
  actor_user_id: string | null;
  action: string;
  target_type: string;
  target_id: string | null;
  outcome: string;
  request_id: string | null;
  occurred_at: string;
}

export interface AuditEventList {
  items: AuditEvent[];
  total: number;
  limit: number;
  offset: number;
}

export interface SuppressionMetadata {
  min_cell_size: number;
  policy_version: string;
  policy_status: string;
  complementary_suppression: boolean;
  suppressed_cell_count: number;
}

export interface MetricDefinition {
  metric_id: string;
  domain: string;
  label: string;
  definition: string;
  numerator_label: string;
  denominator_label: string;
  unit: string;
}

export interface MetricValue {
  metric_id: string;
  numerator: number | null;
  denominator: number | null;
  ratio: number | null;
  definition: string;
  period_start: string | null;
  period_end: string | null;
  calculated_at: string;
  suppressed: boolean;
  suppression_reason: string | null;
}

export interface BoothCoverage {
  booth_id: string;
  booth_code: string;
  metrics: MetricValue[];
}

export interface OperationalCoverageResponse {
  constituency_id: string | null;
  period_start: string | null;
  period_end: string | null;
  summary_metrics: MetricValue[];
  items: BoothCoverage[];
  total_booths: number;
  limit: number;
  offset: number;
  suppression: SuppressionMetadata | null;
  limitations: string;
}

export interface IssueCategoryCount {
  category_code: string;
  category_label: string;
  count: number | null;
  share: number | null;
  suppressed: boolean;
  suppression_reason: string | null;
  comparison_count: number | null;
  comparison_share: number | null;
  period_delta_pp: number | null;
}

export interface QuestionIssueDistribution {
  survey_version_id: string;
  survey_code: string;
  survey_version_number: number;
  survey_title: string;
  question_id: string;
  question_key: string;
  prompt_text: string;
  question_type: string;
  visit_stage: string;
  source_reference?: string;
  total_responses: number | null;
  total_suppressed: boolean;
  suppression_reason: string | null;
  categories: IssueCategoryCount[];
}

export interface CommunityIssuesResponse {
  constituency_id: string | null;
  booth_id: string | null;
  survey_version_id: string | null;
  period_start: string | null;
  period_end: string | null;
  compare_start: string | null;
  compare_end: string | null;
  calculated_at: string;
  items: QuestionIssueDistribution[];
  suppression: SuppressionMetadata;
  limitations: string;
}

export interface InsightItem {
  insight_id: string;
  category: string;
  description: string;
  metric_ids: string[];
  numerator: number;
  denominator: number;
  constituency_id: string | null;
  booth_id: string | null;
  period_start: string | null;
  period_end: string | null;
  calculated_at: string;
  evidence_refs: string[];
  data_quality_note: string;
}

export interface InsightsResponse {
  constituency_id: string | null;
  booth_id: string | null;
  period_start: string | null;
  period_end: string | null;
  calculated_at: string;
  items: InsightItem[];
  suppression: SuppressionMetadata;
}

export interface HistoricalEventSummary {
  election_year: number;
  election_type: string;
  title: string;
  total_electors: number | null;
  total_votes_polled: number | null;
  turnout_pct: number | null;
  constituency_aggregate_status: 'available' | 'partial' | 'unavailable';
  booth_level_status: 'available' | 'unavailable';
  booth_level_reason: string;
  source_reference: string;
  source_sha256: string | null;
}

export interface HistoricalContextResponse {
  status: 'available' | 'unavailable';
  reason: string;
  constituency_id: string | null;
  booth_id: string | null;
  source_reference: string | null;
  source_sha256: string | null;
  election_year: number | null;
  election_type: string | null;
  observation_period: string | null;
  constituency_aggregate_status?: 'available' | 'partial' | 'unavailable';
  booth_level_status?: 'available' | 'unavailable';
  historical_events?: HistoricalEventSummary[];
}

export interface ElectorSummaryItem {
  summary_id: string;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  roll_year: number;
  roll_type: 'draft' | 'final';
  publication_date: string | null;
  total_electors: number;
  male_electors: number;
  female_electors: number;
  third_gender_electors: number;
  male_share: number | null;
  female_share: number | null;
  third_gender_share: number | null;
  publisher: string;
  source_url: string;
  source_sha256: string;
  retrieval_date: string;
  verification_status: 'verified' | 'provisional' | 'unverified';
}

export interface ElectorSummaryResponse {
  status: 'available' | 'unavailable';
  constituency_id: string | null;
  roll_year: number | null;
  roll_type: 'draft' | 'final' | null;
  latest: ElectorSummaryItem | null;
  snapshots: ElectorSummaryItem[];
  limitations: string;
}

export type AvailabilityState = 'available' | 'partial' | 'unavailable';

export interface ConstituencyOperationalSummary {
  household_references_total: number;
  assignments_total: number;
  active_assignments: number;
  booths_with_active_assignments: number;
  visits_submitted: number;
  activity_status: 'no_records' | 'records_present';
}

export interface ConstituencyOverviewItem {
  constituency_id: string;
  code: string;
  name: string;
  status: string;
  source_reference: string | null;
  booth_count: number;
  active_booth_count: number;
  booths_with_source_reference: number;
  booths_with_verified_coordinates: number;
  coordinate_status: AvailabilityState;
  registry_last_updated_at: string | null;
  elector_summary: ElectorSummaryItem | null;
  elector_geographic_level: 'constituency';
  booth_level_elector_status: AvailabilityState;
  historical_event_years: number[];
  booth_level_history_status: AvailabilityState;
  operational: ConstituencyOperationalSummary;
  unavailable_fields: string[];
}

export interface ConstituencyOverviewResponse {
  status: 'available' | 'unavailable';
  generated_at: string;
  items: ConstituencyOverviewItem[];
  limitations: string;
}

export interface BoothRegistryItem {
  booth_id: string;
  constituency_id: string;
  constituency_code: string;
  code: string;
  display_name: string;
  booth_short?: string;
  elector_count?: number;
  status: string;
  source_reference: string | null;
  verification_status: 'source_referenced' | 'unreferenced';
  coordinate_status: 'unavailable' | 'verified';
  updated_at: string;
}

export interface BoothRegistrySummary {
  total: number;
  active: number;
  with_source_reference: number;
  without_source_reference: number;
  with_verified_coordinates: number;
  without_verified_coordinates: number;
  total_electors?: number;
}

export interface BoothRegistryResponse {
  items: BoothRegistryItem[];
  total: number;
  limit: number;
  offset: number;
  summary: BoothRegistrySummary;
  sort: string;
  unavailable_fields: string[];
}

export interface DatasetProvenance {
  source_urls: string[];
  source_sha256: string[];
  authority: string | null;
  revision: string | null;
}

export interface DatasetStatus {
  dataset_id: string;
  name: string;
  geographic_level: string;
  table: string;
  record_count: number;
  status: 'available' | 'partial' | 'unavailable' | 'no_records';
  verification_status: 'verified' | 'source_referenced' | 'provisional' | 'not_applicable';
  last_updated_at: string | null;
  age_days: number | null;
  provenance: DatasetProvenance;
  warnings: string[];
}

export interface DataSourceStatusResponse {
  generated_at: string;
  datasets: DatasetStatus[];
  warning_count: number;
  import_pipeline: string;
  freshness_policy: string;
}

export interface AccessHealth {
  users_total: number;
  users_active: number;
  users_deactivated: number;
  users_pending: number;
  mfa_enabled_users: number;
  active_sessions: number;
  role_assignments: Record<string, number>;
  users_without_active_role: number;
}

export interface AuditHealth {
  events_total: number;
  events_last_24h: number;
  non_success_events_last_24h: number;
  top_actions_last_7d: Record<string, number>;
  audit_log_mutation_endpoints: 'none';
}

export interface PolicyStatus {
  policy: string;
  version: string;
  value: string;
  status: string;
  approved: boolean;
  note: string;
}

export interface GovernanceSummaryResponse {
  generated_at: string;
  access: AccessHealth;
  audit: AuditHealth;
  policies: PolicyStatus[];
  dataset_warning_count: number;
  open_items: string[];
}

export type ImportDatasetType = 'booth_registry' | 'elector_summary';
export type ImportBatchStatus =
  | 'UPLOADED'
  | 'INSPECTING'
  | 'VALIDATING'
  | 'VALIDATION_FAILED'
  | 'READY_FOR_APPROVAL'
  | 'APPROVED'
  | 'IMPORTING'
  | 'COMPLETED'
  | 'FAILED'
  | 'ROLLED_BACK';

export interface ImportBatchOut {
  id: string;
  dataset_type: ImportDatasetType;
  constituency_id: string | null;
  source_authority: string;
  source_revision: string;
  source_url: string | null;
  source_sha256: string;
  filename: string;
  status: ImportBatchStatus;
  rows_received: number;
  rows_accepted: number;
  rows_rejected: number;
  duplicate_rows: number;
  missing_required: number;
  invalid_references: number;
  validation_errors: string[];
  reconciliation_note: string | null;
  created_by: string | null;
  approved_by: string | null;
  created_at: string;
  completed_at: string | null;
  rolled_back_at: string | null;
}

export interface ImportBatchListOut {
  items: ImportBatchOut[];
  total: number;
  limit: number;
  offset: number;
}

export interface ImportQualitySummaryOut {
  total_batches: number;
  completed_batches: number;
  failed_batches: number;
  pending_approval_batches: number;
  rolled_back_batches: number;
  last_completed_at: string | null;
  last_completed_dataset: string | null;
  last_completed_revision: string | null;
  recent_batches: ImportBatchOut[];
}

export interface UserSessionItem {
  id: string;
  mfa_verified: boolean;
  device_label: string;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  revoked_at: string | null;
  is_active: boolean;
  is_current: boolean;
}

export interface KnowledgeDocumentItem {
  path: string;
  title: string;
  category: string;
  file_present: boolean;
  size_bytes: number;
  qdrant_indexed: boolean;
  collection: string;
}

export interface KnowledgeDocumentsResponse {
  rag_status: string;
  rag_operational: boolean;
  qdrant_reachable: boolean;
  collection: string;
  points_count: number;
  embedding_model: string;
  documents: KnowledgeDocumentItem[];
}

export interface DriveIntegrationStatus {
  configured: boolean;
  status: 'pending_configuration' | 'configured';
  message: string;
}

export interface ReportPreview {
  constituency_code: string;
  constituency_name: string;
  scope_label: string;
  period_start: string | null;
  period_end: string | null;
  generated_at: string;
  worksheet_names: string[];
  operational: OperationalCoverageResponse;
  community_issues: CommunityIssuesResponse;
  insights: InsightsResponse;
  historical_context: HistoricalContextResponse;
  drive_status: DriveIntegrationStatus;
}

export interface GappaPageContext {
  route: string;
  module: string;
  constituency_id?: string | null;
  booth_id?: string | null;
  survey_version_id?: string | null;
  period_start?: string | null;
  period_end?: string | null;
  scope_label?: string | null;
}

export interface GappaMetricItem {
  metric_id: string;
  label: string;
  value: number | null;
  unit: string;
  numerator: number | null;
  denominator: number | null;
  status: 'available' | 'partial' | 'suppressed' | 'unavailable' | 'denied';
  period: string | null;
  suppression_reason: string | null;
}

export interface GappaCitationItem {
  evidence_id: string;
  title: string;
  source_type:
    | 'intelligence_metric'
    | 'approved_document'
    | 'historical_context'
    | 'database_registry'
    | 'data_governance';
  metric_id?: string | null;
  section?: string | null;
  source_path?: string | null;
  period?: string | null;
  scope?: string | null;
}

export interface GappaToolTrace {
  tool: string;
  domain: string;
  source: 'postgresql' | 'qdrant' | 'python_intelligence';
  status: 'available' | 'partial' | 'unavailable' | 'denied';
  scope?: string | null;
  records_returned?: number | null;
  retrieved_at: string;
  note?: string | null;
}

export interface GappaUiAction {
  action:
    | 'highlight_geographic_unit'
    | 'set_reporting_period'
    | 'set_map_layer'
    | 'open_metric_details'
    | 'open_evidence_panel'
    | 'open_report_preview';
  entity_id?: string | null;
  layer?: string | null;
}

export interface GappaChatResponse {
  answer: string;
  language: 'en' | 'kok' | 'hi';
  summary: string;
  supporting_metrics: GappaMetricItem[];
  evidence: GappaCitationItem[];
  limitations: string[];
  data_status: 'available' | 'partial' | 'suppressed' | 'unavailable' | 'denied';
  suggested_followups: string[];
  ui_actions: GappaUiAction[];
  tool_trace?: GappaToolTrace[];
  answer_basis?: 'postgresql' | 'qdrant' | 'postgresql+qdrant' | 'model_only';
  provider_mode:
    | 'live_sarvam'
    | 'live_anthropic'
    | 'deterministic_tools_only'
    | 'refused_safety'
    | 'budget_exceeded';
  model_used: string | null;
  soft_budget_alert: boolean;
  generated_at: string;
}

export interface GappaStatus {
  enabled: boolean;
  provider: string;
  provider_configured: boolean;
  llm_provider_configured: boolean;
  embedding_provider_configured: boolean;
  embedding_provider: string;
  embedding_model: string;
  embedding_request_successful: boolean | null;
  model: string;
  retrieval_backend: 'qdrant' | 'local_allowlisted_index';
  qdrant_configured: boolean;
  qdrant_reachable: boolean;
  qdrant_collection: string;
  qdrant_collection_exists: boolean;
  qdrant_points_count: number;
  rag_operational: boolean;
  rag_status:
    | 'operational'
    | 'degraded_unindexed'
    | 'degraded_no_embeddings'
    | 'degraded_embedding_failed'
    | 'unconfigured'
    | 'unreachable';
  translation_configured: boolean;
  supported_languages: Array<'en' | 'kok' | 'hi'>;
  monthly_limit_inr: string;
  soft_alert_inr: string;
}

export interface OpsMetricsOut {
  environment: string;
  metrics: {
    http: { count: number; errors: number; avg_latency_ms: number; max_latency_ms: number };
    gappa: { count: number; errors: number; avg_latency_ms: number; max_latency_ms: number };
    xlsx_export: { count: number; errors: number; avg_latency_ms: number; max_latency_ms: number };
    rag_retrieval: { count: number; errors: number; avg_latency_ms: number; max_latency_ms: number };
  };
  database_pool: Record<string, number | string>;
  gappa_budget: {
    month: string;
    spent_inr: number;
    reserved_inr: number;
    limit_inr: number;
    utilization_pct: number;
  };
  dependencies: {
    qdrant: string;
    ai_provider: string;
  };
}

export interface ReadinessResponse {
  status: string;
  database: string;
  dependencies: {
    database: { status: string };
    qdrant: {
      status: string;
      reachable: boolean;
      collection_exists: boolean;
      points_count: number;
      vector_count: number;
      embedding_provider_configured: boolean;
      embedding_request_successful: boolean | null;
      rag_operational: boolean;
      rag_status: string;
    };
    ai_provider: {
      status: string;
      provider: string;
      llm_configured: boolean;
      embedding_provider: string;
      embedding_model: string;
      embedding_configured: boolean;
      gappa_enabled: boolean;
    };
    config: { status: string; environment: string };
  };
}

export interface PublishedQuestionnaireRef {
  id: string;
  code: string;
  version_number: number;
  title: string;
  status: string;
  published_at: string | null;
}

export interface OperationsBoothAggregate {
  booth_id: string;
  booth_code: string;
  booth_name: string;
  constituency_code: string;
  total_assigned: number;
  submitted_visits: number;
  draft_visits: number;
  visit_1_submitted: number;
  visit_2_submitted: number;
  consent_granted: number;
  consent_declined: number;
  submitted_responses: number;
  last_activity_at: string | null;
}

export interface SurveyorBoothSummary {
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  source_reference: string | null;
  booth_status: string;
  active_questionnaire: {
    id: string;
    code: string;
    version_number: number;
    title: string;
    workflow_mode?: 'single_visit' | 'two_visit';
    visit_count?: 1 | 2;
    requires_visit_2?: boolean;
  } | null;
  assignment_status: string;
  total_electors?: number;
  completed_electors?: number;
  total_interviews: number;
  submitted_visits: number;
  completed_workflows: number;
  pending_workflows: number;
  draft_visits: number;
  declined_consents: number;
  last_activity_at: string | null;
}

export interface SurveyorDraftItem {
  visit_id: string;
  assignment_id: string;
  reference_code: string;
  elector_name?: string | null;
  short_address?: string | null;
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  survey_version_id: string;
  survey_title: string;
  survey_version_number: number;
  visit_number: number;
  answered_count: number;
  total_questions: number;
  version_lock: number;
  last_saved_at: string;
}

export interface SurveyorFollowupItem {
  assignment_id: string;
  reference_code: string;
  elector_name?: string | null;
  short_address?: string | null;
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  visit1_submitted_at: string | null;
}

export interface SurveyorDashboard {
  generated_at: string;
  last_sync_at: string | null;
  constituencies: Array<{ code: string; name: string }>;
  active_questionnaire: {
    id: string;
    code: string;
    version_number: number;
    title: string;
    workflow_mode?: 'single_visit' | 'two_visit';
    visit_count?: 1 | 2;
    requires_visit_2?: boolean;
  } | null;
  assigned_booths_count: number;
  interviews_started: number;
  interviews_completed: number;
  submitted_visits: number;
  draft_interviews: number;
  visit_1_pending: number;
  visit_2_pending: number;
  declined_consents: number;
  failed_submissions_count: number;
  booths: SurveyorBoothSummary[];
  drafts: SurveyorDraftItem[];
  visit_2_followups: SurveyorFollowupItem[];
}

export interface OperationsSummary {
  generated_at: string;
  published_questionnaires_count: number;
  published_questionnaires: PublishedQuestionnaireRef[];
  total_assigned_visits: number;
  pending_assignments: number;
  in_progress_assignments: number;
  completed_assignments: number;
  declined_assignments: number;
  submitted_visits: number;
  draft_visits: number;
  pending_visits: number;
  visit_1_submitted: number;
  visit_1_draft: number;
  visit_1_completion_pct: number | null;
  visit_2_submitted: number;
  visit_2_draft: number;
  visit_2_completion_pct: number | null;
  submitted_responses: number;
  draft_responses: number;
  consent_granted: number;
  consent_declined: number;
  consent_total: number;
  consent_acceptance_pct: number | null;
  failed_or_rejected_events_30d: number;
  synthetic_submissions_count: number;
  data_freshness_at: string | null;
  data_quality_warnings: string[];
  booth_aggregates: OperationsBoothAggregate[];
}

export interface OperationsSubmissionItem {
  visit_id: string;
  household_reference_id: string;
  reference_code: string;
  is_synthetic: boolean;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  elector_name?: string | null;
  respondent_name?: string | null;
  short_address?: string | null;
  assignment_id: string;
  assignment_status: string;
  survey_version_id: string;
  survey_code: string;
  survey_title: string;
  survey_version_number: number;
  visit_number: number;
  status: 'draft' | 'submitted';
  review_status: string;
  consent_outcome: string;
  consent_version: string;
  consented_at: string;
  response_count: number;
  started_at: string;
  last_saved_at: string;
  submitted_at: string | null;
}

export interface OperationsSubmissionList {
  items: OperationsSubmissionItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface OperationsAnswerItem {
  question_id: string;
  question_key: string;
  prompt_text: string;
  question_type: string;
  visit_stage: string;
  display_order: number;
  is_required: boolean;
  selected_option_labels: string[];
  yes_no_value: boolean | null;
  numeric_value: number | null;
  text_value: string | null;
}

export interface OperationsAuditItem {
  id: string;
  action: string;
  target_type: string;
  target_id: string | null;
  outcome: string;
  request_id: string | null;
  created_at: string;
}

export interface OperationsSubmissionDetail {
  visit_id: string;
  household_reference_id: string;
  reference_code: string;
  is_synthetic: boolean;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  elector_name?: string | null;
  respondent_name: string | null;
  short_address?: string | null;
  assignment_id: string;
  assignment_status: string;
  survey_version_id: string;
  survey_code: string;
  survey_title: string;
  survey_version_number: number;
  visit_number: number;
  status: 'draft' | 'submitted';
  review_status: string;
  version_lock: number;
  idempotency_key_present: boolean;
  consent_outcome: string;
  consent_version: string;
  consented_at: string;
  started_at: string;
  last_saved_at: string;
  submitted_at: string | null;
  validation_status: string;
  answered_count: number;
  required_count: number;
  answers: OperationsAnswerItem[];
  audit_history: OperationsAuditItem[];
}

export type CompletionState =
  | 'NOT_STARTED'
  | 'CONSENT_DECLINED'
  | 'CONSENT_GRANTED'
  | 'IN_PROGRESS'
  | 'DRAFT'
  | 'VISIT_1_SUBMITTED'
  | 'VISIT_2_PENDING'
  | 'COMPLETED'
  | 'VALIDATION_FAILED';

export interface VerifiedElectorSummaryRef {
  roll_year: number;
  roll_type: string;
  total_electors: number;
  male_electors: number;
  female_electors: number;
  third_gender_electors: number;
  publisher: string;
  verification_status: string;
}

export interface ConstituencyOperationsOverview {
  generated_at: string;
  constituency_id: string | null;
  constituency_code: string | null;
  constituency_name: string | null;
  state_name: string;
  registered_booths: number;
  assigned_booths: number;
  unassigned_booths: number;
  booths_with_activity: number;
  interviews_started: number;
  submitted_interviews: number;
  draft_interviews: number;
  consent_declined_sessions: number;
  completed_interviews: number;
  visit_1_submitted: number;
  visit_1_completion_pct: number | null;
  visit_2_submitted: number;
  visit_2_completion_pct: number | null;
  overall_operational_coverage_pct: number | null;
  verified_elector_summary?: VerifiedElectorSummaryRef | null;
  data_freshness_at: string | null;
  active_workflow_mode?: 'single_visit' | 'two_visit';
}

export interface BoothOperationRow {
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  state_name: string;
  status: string;
  assigned_surveyors: string[];
  assigned_surveyor_count: number;
  total_electors?: number;
  pending_electors?: number;
  not_available_electors?: number;
  interview_count: number;
  submitted_interviews: number;
  draft_interviews: number;
  consent_granted: number;
  consent_declined: number;
  completed_interviews: number;
  visit_1_submitted: number;
  visit_1_draft: number;
  visit_1_status: string;
  visit_2_submitted: number;
  visit_2_draft: number;
  visit_2_status: string;
  completion_state: CompletionState;
  metadata_verification: 'VERIFIED' | 'SYNTHETIC' | 'UNVERIFIED';
  source_reference: string | null;
  coordinate_availability: 'AVAILABLE' | 'UNAVAILABLE';
  last_activity_at: string | null;
}

export interface BoothOperationsRegistry {
  overview: ConstituencyOperationsOverview;
  items: BoothOperationRow[];
  total: number;
  limit: number;
  offset: number;
}

export interface BoothInterviewItem {
  assignment_id: string;
  household_reference_id: string;
  reference_code: string;
  elector_id?: string | null;
  elector_serial?: number | null;
  elector_name?: string | null;
  elector_address?: string | null;
  short_address?: string | null;
  is_synthetic: boolean;
  assignment_status: string;
  questionnaire_code: string | null;
  questionnaire_title: string | null;
  questionnaire_version: number | null;
  consent_status: 'granted' | 'declined' | 'pending';
  consent_recorded_at: string | null;
  visit_1_id: string | null;
  visit_1_state: 'NOT_STARTED' | 'DRAFT' | 'SUBMITTED';
  visit_2_id: string | null;
  visit_2_state: 'NOT_STARTED' | 'DRAFT' | 'SUBMITTED';
  submission_status: string;
  completion_state: CompletionState;
  latest_visit_id: string | null;
  submitted_at: string | null;
  last_activity_at: string;
}

export interface BoothOperationAnalytics {
  started: number;
  submitted: number;
  pending: number;
  declined: number;
  draft: number;
  completed: number;
  visit_1_submitted: number;
  visit_2_submitted: number;
  visit_1_completion_pct: number | null;
  visit_2_completion_pct: number | null;
}

export interface BoothOperationDetail {
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  state_name: string;
  status: string;
  source_reference: string | null;
  metadata_verification: 'VERIFIED' | 'SYNTHETIC' | 'UNVERIFIED';
  geography_verification: string;
  coordinate_availability: 'AVAILABLE' | 'UNAVAILABLE';
  assigned_surveyors: string[];
  assigned_surveyor_count: number;
  completion_state: CompletionState;
  last_activity_at: string | null;
  analytics: BoothOperationAnalytics;
  interviews: BoothInterviewItem[];
}

export interface InterviewVisitDetail {
  visit_id: string;
  visit_number: number;
  status: string;
  survey_version_id: string;
  survey_code: string;
  survey_title: string;
  survey_version_number: number;
  version_lock: number;
  idempotency_key_present: boolean;
  started_at: string;
  last_saved_at: string;
  submitted_at: string | null;
  validation_status: string;
  answered_count: number;
  required_count: number;
  answers: OperationsAnswerItem[];
}

export interface InterviewOperationDetail {
  assignment_id: string;
  household_reference_id: string;
  reference_code: string;
  elector_id?: string | null;
  elector_serial?: number | null;
  elector_name?: string | null;
  elector_address?: string | null;
  short_address?: string | null;
  is_synthetic: boolean;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  state_name: string;
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short?: string;
  assignment_status: string;
  completion_state: CompletionState;
  consent_status: 'granted' | 'declined' | 'pending';
  consent_version: string | null;
  consent_recorded_at: string | null;
  latest_submitted_at: string | null;
  visits: InterviewVisitDetail[];
  audit_history: OperationsAuditItem[];
}

export interface BoothElectorRow {
  elector_id: string;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  serial_number: number;
  full_name: string;
  relative_name?: string | null;
  relative_type?: string | null;
  house_no?: string | null;
  address: string;
  short_address: string;
  age?: number | null;
  gender?: string | null;
  epic_no?: string | null;
  availability_status: 'available' | 'not_available';
  is_synthetic: boolean;
  assignment_id: string | null;
  reference_code: string | null;
  consent_status: 'granted' | 'declined' | 'pending';
  visit_1_status: 'not_started' | 'draft' | 'submitted';
  visit_2_status: 'not_started' | 'draft' | 'submitted';
  checkin_status:
    | 'not_started'
    | 'draft'
    | 'visit_1_completed'
    | 'visit_2_completed'
    | 'completed'
    | 'declined'
    | 'not_available';
  last_updated_at: string | null;
}

export interface BoothElectorList {
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short: string;
  constituency_code: string;
  constituency_name: string;
  total_electors: number;
  completed_count: number;
  visit_1_completed_count: number;
  draft_count: number;
  pending_count: number;
  declined_count: number;
  not_available_count: number;
  not_started_count: number;
  items: BoothElectorRow[];
  total: number;
  limit: number;
  offset: number;
}

export interface CadreMember {
  id: string;
  constituency_id: string;
  constituency_code: string;
  booth_id: string;
  booth_code: string;
  booth_number: number;
  booth_name: string;
  booth_short: string;
  serial_number: number;
  full_name: string;
  village: string;
  phone_number: string;
  source_reference: string | null;
  updated_at: string;
}

export interface CadreDirectory {
  items: CadreMember[];
  total: number;
  limit: number;
  offset: number;
  villages: string[];
  booths: Array<{ id: string; label: string }>;
}

export type SummaryStatus = 'draft' | 'in_review' | 'published' | 'archived';

export interface ResearchSummary {
  id: string;
  title: string;
  constituency_id: string | null;
  geographic_scope: string;
  reporting_period: string;
  findings: string;
  methodology: string;
  source_references: string;
  preparation_date: string;
  status: SummaryStatus;
  author_id: string;
  author_name: string | null;
  reviewer_id: string | null;
  reviewer_name: string | null;
  review_notes: string | null;
  submitted_for_review_at: string | null;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublishedResearchSummary {
  id: string;
  title: string;
  constituency_id: string | null;
  geographic_scope: string;
  reporting_period: string;
  findings: string;
  methodology: string;
  source_references: string;
  preparation_date: string;
  published_at: string | null;
}

export type DailyAssignmentStatus =
  | 'assigned'
  | 'accepted'
  | 'in_progress'
  | 'completed'
  | 'cancelled';

export interface DailyAssignment {
  id: string;
  assignment_date: string;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  booth_name: string;
  constituency_code: string;
  field_worker_id: string;
  field_worker_name: string;
  field_worker_email: string;
  assigned_by: string;
  assigned_by_name: string | null;
  status: DailyAssignmentStatus;
  instruction: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DailyPlannerView {
  assignment_date: string;
  default_tomorrow_ist: string;
  assignments: DailyAssignment[];
  unassigned_booths: Array<{
    id: string;
    code: string;
    booth_short: string;
    display_name: string;
    constituency_code: string;
  }>;
  unassigned_surveyors: Array<{
    id: string;
    display_name: string;
    email: string;
  }>;
  all_booths_count: number;
  all_surveyors_count: number;
}

export interface VisitEvidencePhoto {
  id: string;
  visit_id: string;
  purpose_acknowledged: boolean;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256: string;
  exif_stripped: boolean;
  created_at: string;
  access_url: string | null;
}

export type ColourGrade = 'green' | 'yellow' | 'red' | 'not_recorded';

export interface ElectorSearchItem {
  elector_id: string;
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short: string;
  serial_number: number;
  full_name: string;
  relative_name: string | null;
  house_no: string | null;
  short_address: string;
  epic_no: string | null;
  age: number | null;
  gender: string | null;
  submitted_conflict: boolean;
  submitted_visit_id: string | null;
}

export interface FamilyMemberInput {
  elector_id: string;
  is_primary: boolean;
  consent_granted: boolean;
  consented_at?: string | null;
  family_connection: string | null;
  colour_grade: ColourGrade;
  personal_issue: string | null;
  personal_issue_category: string | null;
  follow_up_priority?: string | null;
  remarks?: string | null;
  response_status?: string | null;
}

export interface SharedBoothIssues {
  categories: string[];
  notes: string | null;
}

export interface FamilyFeedback {
  comments: string | null;
  suggestions: string | null;
  follow_up_consent: boolean;
  contact_phone: string | null;
}

export interface FamilyMemberOut extends FamilyMemberInput {
  id: string;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  serial_number: number;
  full_name: string;
  relative_name: string | null;
  short_address: string;
  submitted_conflict: boolean;
}

export interface FamilySurveyDetail {
  visit_id: string;
  assignment_id: string;
  household_reference_id: string;
  reference_code: string | null;
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short: string;
  survey_version_id: string;
  status: 'draft' | 'submitted';
  version_lock: number;
  consented_at: string;
  last_saved_at: string;
  submitted_at: string | null;
  respondent_name?: string | null;
  respondent_name_consent_at?: string | null;
  members: FamilyMemberOut[];
  answers: FamilyAnswerOut[];
  shared_booth_issues: SharedBoothIssues;
  family_feedback: FamilyFeedback;
}

export interface FamilySurveySummary {
  visit_id: string;
  reference_code: string | null;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  status: 'draft' | 'submitted';
  primary_voter_name: string | null;
  primary_serial_number: number | null;
  member_count: number;
  last_saved_at: string;
  submitted_at: string | null;
}

export type SurveyPhaseStatus = 'draft' | 'active' | 'paused' | 'completed' | 'cancelled';

export interface PhaseBoothProgress {
  booth_id: string;
  booth_code: string;
  booth_name: string;
  booth_short: string;
  status: 'pending' | 'in_progress' | 'completed';
  total_electors: number;
  completed_unique_voters: number;
  family_submissions: number;
  pending_voters: number;
  coverage_pct: number;
  last_activity_at: string | null;
  completed_at: string | null;
  completion_reason: string | null;
}

export interface PhaseSurveyorMember {
  field_worker_id: string;
  display_name: string;
  username: string | null;
  status: 'active' | 'removed';
  assigned_at: string;
  removed_at: string | null;
}

export interface SurveyPhaseSummary {
  id: string;
  code: string;
  name: string;
  description: string | null;
  constituency_id: string;
  constituency_code: string;
  constituency_name: string;
  status: SurveyPhaseStatus;
  planned_start_date: string | null;
  target_completion_date: string | null;
  activated_at: string | null;
  completed_at: string | null;
  total_booths: number;
  completed_booths: number;
  pending_booths: number;
  active_surveyor_count: number;
  total_electors: number;
  completed_unique_voters: number;
  coverage_pct: number;
  booth_codes: string[];
  created_at: string;
  updated_at: string;
}

export interface SurveyPhaseDetail extends SurveyPhaseSummary {
  completion_reason: string | null;
  booths: PhaseBoothProgress[];
  surveyors: PhaseSurveyorMember[];
}

export type HouseholdMatchType = 'STRONG_ROLL_RELATIONSHIP_MATCH' | 'POSSIBLE_SAME_HOUSEHOLD';

export interface HouseholdSuggestion {
  elector_id: string;
  full_name: string;
  relative_name: string | null;
  serial_number: number;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  house_no: string | null;
  section_name: string | null;
  short_address: string;
  match_type: HouseholdMatchType;
  match_reasons: string[];
  already_submitted: boolean;
  is_different_booth: boolean;
}

export type EvidenceCategory =
  | 'STRONG_SOURCE_MATCH'
  | 'SUPPORTED_HOUSEHOLD_MATCH'
  | 'POSSIBLE_MATCH'
  | 'UNVERIFIED_HOUSEHOLD_MEMBER';

export type RelationshipVerificationStatus =
  | 'unverified'
  | 'confirmed'
  | 'corrected'
  | 'dismissed'
  | 'revoked';

export type ConfirmedRelationshipType =
  | 'father'
  | 'mother'
  | 'husband'
  | 'wife'
  | 'son'
  | 'daughter'
  | 'brother'
  | 'sister'
  | 'other_relative'
  | 'unrelated_household_member'
  | 'not_sure';

export interface FamilyMapCandidate {
  elector_id: string;
  full_name: string;
  relative_name: string | null;
  relative_type: string | null;
  gender: string | null;
  age: number | null;
  serial_number: number;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  house_no: string | null;
  section_name: string | null;
  short_address: string;
  proposed_relationship: string;
  relationship_label: string;
  evidence_category: EvidenceCategory;
  evidence_explanation: string;
  match_reasons: string[];
  via_elector_id: string | null;
  via_name: string | null;
  already_submitted: boolean;
  is_different_booth: boolean;
  verification_id: string | null;
  verification_status: RelationshipVerificationStatus;
  confirmed_relationship: ConfirmedRelationshipType | null;
  verified_at: string | null;
}

export interface FamilyMapPrimary {
  elector_id: string;
  full_name: string;
  relative_name: string | null;
  relative_type: string | null;
  gender: string | null;
  age: number | null;
  serial_number: number;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  house_no: string | null;
  section_name: string | null;
  short_address: string;
}

export type TreeNodeType =
  | 'root'
  | 'spouse'
  | 'parent'
  | 'child'
  | 'sibling'
  | 'extended'
  | 'household_resident';

export interface FamilyTreeNode {
  elector_id: string;
  full_name: string;
  relative_name: string | null;
  relative_type: string | null;
  gender: string | null;
  age: number | null;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  serial_number: number;
  house_no: string | null;
  section_name: string | null;
  short_address: string;
  node_type: TreeNodeType;
  proposed_relationship: string;
  relationship_label: string;
  evidence_category: EvidenceCategory;
  evidence_explanation: string;
  verification_status: RelationshipVerificationStatus;
  confirmed_relationship: ConfirmedRelationshipType | null;
  verification_id: string | null;
  already_submitted: boolean;
  is_different_booth: boolean;
  depth: number;
  discovery_path: string[];
}

export interface FamilyTreeEdge {
  source_elector_id: string;
  target_elector_id: string;
  proposed_relationship: string;
  relationship_label: string;
  evidence_category: EvidenceCategory;
  evidence_explanation: string;
  is_direct_relationship: boolean;
  discovery_depth: number;
  verification_status: RelationshipVerificationStatus;
}

export interface FamilyTreeOut {
  root_elector_id: string;
  nodes: FamilyTreeNode[];
  edges: FamilyTreeEdge[];
  total_nodes: number;
  total_edges: number;
  direct_relationship_count: number;
  indirect_relationship_count: number;
  household_resident_count: number;
  cross_booth_count: number;
  authorized_booth_count: number;
  discovery_depth: number;
  has_more: boolean;
}

export interface FamilyMapResponse {
  primary: FamilyMapPrimary;
  possible_spouses: FamilyMapCandidate[];
  possible_children: FamilyMapCandidate[];
  possible_parents: FamilyMapCandidate[];
  other_supported_relationships: FamilyMapCandidate[];
  household_residents: FamilyMapCandidate[];
  tree?: FamilyTreeOut | null;
  dismissed_count: number;
  total_candidates: number;
  cross_booth_count: number;
  authorized_booth_count: number;
  has_more?: boolean;
}

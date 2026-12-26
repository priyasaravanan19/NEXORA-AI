// Centralized TypeScript models matching NEXORA AI FastAPI backend schemas.

export type BackendRole =
  | "STUDENT"
  | "FACULTY"
  | "COORDINATOR"
  | "ADMIN"
  | "REGISTRAR"
  | "DEAN"
  | string;

export interface AuthUser {
  user_id: string;
  name?: string | null;
  email?: string | null;
  role: BackendRole;
  department?: string | null;
  permissions: string[];
  auth_source?: string;
}

export interface AuthLoginResponse {
  success: boolean;
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
}

export interface AuthMeResponse {
  success: boolean;
  authenticated: boolean;
  user_id: string;
  role: BackendRole;
  permissions: string[];
  auth_source?: string;
}

// ---------------------------------------------------------------------------
// Orchestrator & Multi-Agent Types
// ---------------------------------------------------------------------------

export type OrchestratorWorkflowStatus =
  | "COMPLETED_VERIFIED"
  | "COMPLETED_UNVERIFIED"
  | "COMPLETED"
  | "PENDING"
  | "NEEDS_CLARIFICATION"
  | "NEEDS_REVIEW"
  | "BACK_TO_ORCHESTRATOR"
  | "BLOCKED"
  | "REJECTED"
  | "FAILED"
  | string;

export interface NluResult {
  domain?: string;
  intent?: string;
  module?: string;
  action?: string;
  action_type?: string;
  requested_actions?: string[];
  parameters?: Record<string, unknown>;
  entities?: Array<{ name?: string; value?: unknown }>;
  confidence?: number;
  missing_parameters?: string[];
  missing_information?: string[];
  clarification_question?: string | null;
  assistant_reply?: string | null;
  [key: string]: unknown;
}

export interface CapabilityResult {
  supported?: boolean;
  matched_capability?: string | null;
  missing_parameters?: string[];
  assistant_reply?: string | null;
  [key: string]: unknown;
}

export interface PlanningResult {
  action?: string;
  action_type?: string;
  module?: string;
  steps?: string[];
  execution_steps?: Array<string | Record<string, unknown>>;
  [key: string]: unknown;
}

export interface RiskResult {
  risk_level?: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | string;
  risk_score?: number;
  requires_approval?: boolean;
  requires_enhanced_auth?: boolean;
  reasons?: string[];
  risk_factors?: string[];
  recommended_action?: string;
  [key: string]: unknown;
}

export interface DecisionResult {
  decision?: "ALLOW" | "REQUIRE_APPROVAL" | "REQUIRE_AUTH" | "BLOCK" | string;
  decision_reason?: string;
  allowed?: boolean;
  approval_required?: boolean;
  proof?: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface ApprovalResult {
  success?: boolean;
  approval_id?: string | null;
  command_id?: string | null;
  approval_status?:
    | "PENDING"
    | "APPROVED"
    | "REJECTED"
    | "EXPIRED"
    | "REQUEST_CHANGES"
    | string;
  status?: string;
  next_step?: string;
  reason?: string;
  message?: string;
  audit_status?: string;
  approval_token?: string | null;
  [key: string]: unknown;
}

export interface ExecutionResult {
  success?: boolean;
  execution_id?: string;
  command_id?: string;
  status?: string;
  module?: string;
  action_type?: string;
  requested_action?: string;
  message?: string;
  error?: string | null;
  audit_status?: string;
  payload?: Record<string, unknown> | null;
  result?: Record<string, unknown> | null;
  executed_at?: string;
  [key: string]: unknown;
}

export interface VerificationCheck {
  check_name: string;
  passed: boolean;
  severity?: "INFO" | "WARNING" | "ERROR" | string;
  expected?: unknown;
  actual?: unknown;
  details?: string;
}

export type VerificationStatus =
  | "VERIFIED"
  | "FAILED"
  | "PARTIALLY_VERIFIED"
  | "NEEDS_REVIEW"
  | string;

export interface VerificationResult {
  verification_id?: string;
  execution_id?: string;
  command_id?: string;
  module?: string;
  action_type?: string;
  requested_action?: string;
  principal_id?: string;
  verification_status?: VerificationStatus;
  expected_result?: Record<string, unknown> | null;
  actual_result?: Record<string, unknown> | null;
  checks_performed?: VerificationCheck[];
  discrepancies?: string[];
  audit_verified?: boolean;
  approval_verified?: boolean;
  database_verified?: boolean;
  document_verified?: boolean | null;
  persistence_status?: string;
  verified_at?: string;
  failure_reason?: string | null;
  recommended_action?: string | null;
  human_review_required?: boolean;
}

export interface OrchestratorRunRequest {
  command: string;
  command_id?: string;
  idempotency_key?: string;
  document_id?: string;
  approval_id?: string;
  approval_token?: string;
  enhanced_auth_token?: string;
  payload?: Record<string, unknown>;
}

export interface OrchestratorRunResponse {
  success: boolean;
  workflow_status: OrchestratorWorkflowStatus;
  command_id: string;
  response?: Record<string, unknown> | string | null;
  error?: string | null;
  nlu_result?: NluResult | null;
  capability_result?: CapabilityResult | null;
  planning_result?: PlanningResult | null;
  document_intelligence_result?: Record<string, unknown> | null;
  risk_result?: RiskResult | null;
  decision_result?: DecisionResult | null;
  approval_result?: ApprovalResult | null;
  execution_result?: ExecutionResult | null;
  verification_result?: VerificationResult | null;
}

// ---------------------------------------------------------------------------
// Agents, Approvals, Executions & Verifications
// ---------------------------------------------------------------------------

export interface AgentsListResponse {
  success: boolean;
  total_agents: number;
  total_core_agents: number;
  total_domain_agents: number;
  core_agents: string[];
  domain_agents: string[];
  agents: string[];
}

export interface ApprovalRequestRecord {
  approval_id: string;
  command_id?: string;
  command?: string;
  user_id?: string | null;
  user_role?: string | null;
  module?: string | null;
  action_type: string;
  requested_action?: string;
  reason_for_approval?: string;
  risk_level: string;
  status:
    | "PENDING"
    | "APPROVED"
    | "REJECTED"
    | "EXPIRED"
    | "REQUEST_CHANGES"
    | string;
  approver_id?: string | null;
  approver_role?: string | null;
  decided_by?: string | null;
  decided_by_role?: string | null;
  decision_reason?: string | null;
  comments?: string | null;
  created_at?: string;
  requested_at?: string;
  updated_at?: string;
  decided_at?: string | null;
  expiry_time?: string;
  consumed?: boolean;
  consumed_at?: string | null;
  consumed_by_execution_id?: string | null;
}

export interface ApprovalHistoryEntry {
  history_id?: string;
  approval_id: string;
  command_id?: string;
  event_type?: string;
  previous_status?: string | null;
  new_status?: string;
  actor_id?: string;
  actor_role?: string;
  comments?: string | null;
  timestamp?: string;
}

export interface ExecutionRecord {
  execution_id: string;
  command_id?: string;
  command?: string;
  user_id?: string;
  user_role?: string;
  module?: string;
  action_type?: string;
  requested_action?: string;
  risk_level?: string;
  status: string;
  approval_id?: string | null;
  idempotency_key?: string | null;
  audit_status?: string;
  message?: string;
  error?: string | null;
  payload?: Record<string, unknown> | null;
  executed_at?: string;
  created_at?: string;
}

export interface VerificationRecord extends VerificationResult {
  verification_id: string;
  execution_id: string;
  verification_status: VerificationStatus;
}

// ---------------------------------------------------------------------------
// Document Intelligence Types
// ---------------------------------------------------------------------------

export interface ExtractedFieldValue {
  value: unknown;
  confidence?: number;
  source_page?: number | null;
  method?: string;
}

export interface DocumentClassification {
  category?: string;
  confidence?: number;
  reason?: string;
  method?: string;
}

export interface DocumentExtractionRecord {
  document_id: string;
  document_category?: string;
  classification?: DocumentClassification;
  classification_confidence?: number;
  classification_reason?: string;
  extracted_fields?: Record<string, ExtractedFieldValue>;
  missing_fields?: string[];
  source_pages?: Array<{ page: number; char_count?: number; method?: string }>;
  pages_metadata?: Array<{
    page: number;
    char_count?: number;
    extraction_method?: string;
  }>;
  extraction_method?: string;
  processing_status?: string;
  ocr_used?: boolean;
  ocr_available?: boolean;
  ai_used?: boolean;
  ai_status?: string;
  prompt_injection_detected?: boolean;
  injection_signals_detected?: string[];
  injection_warnings?: string[];
  overall_confidence?: number;
  extracted_at?: string;
}

export interface DocumentValidationIssue {
  code?: string;
  severity?: string;
  field?: string | null;
  message?: string;
}

export interface DocumentValidationRecord {
  document_id: string;
  validation_status: "VALID" | "INVALID" | "NEEDS_REVIEW" | string;
  issues?: Array<string | DocumentValidationIssue>;
  missing_required_fields?: string[];
  warnings?: string[];
  inconsistencies?: string[];
  duplicate_detected?: boolean;
  is_duplicate?: boolean;
  duplicate_of?: string | null;
  human_review_required?: boolean;
  validated_at?: string;
}

export interface DocumentRecord {
  document_id: string;
  original_name?: string;
  original_filename?: string;
  file_name?: string;
  extension?: string;
  file_extension?: string;
  mime_type?: string;
  file_size?: number;
  file_size_bytes?: number;
  file_hash?: string;
  owner_id?: string;
  owner_type?: "STUDENT" | "FACULTY" | "INSTITUTION" | string;
  document_type?: string;
  classified_category?: string | null;
  document_category?: string;
  classification?: DocumentClassification;
  classification_confidence?: number;
  status?: string;
  upload_status?: string;
  processing_status?: string;
  validation_status?: string;
  ocr_used?: boolean;
  ocr_available?: boolean;
  human_review_required?: boolean;
  prompt_injection_detected?: boolean;
  extracted_information?: Record<string, unknown>;
  missing_fields?: string[];
  uploaded_by?: string;
  uploaded_by_role?: string;
  verified?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface DocumentUploadResponse {
  success: boolean;
  document_id: string;
  file_hash?: string;
  duplicate?: boolean;
  message?: string;
  processing?: DocumentProcessResponse;
}

export interface DocumentProcessResponse {
  success: boolean;
  document_id: string;
  processing_status: string;
  ocr_used?: boolean;
  ocr_available?: boolean;
  classification?: DocumentClassification;
  extraction?: DocumentExtractionRecord;
  validation?: DocumentValidationRecord;
  audit_logged?: boolean;
  message?: string;
}

// ---------------------------------------------------------------------------
// Eight Domain Module Record Types
// ---------------------------------------------------------------------------

export interface StudentRecord {
  student_id: string;
  name: string;
  email: string;
  department: string;
  year: number;
  percentage?: number;
  status?: string;
  created_at?: string;
  updated_at?: string;
}

export interface ScholarshipRecord {
  scholarship_id: string;
  name: string;
  description: string;
  amount: number;
  minimum_percentage: number;
  department?: string | null;
  eligible_years?: number[];
  active?: boolean;
  created_at?: string;
}

export interface ScholarshipApplicationRecord {
  application_id: string;
  student_id: string;
  scholarship_id: string;
  status: string;
  applied_at?: string;
  updated_at?: string;
}

export interface AttendanceRecordItem {
  student_id: string;
  student_name: string;
  department: string;
  attendance_percentage: number;
}

export interface AttendanceSummaryResponse {
  success: boolean;
  department: string;
  threshold: number;
  total_students: number;
  average_attendance_percentage: number;
  low_attendance_count: number;
  low_attendance_students: AttendanceRecordItem[];
  message?: string;
}

export interface AdmissionRecord {
  application_id: string;
  applicant_name: string;
  email: string;
  phone: string;
  program: string;
  academic_year: string;
  status: string;
  status_history?: Array<Record<string, unknown>>;
  created_at?: string;
  updated_at?: string;
}

export interface ExaminationRecord {
  exam_id: string;
  exam_name: string;
  subject: string;
  department: string;
  exam_date: string;
  total_marks: number;
  published?: boolean;
  status?: string;
  created_at?: string;
}

export interface ExamResultItem {
  result_id: string;
  exam_id: string;
  student_id: string;
  marks_obtained: number;
  total_marks: number;
  percentage: number;
  grade: string;
  status?: string;
  recorded_at?: string;
}

export interface ExamStatisticsResponse {
  success: boolean;
  exam_id: string;
  exam_name?: string;
  subject?: string;
  total_marks: number;
  total_students: number;
  average_percentage: number;
  highest_percentage: number;
  lowest_percentage: number;
  pass_count: number;
  results: ExamResultItem[];
  message?: string;
}

export interface FacultyRecord {
  faculty_id: string;
  name: string;
  email: string;
  department: string;
  designation: string;
  subjects?: string[];
  status?: string;
  created_at?: string;
}

export interface ResearchProjectRecord {
  project_id: string;
  title: string;
  description: string;
  department: string;
  student_id: string;
  guide_id: string;
  research_area?: string;
  status: string;
  progress_percentage?: number;
  progress_notes?: string;
  status_history?: Array<Record<string, unknown>>;
  created_at?: string;
}

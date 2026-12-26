import {
  AdmissionRecord,
  AgentsListResponse,
  ApprovalHistoryEntry,
  ApprovalRequestRecord,
  ApprovalResult,
  AttendanceRecordItem,
  AttendanceSummaryResponse,
  AuthLoginResponse,
  AuthMeResponse,
  AuthUser,
  DocumentExtractionRecord,
  DocumentProcessResponse,
  DocumentRecord,
  DocumentUploadResponse,
  DocumentValidationRecord,
  ExaminationRecord,
  ExamResultItem,
  ExamStatisticsResponse,
  ExecutionRecord,
  FacultyRecord,
  OrchestratorRunRequest,
  OrchestratorRunResponse,
  ResearchProjectRecord,
  ScholarshipApplicationRecord,
  ScholarshipRecord,
  StudentRecord,
  VerificationRecord,
} from "./types";

const RAW_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");

const AUTH_STORAGE_KEY = "nexora.auth.session.v1";
export const AUTH_EXPIRED_EVENT = "nexora:auth-expired";

export interface StoredAuthSession {
  access_token: string;
  expires_at_ms: number;
  user: AuthUser;
}

export interface ApprovalHeaders {
  approvalId?: string;
  approvalCommand?: string;
  approvalToken?: string;
}

export class ApiError extends Error {
  status: number;
  detail: string;
  data: unknown;

  constructor(status: number, detail: string, data?: unknown) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.data = data;
  }
}

export function getApiErrorMessage(
  err: unknown,
  fallback = "Unexpected backend error occurred."
): string {
  if (err instanceof ApiError) {
    return err.detail || fallback;
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}

export function toQueryString(
  params?: Record<string, string | number | boolean | null | undefined>
): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val === undefined || val === null) return;
    const clean = typeof val === "string" ? val.trim() : String(val);
    if (clean === "") return;
    sp.set(key, clean);
  });
  const encoded = sp.toString();
  return encoded ? `?${encoded}` : "";
}

// ---------------------------------------------------------------------------
// Session Token Persistence (sessionStorage, SSR-safe)
// ---------------------------------------------------------------------------

export function getStoredAuthSession(): StoredAuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredAuthSession>;
    if (
      !parsed ||
      typeof parsed.access_token !== "string" ||
      !parsed.access_token.trim() ||
      !parsed.user
    ) {
      return null;
    }
    if (
      typeof parsed.expires_at_ms === "number" &&
      parsed.expires_at_ms > 0 &&
      Date.now() >= parsed.expires_at_ms
    ) {
      window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
      return null;
    }
    return {
      access_token: parsed.access_token,
      expires_at_ms: Number(parsed.expires_at_ms || 0),
      user: parsed.user,
    };
  } catch {
    return null;
  }
}

export function saveAuthSession(loginRes: AuthLoginResponse): StoredAuthSession {
  const expiresInMs = Math.max(60, Number(loginRes.expires_in || 3600)) * 1000;
  const session: StoredAuthSession = {
    access_token: loginRes.access_token,
    expires_at_ms: Date.now() + expiresInMs,
    user: loginRes.user,
  };
  if (typeof window !== "undefined") {
    try {
      window.sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    } catch {
      // Ignore storage quota issues in restricted browser modes
    }
  }
  return session;
}

export function clearAuthSession(): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
  } catch {
    // Ignore
  }
}

export function getAuthToken(): string | null {
  return getStoredAuthSession()?.access_token ?? null;
}

function notifyAuthExpired(reason: string): void {
  clearAuthSession();
  if (typeof window !== "undefined") {
    window.dispatchEvent(
      new CustomEvent(AUTH_EXPIRED_EVENT, { detail: { reason } })
    );
  }
}

function buildApprovalHeaderMap(
  approval?: ApprovalHeaders
): Record<string, string> {
  const headers: Record<string, string> = {};
  if (!approval) return headers;
  if (approval.approvalId?.trim()) {
    headers["X-Approval-Id"] = approval.approvalId.trim();
  }
  if (approval.approvalCommand?.trim()) {
    headers["X-Approval-Command"] = approval.approvalCommand.trim();
  }
  if (approval.approvalToken?.trim()) {
    headers["X-Approval-Token"] = approval.approvalToken.trim();
  }
  return headers;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  token?: string | null;
  skipAuth?: boolean;
  skipExpiredEvent?: boolean;
  signal?: AbortSignal;
}

async function parseErrorDetail(response: Response): Promise<{
  detail: string;
  data: unknown;
}> {
  let parsed: unknown = null;
  const contentType = response.headers.get("content-type") || "";
  try {
    if (contentType.includes("application/json")) {
      parsed = await response.json();
    } else {
      const text = await response.text();
      parsed = text || null;
    }
  } catch {
    parsed = null;
  }

  let detail = `Request failed (${response.status} ${response.statusText})`;
  if (parsed && typeof parsed === "object") {
    const obj = parsed as Record<string, unknown>;
    if (typeof obj.detail === "string" && obj.detail.trim()) {
      detail = obj.detail;
    } else if (Array.isArray(obj.detail)) {
      detail = obj.detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            const loc = Array.isArray((item as { loc?: unknown }).loc)
              ? (item as { loc: unknown[] }).loc.slice(1).join(".")
              : "";
            const msg = String((item as { msg: unknown }).msg);
            return loc ? `${loc}: ${msg}` : msg;
          }
          return String(item);
        })
        .join("; ");
    } else if (typeof obj.message === "string" && obj.message.trim()) {
      detail = obj.message;
    }
  } else if (typeof parsed === "string" && parsed.trim()) {
    detail = parsed.trim();
  }

  return { detail, data: parsed };
}

export async function apiFetch<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    method = "GET",
    body,
    headers = {},
    token,
    skipAuth = false,
    skipExpiredEvent = false,
    signal,
  } = options;

  const finalHeaders: Record<string, string> = {
    Accept: "application/json",
    ...headers,
  };

  if (body !== undefined) {
    finalHeaders["Content-Type"] = "application/json";
  }

  if (!skipAuth) {
    const bearer = token ?? getAuthToken();
    if (bearer) {
      finalHeaders["Authorization"] = `Bearer ${bearer}`;
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: finalHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      `Unable to reach NEXORA AI backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`
    );
  }

  if (!response.ok) {
    const { detail, data } = await parseErrorDetail(response);
    if (response.status === 401 && !skipAuth && !skipExpiredEvent) {
      notifyAuthExpired(detail);
    }
    throw new ApiError(response.status, detail, data);
  }

  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await response.json()) as T;
  }
  return {} as T;
}

export async function apiUpload<T>(
  path: string,
  formData: FormData,
  options: { token?: string | null; signal?: AbortSignal } = {}
): Promise<T> {
  const finalHeaders: Record<string, string> = {
    Accept: "application/json",
  };
  const bearer = options.token ?? getAuthToken();
  if (bearer) {
    finalHeaders["Authorization"] = `Bearer ${bearer}`;
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: finalHeaders,
      body: formData,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      `Unable to upload to NEXORA AI backend at ${API_BASE_URL}.`
    );
  }

  if (!response.ok) {
    const { detail, data } = await parseErrorDetail(response);
    if (response.status === 401) {
      notifyAuthExpired(detail);
    }
    throw new ApiError(response.status, detail, data);
  }

  return (await response.json()) as T;
}

// ---------------------------------------------------------------------------
// 1. Authentication API
// ---------------------------------------------------------------------------

export const authApi = {
  login(username: string, password: string): Promise<AuthLoginResponse> {
    return apiFetch<AuthLoginResponse>("/api/auth/login", {
      method: "POST",
      body: { username: username.trim(), password },
      skipAuth: true,
      skipExpiredEvent: true,
    });
  },
  me(token?: string): Promise<AuthMeResponse> {
    return apiFetch<AuthMeResponse>("/api/auth/me", {
      token,
      skipExpiredEvent: true,
    });
  },
};

// ---------------------------------------------------------------------------
// 2. Unified LangGraph Orchestrator & AI Assessment APIs
// ---------------------------------------------------------------------------

export const orchestratorApi = {
  run(payload: OrchestratorRunRequest): Promise<OrchestratorRunResponse> {
    return apiFetch<OrchestratorRunResponse>("/api/orchestrator/run", {
      method: "POST",
      body: payload,
      headers: payload.approval_id
        ? { "X-Approval-Id": payload.approval_id }
        : undefined,
    });
  },
  assessCommand(command: string): Promise<Record<string, unknown>> {
    return apiFetch<Record<string, unknown>>("/api/agents/assess-command", {
      method: "POST",
      body: { command },
    });
  },
  validateCommand(command: string): Promise<Record<string, unknown>> {
    return apiFetch<Record<string, unknown>>("/api/agents/validate-command", {
      method: "POST",
      body: { command },
    });
  },
};

export const agentsApi = {
  list(): Promise<AgentsListResponse> {
    return apiFetch<AgentsListResponse>("/api/agents", { skipAuth: true });
  },
  health(checkDb = false): Promise<Record<string, unknown>> {
    return apiFetch<Record<string, unknown>>(
      `/api/health${toQueryString({ check_db: checkDb })}`,
      { skipAuth: true }
    );
  },
};

// ---------------------------------------------------------------------------
// 3. Human Approvals API
// ---------------------------------------------------------------------------

export const approvalsApi = {
  listPending(filters?: {
    module?: string;
    risk_level?: string;
  }): Promise<{
    success: boolean;
    total: number;
    approvals: ApprovalRequestRecord[];
  }> {
    return apiFetch(`/api/approvals/pending${toQueryString(filters)}`);
  },
  listHistory(filters?: {
    approval_id?: string;
    user_id?: string;
  }): Promise<{
    success: boolean;
    total: number;
    history: ApprovalHistoryEntry[];
  }> {
    return apiFetch(`/api/approvals/history${toQueryString(filters)}`);
  },
  getById(approvalId: string): Promise<{
    success: boolean;
    approval_request: ApprovalRequestRecord;
  }> {
    return apiFetch(`/api/approvals/${encodeURIComponent(approvalId)}`);
  },
  create(payload: {
    command: string;
    ttl_seconds?: number;
  }): Promise<{
    success: boolean;
    approval: ApprovalResult;
    decision?: Record<string, unknown>;
  }> {
    return apiFetch("/api/approvals/create", {
      method: "POST",
      body: payload,
    });
  },
  approve(
    approvalId: string,
    payload?: { comments?: string; command?: string }
  ): Promise<{ success: boolean; approval: ApprovalResult }> {
    return apiFetch(
      `/api/approvals/${encodeURIComponent(approvalId)}/approve`,
      {
        method: "POST",
        body: payload ?? {},
      }
    );
  },
  reject(
    approvalId: string,
    payload?: { comments?: string; command?: string }
  ): Promise<{ success: boolean; approval: ApprovalResult }> {
    return apiFetch(`/api/approvals/${encodeURIComponent(approvalId)}/reject`, {
      method: "POST",
      body: payload ?? {},
    });
  },
  requestChanges(
    approvalId: string,
    payload: { comments: string; command?: string }
  ): Promise<{ success: boolean; approval: ApprovalResult }> {
    return apiFetch(
      `/api/approvals/${encodeURIComponent(approvalId)}/request-changes`,
      {
        method: "POST",
        body: payload,
      }
    );
  },
};

// ---------------------------------------------------------------------------
// 4. Execution & Independent Verification APIs
// ---------------------------------------------------------------------------

export const executionsApi = {
  list(filters?: {
    module?: string;
    status?: string;
    user_id?: string;
  }): Promise<{
    success: boolean;
    total: number;
    executions: ExecutionRecord[];
  }> {
    return apiFetch(`/api/executions${toQueryString(filters)}`);
  },
  getById(executionId: string): Promise<{
    success: boolean;
    execution: ExecutionRecord;
  }> {
    return apiFetch(`/api/executions/${encodeURIComponent(executionId)}`);
  },
};

export const verificationsApi = {
  list(filters?: {
    verification_status?: string;
    module?: string;
    execution_id?: string;
  }): Promise<{
    success: boolean;
    total: number;
    verifications: VerificationRecord[];
  }> {
    return apiFetch(`/api/verifications${toQueryString(filters)}`);
  },
  getById(verificationId: string): Promise<{
    success: boolean;
    verification: VerificationRecord;
  }> {
    return apiFetch(
      `/api/verifications/${encodeURIComponent(verificationId)}`
    );
  },
  getByExecutionId(executionId: string): Promise<{
    success: boolean;
    verification: VerificationRecord;
    total?: number;
    verifications?: VerificationRecord[];
  }> {
    return apiFetch(
      `/api/verifications/execution/${encodeURIComponent(executionId)}`
    );
  },
};

// ---------------------------------------------------------------------------
// 5. Document Intelligence APIs
// ---------------------------------------------------------------------------

export const documentsApi = {
  upload(params: {
    file: File;
    owner_id: string;
    owner_type: "STUDENT" | "FACULTY" | "INSTITUTION";
    document_type: string;
    allow_duplicate?: boolean;
    auto_process?: boolean;
  }): Promise<DocumentUploadResponse> {
    const fd = new FormData();
    fd.append("file", params.file);
    fd.append("owner_id", params.owner_id.trim());
    fd.append("owner_type", params.owner_type);
    fd.append("document_type", params.document_type.trim() || "OTHER");
    fd.append("allow_duplicate", String(Boolean(params.allow_duplicate)));
    fd.append("auto_process", String(params.auto_process ?? true));
    return apiUpload<DocumentUploadResponse>("/api/documents/upload", fd);
  },
  list(filters?: {
    owner_id?: string;
    owner_type?: string;
    document_type?: string;
    status?: string;
    validation_status?: string;
  }): Promise<{
    success: boolean;
    count: number;
    documents: DocumentRecord[];
  }> {
    return apiFetch(`/api/documents${toQueryString(filters)}`);
  },
  getById(documentId: string): Promise<{
    success: boolean;
    document: DocumentRecord;
  }> {
    return apiFetch(`/api/documents/${encodeURIComponent(documentId)}`);
  },
  process(
    documentId: string,
    useAi = true
  ): Promise<DocumentProcessResponse> {
    return apiFetch(
      `/api/documents/${encodeURIComponent(documentId)}/process`,
      {
        method: "POST",
        body: { use_ai: useAi },
      }
    );
  },
  getExtraction(documentId: string): Promise<{
    success: boolean;
    extraction: DocumentExtractionRecord;
  }> {
    return apiFetch(
      `/api/documents/${encodeURIComponent(documentId)}/extraction`
    );
  },
  getValidation(documentId: string): Promise<{
    success: boolean;
    validation: DocumentValidationRecord;
  }> {
    return apiFetch(
      `/api/documents/${encodeURIComponent(documentId)}/validation`
    );
  },
  delete(
    documentId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/documents/${encodeURIComponent(documentId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

// ---------------------------------------------------------------------------
// 6. Seven College Domain Module APIs (Document Mgmt is #8 above)
// ---------------------------------------------------------------------------

export const studentsApi = {
  list(filters?: {
    name?: string;
    department?: string;
    year?: number | string;
  }): Promise<{
    success: boolean;
    total: number;
    students: StudentRecord[];
  }> {
    return apiFetch(`/api/students${toQueryString(filters)}`);
  },
  get(studentId: string): Promise<{
    success: boolean;
    student: StudentRecord;
  }> {
    return apiFetch(`/api/students/${encodeURIComponent(studentId)}`);
  },
  create(payload: {
    student_id: string;
    name: string;
    email: string;
    department: string;
    year: number;
    percentage?: number;
    phone?: string;
  }): Promise<{
    success: boolean;
    message?: string;
    student_id?: string;
  }> {
    return apiFetch("/api/students", { method: "POST", body: payload });
  },
  update(
    studentId: string,
    updates: Partial<Pick<StudentRecord, "name" | "email" | "department" | "year" | "percentage">> & {
      phone?: string;
    }
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/students/${encodeURIComponent(studentId)}`, {
      method: "PATCH",
      body: updates,
    });
  },
  delete(
    studentId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/students/${encodeURIComponent(studentId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

export const scholarshipsApi = {
  list(filters?: {
    name?: string;
    active?: boolean | string;
    year?: number | string;
    department?: string;
  }): Promise<{
    success: boolean;
    total: number;
    scholarships: ScholarshipRecord[];
  }> {
    return apiFetch(`/api/scholarships${toQueryString(filters)}`);
  },
  create(payload: {
    scholarship_id: string;
    name: string;
    description: string;
    amount: number;
    minimum_percentage: number;
    department?: string;
    eligible_years?: number[];
  }): Promise<{ success: boolean; message?: string }> {
    return apiFetch("/api/scholarships", { method: "POST", body: payload });
  },
  checkEligibility(payload: {
    student_id: string;
    scholarship_id?: string;
  }): Promise<Record<string, unknown>> {
    return apiFetch("/api/scholarships/eligibility", {
      method: "POST",
      body: payload,
    });
  },
  apply(payload: {
    student_id: string;
    scholarship_id: string;
  }): Promise<{
    success: boolean;
    message?: string;
    application_id?: string;
  }> {
    return apiFetch("/api/scholarships/applications", {
      method: "POST",
      body: payload,
    });
  },
  listApplications(filters?: {
    student_id?: string;
    scholarship_id?: string;
    status?: string;
  }): Promise<{
    success: boolean;
    total?: number;
    count?: number;
    applications: ScholarshipApplicationRecord[];
  }> {
    return apiFetch(`/api/scholarships/applications${toQueryString(filters)}`);
  },
  updateApplicationStatus(
    applicationId: string,
    status: string,
    approval?: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string; status?: string }> {
    return apiFetch(
      `/api/scholarships/applications/${encodeURIComponent(applicationId)}/status`,
      {
        method: "PATCH",
        body: { status },
        headers: buildApprovalHeaderMap(approval),
      }
    );
  },
  delete(
    scholarshipId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/scholarships/${encodeURIComponent(scholarshipId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

export const attendanceApi = {
  search(filters?: {
    department?: string;
    threshold?: number;
    condition?: "below" | "above" | "equal";
  }): Promise<{
    success: boolean;
    department: string;
    threshold: number;
    condition: string;
    total_records_scanned: number;
    matching_students: number;
    students: AttendanceRecordItem[];
    message?: string;
  }> {
    return apiFetch(`/api/attendance${toQueryString(filters)}`);
  },
  summary(filters?: {
    department?: string;
    low_threshold?: number;
  }): Promise<AttendanceSummaryResponse> {
    return apiFetch(`/api/attendance/summary${toQueryString(filters)}`);
  },
  getByStudentId(studentId: string): Promise<{
    success: boolean;
    attendance: AttendanceRecordItem;
  }> {
    return apiFetch(`/api/attendance/${encodeURIComponent(studentId)}`);
  },
  add(record: AttendanceRecordItem): Promise<{
    success: boolean;
    message?: string;
    student_id?: string;
  }> {
    return apiFetch("/api/attendance", { method: "POST", body: record });
  },
  update(
    studentId: string,
    updates: Partial<AttendanceRecordItem>
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/attendance/${encodeURIComponent(studentId)}`, {
      method: "PATCH",
      body: updates,
    });
  },
  delete(
    studentId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/attendance/${encodeURIComponent(studentId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

export const admissionsApi = {
  list(filters?: {
    status?: string;
    program?: string;
    applicant_name?: string;
  }): Promise<{
    success: boolean;
    total: number;
    applications: AdmissionRecord[];
  }> {
    return apiFetch(`/api/admissions${toQueryString(filters)}`);
  },
  get(applicationId: string): Promise<{
    success: boolean;
    application: AdmissionRecord;
  }> {
    return apiFetch(`/api/admissions/${encodeURIComponent(applicationId)}`);
  },
  getProgress(applicationId: string): Promise<Record<string, unknown>> {
    return apiFetch(
      `/api/admissions/${encodeURIComponent(applicationId)}/progress`
    );
  },
  create(payload: {
    applicant_name: string;
    email: string;
    phone: string;
    program: string;
    academic_year: string;
  }): Promise<{
    success: boolean;
    message?: string;
    application_id?: string;
  }> {
    return apiFetch("/api/admissions", { method: "POST", body: payload });
  },
  updateStatus(
    applicationId: string,
    status: string,
    approval?: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string; status?: string }> {
    return apiFetch(
      `/api/admissions/${encodeURIComponent(applicationId)}/status`,
      {
        method: "PATCH",
        body: { status },
        headers: buildApprovalHeaderMap(approval),
      }
    );
  },
  delete(
    applicationId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/admissions/${encodeURIComponent(applicationId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

export const examinationsApi = {
  list(filters?: {
    subject?: string;
    department?: string;
    published?: boolean | string;
  }): Promise<{
    success: boolean;
    total?: number;
    count?: number;
    examinations: ExaminationRecord[];
  }> {
    return apiFetch(`/api/examinations${toQueryString(filters)}`);
  },
  create(payload: {
    exam_name: string;
    subject: string;
    department: string;
    exam_date: string;
    total_marks: number;
  }): Promise<{ success: boolean; message?: string; exam_id?: string }> {
    return apiFetch("/api/examinations", { method: "POST", body: payload });
  },
  getStatistics(examId: string): Promise<ExamStatisticsResponse> {
    return apiFetch(
      `/api/examinations/${encodeURIComponent(examId)}/statistics`
    );
  },
  getStudentResults(studentId: string): Promise<{
    success: boolean;
    student_id: string;
    count: number;
    average_percentage: number;
    overall_grade?: string | null;
    results: ExamResultItem[];
  }> {
    return apiFetch(
      `/api/examinations/results/${encodeURIComponent(studentId)}`
    );
  },
  recordMarks(payload: {
    exam_id: string;
    student_id: string;
    marks_obtained: number;
  }): Promise<{ success: boolean; message?: string; result?: ExamResultItem }> {
    return apiFetch("/api/examinations/marks", {
      method: "POST",
      body: payload,
    });
  },
  updateMarks(
    payload: {
      exam_id: string;
      student_id: string;
      marks_obtained: number;
    },
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch("/api/examinations/marks", {
      method: "PATCH",
      body: payload,
      headers: buildApprovalHeaderMap(approval),
    });
  },
  requestPublication(examId: string): Promise<{
    success: boolean;
    message?: string;
    status?: string;
  }> {
    return apiFetch(
      `/api/examinations/${encodeURIComponent(examId)}/request-publication`,
      { method: "POST" }
    );
  },
  publish(
    examId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(
      `/api/examinations/${encodeURIComponent(examId)}/publish`,
      {
        method: "POST",
        headers: buildApprovalHeaderMap(approval),
      }
    );
  },
  delete(
    examId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/examinations/${encodeURIComponent(examId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

export const facultyApi = {
  list(filters?: {
    name?: string;
    department?: string;
    designation?: string;
  }): Promise<{
    success: boolean;
    count: number;
    faculty: FacultyRecord[];
  }> {
    return apiFetch(`/api/faculty${toQueryString(filters)}`);
  },
  create(payload: {
    name: string;
    email: string;
    department: string;
    designation: string;
    subjects?: string[];
  }): Promise<{ success: boolean; message?: string; faculty_id?: string }> {
    return apiFetch("/api/faculty", { method: "POST", body: payload });
  },
  update(
    facultyId: string,
    updates: Partial<
      Pick<FacultyRecord, "name" | "email" | "department" | "designation" | "subjects">
    >
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/faculty/${encodeURIComponent(facultyId)}`, {
      method: "PATCH",
      body: updates,
    });
  },
  delete(
    facultyId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/faculty/${encodeURIComponent(facultyId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

export const researchApi = {
  list(filters?: {
    department?: string;
    status?: string;
  }): Promise<{
    success: boolean;
    count: number;
    projects: ResearchProjectRecord[];
  }> {
    return apiFetch(`/api/research${toQueryString(filters)}`);
  },
  getProgress(projectId: string): Promise<Record<string, unknown>> {
    return apiFetch(
      `/api/research/${encodeURIComponent(projectId)}/progress`
    );
  },
  create(payload: {
    title: string;
    description: string;
    department: string;
    student_id: string;
    guide_id: string;
    research_area?: string;
  }): Promise<{ success: boolean; message?: string; project_id?: string }> {
    return apiFetch("/api/research", { method: "POST", body: payload });
  },
  update(
    projectId: string,
    updates: {
      title?: string;
      description?: string;
      research_area?: string;
      guide_id?: string;
      progress_percentage?: number;
      progress_notes?: string;
    }
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/research/${encodeURIComponent(projectId)}`, {
      method: "PATCH",
      body: updates,
    });
  },
  requestApproval(projectId: string): Promise<{
    success: boolean;
    message?: string;
  }> {
    return apiFetch(
      `/api/research/${encodeURIComponent(projectId)}/request-approval`,
      { method: "POST" }
    );
  },
  updateStatus(
    projectId: string,
    status: string,
    approval?: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string; status?: string }> {
    return apiFetch(
      `/api/research/${encodeURIComponent(projectId)}/status`,
      {
        method: "PATCH",
        body: { status },
        headers: buildApprovalHeaderMap(approval),
      }
    );
  },
  delete(
    projectId: string,
    approval: ApprovalHeaders
  ): Promise<{ success: boolean; message?: string }> {
    return apiFetch(`/api/research/${encodeURIComponent(projectId)}`, {
      method: "DELETE",
      headers: buildApprovalHeaderMap(approval),
    });
  },
};

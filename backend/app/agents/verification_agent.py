from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Optional, Union
from uuid import uuid4

import pymongo
from pydantic import BaseModel, Field

from app.agents import admission_agent as _admission_mod
from app.agents import approval_agent as _approval_mod
from app.agents import attendance_agent as _attendance_mod
from app.agents import document_agent as _document_mod
from app.agents import examination_agent as _examination_mod
from app.agents import execution_agent as _execution_mod
from app.agents import faculty_agent as _faculty_mod
from app.agents import research_agent as _research_mod
from app.agents import scholarship_agent as _scholarship_mod
from app.agents import student_agent as _student_mod
from app.agents.approval_agent import (
    APPROVAL_HISTORY_COLLECTION,
    APPROVAL_REQUESTS_COLLECTION,
    ApprovalResult,
    ApprovalStatus,
    _is_expired as _is_approval_expired,
    verify_approval_record_proof,
)
from app.agents.decision_agent import (
    DecisionAgentResult,
    verify_decision_result_proof,
)
from app.agents.execution_agent import (
    EXECUTION_AUDIT_COLLECTION,
    EXECUTION_IDEMPOTENCY_COLLECTION,
    ExecutionResult,
    ExecutionStatus,
    _matches_action,
)
from app.agents.nlu_agent import NLUResult
from app.agents.risk_decision_agent import (
    ActionType,
    ROLE_PERMISSIONS,
    RiskDecisionResult,
    RiskLevel,
    SUPPORTED_MODULES,
    UNTRUSTED_AUTH_KEYS,
    compute_command_digest,
    identify_action_type,
    verify_backend_auth_token,
    verify_decision_proof,
)
from app.database import database

logger = logging.getLogger(__name__)
if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO)

VERIFICATION_COLLECTION = "verification_records"

VERIFY_UNTRUSTED_KEYS = frozenset(
    UNTRUSTED_AUTH_KEYS
    | {
        "verified",
        "verification_passed",
        "skip_verification",
        "force_verified",
        "verification_status",
        "bypass_verification",
        "audit_verified",
        "database_verified",
    }
)

_SENSITIVE_SUMMARY_KEYS = frozenset({
    "file_content",
    "file_path",
    "auth_token",
    "approval_token",
    "enhanced_auth_token",
    "authorization_proof",
    "decision_proof",
    "approval_proof",
    "full_text",
    "password",
    "secret",
})

_NON_MUTATION_AUDIT_FIELDS = frozenset({
    "updated_at",
    "published_at",
    "approval_requested_at",
    "publication_requested_at",
    "recorded_at",
})


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class VerificationCheck(BaseModel):
    check_name: str
    passed: bool
    severity: str = "INFO"  # INFO, WARNING, ERROR
    expected: Any = None
    actual: Any = None
    details: str


class VerificationResult(BaseModel):
    verification_id: str
    execution_id: Optional[str] = None
    command_id: Optional[str] = None
    module: Optional[str] = None
    action_type: Optional[str] = None
    requested_action: Optional[str] = None
    principal_id: Optional[str] = None
    verification_status: VerificationStatus
    expected_result: dict[str, Any] = Field(default_factory=dict)
    actual_result: dict[str, Any] = Field(default_factory=dict)
    checks_performed: list[VerificationCheck] = Field(default_factory=list)
    discrepancies: list[str] = Field(default_factory=list)
    audit_verified: bool = False
    approval_verified: bool = True
    database_verified: bool = False
    document_verified: Optional[bool] = None
    persistence_status: str = "NOT_ATTEMPTED"  # RECORDED, FAILED
    verified_at: str
    failure_reason: Optional[str] = None
    recommended_action: Optional[str] = None
    human_review_required: bool = False


# ---------------------------------------------------------------------------
# Internal Utilities & Sanitization
# ---------------------------------------------------------------------------

def _as_dict(value: Any) -> Optional[dict[str, Any]]:
    if value is None:
        return None
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return dict(value)
    return None


def _enum_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    if hasattr(value, "value"):
        return str(value.value)
    return str(value)


def _parse_iso_dt(raw: Any) -> Optional[datetime]:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        dt = datetime.fromisoformat(raw.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _sanitize_for_storage(obj: Any, depth: int = 0) -> Any:
    if depth > 4:
        return "[TRUNCATED]"
    if isinstance(obj, dict):
        cleaned: dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in _SENSITIVE_SUMMARY_KEYS or "token" in kl or "secret" in kl or "password" in kl:
                continue
            cleaned[str(k)] = _sanitize_for_storage(v, depth + 1)
        return cleaned
    if isinstance(obj, list):
        return [_sanitize_for_storage(item, depth + 1) for item in obj[:25]]
    if isinstance(obj, (bytes, bytearray)):
        return f"<bytes:{len(obj)}>"
    if isinstance(obj, datetime):
        return obj.isoformat()
    if hasattr(obj, "value"):
        return obj.value
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        if isinstance(obj, str) and len(obj) > 300:
            return obj[:300] + "..."
        return obj
    return str(obj)


def _normalize_param_map(
    nlu_dict: Optional[dict[str, Any]],
    payload: Optional[dict[str, Any]],
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    if isinstance(nlu_dict, dict):
        for ent in nlu_dict.get("entities") or []:
            if isinstance(ent, dict) and ent.get("name") and ent.get("value") is not None:
                key = str(ent["name"]).strip().lower().replace(" ", "_")
                if key not in VERIFY_UNTRUSTED_KEYS:
                    params[key] = ent["value"]
    if isinstance(payload, dict):
        for k, v in payload.items():
            key = str(k).strip().lower().replace(" ", "_")
            if key not in VERIFY_UNTRUSTED_KEYS and v is not None:
                params[key] = v
    return params


def _values_match(expected: Any, actual: Any, *, field_name: str = "") -> bool:
    if expected is None and actual is None:
        return True
    if expected is None or actual is None:
        return False

    if isinstance(expected, bool) or isinstance(actual, bool):
        return bool(expected) == bool(actual) and type(expected) is type(actual)

    if field_name == "email":
        return str(expected).strip().lower() == str(actual).strip().lower()

    if isinstance(expected, list) and isinstance(actual, list):
        return [str(x).strip() for x in expected] == [str(x).strip() for x in actual]

    # Numeric tolerant comparison (e.g., "88" vs 88.0)
    try:
        if isinstance(expected, (int, float)) or isinstance(actual, (int, float)):
            return abs(float(expected) - float(actual)) < 1e-6
    except (TypeError, ValueError):
        pass

    return str(expected).strip() == str(actual).strip()


# ---------------------------------------------------------------------------
# Strict Allowlisted Collection & Module Resolvers (Read-Only)
# ---------------------------------------------------------------------------

def _get_student_col():
    return _student_mod.students_collection


def _get_scholarship_col():
    return _scholarship_mod.scholarships_collection


def _get_scholarship_app_col():
    return _scholarship_mod.applications_collection


def _get_attendance_col():
    return _attendance_mod.attendance_collection


def _get_admission_col():
    return _admission_mod.admissions_collection


def _get_exam_col():
    return _examination_mod.examinations_collection


def _get_exam_result_col():
    return _examination_mod.results_collection


def _get_faculty_col():
    return _faculty_mod.faculty_collection


def _get_research_col():
    return _research_mod.research_collection


def _get_document_col():
    return _document_mod.documents_collection


def _resolve_domain_target(
    module: str,
    action_key: str,
    params: dict[str, Any],
    exec_payload: dict[str, Any],
) -> tuple[Optional[Callable[[], Any]], str, Optional[str], dict[str, Any]]:
    """
    Resolve strict allowlisted collection getter, target ID key, resolved target ID,
    and canonical lookup filter for one of the 8 college modules.
    Never accepts dynamic collection names from callers or untrusted payloads.
    """
    norm_action = (action_key or "").strip().lower().replace(" ", "_")

    if module == "Student Management":
        tid = str(params.get("student_id") or exec_payload.get("student_id") or "").strip() or None
        filt = {"student_id": tid} if tid else {}
        return _get_student_col, "student_id", tid, filt

    if module == "Scholarship Management":
        app_doc = exec_payload.get("application") if isinstance(exec_payload.get("application"), dict) else {}
        is_app_op = (
            "application" in norm_action
            or norm_action in {"apply_for_scholarship", "submit_scholarship_application", "approve_scholarship", "reject_scholarship"}
            or bool(params.get("application_id"))
            or bool(exec_payload.get("application_id"))
            or "applications" in exec_payload
        )
        if is_app_op:
            tid = str(
                params.get("application_id")
                or exec_payload.get("application_id")
                or app_doc.get("application_id")
                or ""
            ).strip() or None
            filt: dict[str, Any] = {}
            if tid:
                filt["application_id"] = tid
            elif params.get("student_id") and params.get("scholarship_id"):
                filt = {
                    "student_id": str(params["student_id"]).strip(),
                    "scholarship_id": str(params["scholarship_id"]).strip(),
                }
            return _get_scholarship_app_col, "application_id", tid, filt

        sch_doc = exec_payload.get("scholarship") if isinstance(exec_payload.get("scholarship"), dict) else {}
        tid = str(
            params.get("scholarship_id")
            or exec_payload.get("scholarship_id")
            or sch_doc.get("scholarship_id")
            or ""
        ).strip() or None
        filt = {"scholarship_id": tid} if tid else {}
        return _get_scholarship_col, "scholarship_id", tid, filt

    if module == "Attendance Management":
        tid = str(params.get("student_id") or exec_payload.get("student_id") or "").strip() or None
        filt = {"student_id": tid} if tid else {}
        return _get_attendance_col, "student_id", tid, filt

    if module == "Admission Management":
        app_doc = exec_payload.get("application") if isinstance(exec_payload.get("application"), dict) else {}
        tid = str(
            params.get("application_id")
            or exec_payload.get("application_id")
            or app_doc.get("application_id")
            or ""
        ).strip() or None
        filt = {"application_id": tid} if tid else {}
        return _get_admission_col, "application_id", tid, filt

    if module == "Examination Management":
        res_doc = exec_payload.get("result") if isinstance(exec_payload.get("result"), dict) else {}
        is_marks_op = (
            (("marks" in norm_action or "result" in norm_action) and norm_action not in {"request_result_publication", "publish_examination_results"})
            or bool(params.get("result_id"))
            or bool(res_doc.get("result_id"))
            or "results" in exec_payload
        )
        if is_marks_op:
            rid = str(params.get("result_id") or res_doc.get("result_id") or "").strip() or None
            eid = str(params.get("exam_id") or res_doc.get("exam_id") or "").strip() or None
            sid = str(params.get("student_id") or res_doc.get("student_id") or "").strip() or None
            filt = {}
            if rid:
                filt["result_id"] = rid
            elif eid and sid:
                filt = {"exam_id": eid, "student_id": sid}
            elif sid:
                filt = {"student_id": sid}
            return _get_exam_result_col, "result_id", rid or (f"{eid}:{sid}" if eid and sid else sid), filt

        ex_doc = exec_payload.get("examination") if isinstance(exec_payload.get("examination"), dict) else {}
        tid = str(
            params.get("exam_id")
            or exec_payload.get("exam_id")
            or ex_doc.get("exam_id")
            or ""
        ).strip() or None
        filt = {"exam_id": tid} if tid else {}
        return _get_exam_col, "exam_id", tid, filt

    if module == "Faculty Management":
        fac_doc = exec_payload.get("faculty") if isinstance(exec_payload.get("faculty"), dict) else {}
        tid = str(
            params.get("faculty_id")
            or exec_payload.get("faculty_id")
            or (fac_doc.get("faculty_id") if isinstance(fac_doc, dict) else None)
            or ""
        ).strip() or None
        filt = {"faculty_id": tid} if tid else {}
        return _get_faculty_col, "faculty_id", tid, filt

    if module == "Research Management":
        proj_doc = exec_payload.get("project") if isinstance(exec_payload.get("project"), dict) else {}
        tid = str(
            params.get("project_id")
            or exec_payload.get("project_id")
            or proj_doc.get("project_id")
            or ""
        ).strip() or None
        filt = {"project_id": tid} if tid else {}
        return _get_research_col, "project_id", tid, filt

    if module == "Document Management":
        doc_obj = exec_payload.get("document") if isinstance(exec_payload.get("document"), dict) else {}
        tid = str(
            params.get("document_id")
            or exec_payload.get("document_id")
            or doc_obj.get("document_id")
            or ""
        ).strip() or None
        filt = {"document_id": tid} if tid else {}
        return _get_document_col, "document_id", tid, filt

    return None, "", None, {}


def _expected_fields_for_operation(
    module: str,
    action_type: str,
    action_key: str,
    params: dict[str, Any],
    exec_payload: dict[str, Any],
) -> dict[str, Any]:
    """Derive canonical expected database field values for CREATE / UPDATE checks."""
    norm = (action_key or "").strip().lower().replace(" ", "_")
    expected: dict[str, Any] = {}

    if action_type == "CREATE":
        field_whitelist_by_module = {
            "Student Management": ("student_id", "name", "email", "department", "year", "phone", "percentage"),
            "Scholarship Management": ("scholarship_id", "name", "description", "amount", "minimum_percentage", "student_id"),
            "Attendance Management": ("student_id", "student_name", "department", "attendance_percentage"),
            "Admission Management": ("applicant_name", "email", "phone", "program", "academic_year"),
            "Examination Management": ("exam_name", "subject", "department", "exam_date", "total_marks", "exam_id", "student_id", "marks_obtained"),
            "Faculty Management": ("name", "email", "department", "designation", "subjects"),
            "Research Management": ("title", "description", "department", "student_id", "guide_id", "research_area"),
            "Document Management": ("owner_id", "owner_type", "document_type"),
        }
        p_copy = dict(params)
        if module == "Student Management" and "student_name" in p_copy and "name" not in p_copy:
            p_copy["name"] = p_copy["student_name"]
        if module == "Attendance Management" and "name" in p_copy and "student_name" not in p_copy:
            p_copy["student_name"] = p_copy["name"]
        if module == "Admission Management" and "name" in p_copy and "applicant_name" not in p_copy:
            p_copy["applicant_name"] = p_copy["name"]
        if module == "Faculty Management" and "faculty_name" in p_copy and "name" not in p_copy:
            p_copy["name"] = p_copy["faculty_name"]

        for field in field_whitelist_by_module.get(module, ()):
            if field in p_copy and p_copy[field] is not None:
                expected[field] = (
                    p_copy[field].strip().lower()
                    if field == "email" and isinstance(p_copy[field], str)
                    else (p_copy[field].strip() if isinstance(p_copy[field], str) else p_copy[field])
                )
        if module == "Scholarship Management" and ("application" in norm or "apply" in norm):
            expected.pop("name", None)
            expected["status"] = "SUBMITTED"
        elif module == "Admission Management":
            expected["status"] = "SUBMITTED"
        elif module == "Examination Management" and "exam_id" not in expected and "marks" not in norm:
            expected["status"] = "SCHEDULED"
        elif module == "Examination Management" and "marks" in norm:
            expected["status"] = "RECORDED"
        elif module == "Research Management":
            expected["status"] = "SUBMITTED"
        elif module == "Document Management":
            expected["owner_type"] = str(p_copy.get("owner_type") or "").strip().upper()
            expected["status"] = "UPLOADED"
        return expected

    if action_type == "UPDATE":
        p_copy = dict(params)
        if module == "Student Management" and "student_name" in p_copy and "name" not in p_copy:
            p_copy["name"] = p_copy["student_name"]
        if module == "Attendance Management" and "name" in p_copy and "student_name" not in p_copy:
            p_copy["student_name"] = p_copy["name"]
        if module == "Faculty Management" and "faculty_name" in p_copy and "name" not in p_copy:
            p_copy["name"] = p_copy["faculty_name"]

        update_whitelists = {
            "Student Management": ("name", "email", "department", "year", "phone", "percentage"),
            "Scholarship Management": ("name", "description", "amount", "minimum_percentage", "active", "eligible_years", "department"),
            "Attendance Management": ("student_name", "department", "attendance_percentage"),
            "Admission Management": (),
            "Examination Management": ("exam_name", "subject", "department", "exam_date", "total_marks", "marks_obtained"),
            "Faculty Management": ("name", "email", "department", "designation", "subjects"),
            "Research Management": ("title", "description", "research_area", "guide_id", "progress_percentage", "progress_notes"),
            "Document Management": ("document_type",),
        }
        for field in update_whitelists.get(module, ()):
            if field in p_copy and p_copy[field] is not None:
                expected[field] = (
                    p_copy[field].strip().lower()
                    if field == "email" and isinstance(p_copy[field], str)
                    else (p_copy[field].strip() if isinstance(p_copy[field], str) else p_copy[field])
                )

        # Status transitions
        status_candidate = p_copy.get("new_status") or p_copy.get("status")
        if not status_candidate:
            if norm in {"request_document_verification", "request_verification"}:
                status_candidate = "PENDING_VERIFICATION"
            elif norm in {"request_research_approval", "request_result_publication"}:
                status_candidate = "PENDING_APPROVAL"
            elif norm == "publish_examination_results" or "publish" in norm:
                status_candidate = "PUBLISHED"
            elif "verify" in norm or "approve" in norm:
                status_candidate = "VERIFIED" if module == "Document Management" else "APPROVED"
            elif "reject" in norm:
                status_candidate = "REJECTED"
        is_status_op = (
            module in {"Admission Management"}
            or "status" in norm
            or "approve" in norm
            or "reject" in norm
            or "verify" in norm
            or "publish" in norm
            or "request_" in norm
        )
        if is_status_op and status_candidate:
            expected["status"] = str(status_candidate).strip().upper()
        return expected

    return expected


# ---------------------------------------------------------------------------
# Sub-Verifiers (Read-Only)
# ---------------------------------------------------------------------------

def verify_execution_audit(
    *,
    execution_id: Optional[str],
    command: Optional[str] = None,
    command_id: Optional[str] = None,
    principal_id: Optional[str] = None,
    module: Optional[str] = None,
    action_type: Optional[str] = None,
    requested_action: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    approval_id: Optional[str] = None,
    risk_level: Optional[str] = None,
    risk_result: Optional[dict[str, Any]] = None,
    decision_result: Optional[dict[str, Any]] = None,
    claimed_execution_status: Optional[str] = None,
    claimed_success: Optional[bool] = None,
    db_mutated: Optional[bool] = None,
) -> dict[str, Any]:
    """
    Independently verify execution_logs, execution_idempotency, approval_requests,
    approval_history, and Decision/Risk cryptographic proofs.
    """
    checks: list[VerificationCheck] = []
    discrepancies: list[str] = []
    audit_verified = False
    approval_verified = True
    partial_detected = False
    duplicate_detected = False
    exec_log_snapshot: dict[str, Any] = {}

    clean_exec_id = (execution_id or "").strip()
    if not clean_exec_id:
        discrepancies.append("Missing execution_id for audit verification.")
        checks.append(
            VerificationCheck(
                check_name="execution_id_present",
                passed=False,
                severity="ERROR",
                details="execution_id is required to verify execution audit.",
            )
        )
        return {
            "audit_verified": False,
            "approval_verified": False,
            "partial_detected": False,
            "duplicate_detected": False,
            "checks": checks,
            "discrepancies": discrepancies,
            "exec_log": {},
        }

    # 1. Independently validate Decision & Risk proofs if provided
    if command:
        if isinstance(decision_result, dict) and decision_result:
            dec_ok = verify_decision_result_proof(decision_result, command)
            checks.append(
                VerificationCheck(
                    check_name="decision_cryptographic_proof",
                    passed=dec_ok,
                    severity="INFO" if dec_ok else "ERROR",
                    details="Decision proof verified." if dec_ok else "Decision Agent cryptographic proof failed verification.",
                )
            )
            if not dec_ok:
                discrepancies.append("Decision Agent cryptographic proof failed verification.")
        if isinstance(risk_result, dict) and risk_result:
            rsk_ok = verify_decision_proof(risk_result, command)
            checks.append(
                VerificationCheck(
                    check_name="risk_cryptographic_proof",
                    passed=rsk_ok,
                    severity="INFO" if rsk_ok else "ERROR",
                    details="Risk Assessment proof verified." if rsk_ok else "Risk Assessment cryptographic proof failed verification.",
                )
            )
            if not rsk_ok:
                discrepancies.append("Risk Assessment cryptographic proof failed verification.")

    # 2. Fetch execution_logs record directly from execution_agent database
    exec_col = _execution_mod.database[EXECUTION_AUDIT_COLLECTION]
    try:
        with pymongo.timeout(2.0):
            exec_log = exec_col.find_one({"execution_id": clean_exec_id}, {"_id": 0})
    except Exception as exc:
        err = f"Execution audit lookup failed ({type(exc).__name__})."
        discrepancies.append(err)
        checks.append(VerificationCheck(check_name="execution_audit_lookup", passed=False, severity="ERROR", details=err))
        return {
            "audit_verified": False,
            "approval_verified": False,
            "partial_detected": False,
            "duplicate_detected": False,
            "db_error": True,
            "checks": checks,
            "discrepancies": discrepancies,
            "exec_log": {},
        }

    if not isinstance(exec_log, dict) or exec_log.get("execution_id") != clean_exec_id:
        msg = f"Execution audit record missing for execution_id={clean_exec_id}."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="execution_audit_exists", passed=False, severity="ERROR", details=msg))
        preliminary_act = (action_type or "").upper()
        preliminary_risk = (risk_level or "").upper()
        preliminary_apr_required = (
            preliminary_act in {"UPDATE", "DELETE"}
            or preliminary_risk in {RiskLevel.HIGH.value, RiskLevel.CRITICAL.value}
            or approval_id is not None
            or bool(isinstance(decision_result, dict) and decision_result.get("approval_required"))
            or bool(isinstance(risk_result, dict) and risk_result.get("requires_approval"))
        )
        if preliminary_apr_required and not approval_id:
            apr_msg = f"Mandatory approval reference missing for {preliminary_act} ({preliminary_risk}) execution."
            discrepancies.append(apr_msg)
            checks.append(VerificationCheck(check_name="approval_reference_present", passed=False, severity="ERROR", details=apr_msg))
        return {
            "audit_verified": False,
            "approval_verified": not preliminary_apr_required,
            "partial_detected": bool(db_mutated),
            "duplicate_detected": False,
            "checks": checks,
            "discrepancies": discrepancies,
            "exec_log": {},
        }

    exec_log_snapshot = _sanitize_for_storage(exec_log)
    checks.append(
        VerificationCheck(
            check_name="execution_audit_exists",
            passed=True,
            details=f"Found execution_logs entry for {clean_exec_id}.",
        )
    )

    # Verify audit field bindings
    binding_pairs = [
        ("command_id", command_id, exec_log.get("command_id")),
        ("principal_id", principal_id, exec_log.get("principal_id")),
        ("module", module, exec_log.get("module")),
        ("action_type", action_type, exec_log.get("action_type")),
        ("requested_action", requested_action, exec_log.get("requested_action")),
    ]
    for b_name, exp_b, act_b in binding_pairs:
        if exp_b and str(exp_b).strip() != str(act_b or "").strip():
            msg = f"Execution audit mismatch on '{b_name}': expected={exp_b}, actual={act_b}."
            discrepancies.append(msg)
            checks.append(
                VerificationCheck(
                    check_name=f"audit_binding_{b_name}",
                    passed=False,
                    severity="ERROR",
                    expected=exp_b,
                    actual=act_b,
                    details=msg,
                )
            )

    log_status = str(exec_log.get("status") or "")
    log_audit_status = str(exec_log.get("audit_status") or "")

    # Detect partial execution / incomplete finalization: IN_PROGRESS left behind, or DB mutated when audit wasn't COMPLETED
    if log_status == ExecutionStatus.IN_PROGRESS.value:
        partial_detected = True
        msg = f"Execution audit for {clean_exec_id} remained IN_PROGRESS (partial execution or final audit failure)."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="execution_audit_completed", passed=False, severity="ERROR", expected="COMPLETED", actual=log_status, details=msg))
    elif claimed_execution_status and log_status != claimed_execution_status:
        msg = f"Execution status mismatch: result claims '{claimed_execution_status}', audit record shows '{log_status}'."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="execution_audit_completed", passed=False, severity="ERROR", expected=claimed_execution_status, actual=log_status, details=msg))
    elif claimed_success is True and (log_status != ExecutionStatus.COMPLETED.value or log_audit_status != "RECORDED"):
        msg = f"Execution claimed success, but audit status is status={log_status}, audit_status={log_audit_status}."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="execution_audit_completed", passed=False, severity="ERROR", expected="COMPLETED/RECORDED", actual=f"{log_status}/{log_audit_status}", details=msg))
    else:
        checks.append(
            VerificationCheck(
                check_name="execution_audit_completed",
                passed=True,
                expected=log_status,
                actual=log_status,
                details=f"Audit status={log_status} audit_status={log_audit_status}.",
            )
        )

    # 3. Duplicate execution check by idempotency_key
    effective_idemp = (idempotency_key or exec_log.get("idempotency_key") or "").strip()
    if effective_idemp:
        try:
            with pymongo.timeout(2.0):
                same_idemp_docs = list(
                    exec_col.find(
                        {"idempotency_key": effective_idemp, "status": ExecutionStatus.COMPLETED.value},
                        {"_id": 0, "execution_id": 1},
                    ).limit(10)
                )
            distinct_ids = {str(d.get("execution_id")) for d in same_idemp_docs if isinstance(d, dict) and d.get("execution_id")}
            if len(distinct_ids) > 1:
                duplicate_detected = True
                msg = f"Multiple COMPLETED executions found for idempotency_key '{effective_idemp}': {sorted(distinct_ids)}."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="duplicate_execution_check", passed=False, severity="ERROR", details=msg))
            else:
                checks.append(VerificationCheck(check_name="duplicate_execution_check", passed=True, details="No duplicate COMPLETED executions for idempotency_key."))
        except Exception as exc:
            msg = f"Idempotency duplicate check failed ({type(exc).__name__})."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="duplicate_execution_check", passed=False, severity="ERROR", details=msg))

    # 4. Approval lifecycle verification when required or referenced
    effective_act = (action_type or exec_log.get("action_type") or "").upper()
    effective_risk = (risk_level or exec_log.get("risk_level") or "").upper()
    effective_apr_id = (approval_id or exec_log.get("approval_id") or "").strip() or None
    approval_required = (
        effective_act in {"UPDATE", "DELETE"}
        or effective_risk in {RiskLevel.HIGH.value, RiskLevel.CRITICAL.value}
        or effective_apr_id is not None
        or bool(isinstance(decision_result, dict) and decision_result.get("approval_required"))
        or bool(isinstance(risk_result, dict) and risk_result.get("requires_approval"))
    )

    if approval_required:
        approval_verified = False
        if not effective_apr_id:
            msg = f"Mandatory approval reference missing for {effective_act} ({effective_risk}) execution."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="approval_reference_present", passed=False, severity="ERROR", details=msg))
        else:
            apr_col = _approval_mod.database[APPROVAL_REQUESTS_COLLECTION]
            hist_col = _approval_mod.database[APPROVAL_HISTORY_COLLECTION]
            try:
                with pymongo.timeout(2.0):
                    apr_rec = apr_col.find_one({"approval_id": effective_apr_id}, {"_id": 0})
            except Exception as exc:
                msg = f"Approval store lookup failed ({type(exc).__name__})."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="approval_record_lookup", passed=False, severity="ERROR", details=msg))
                apr_rec = None

            if not isinstance(apr_rec, dict):
                msg = f"Referenced approval record '{effective_apr_id}' does not exist."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="approval_record_exists", passed=False, severity="ERROR", details=msg))
            else:
                apr_issues: list[str] = []
                if apr_rec.get("status") != ApprovalStatus.APPROVED.value:
                    apr_issues.append(f"Approval status is '{apr_rec.get('status')}', expected APPROVED.")

                # Check expiry relative to consumption timestamp (or current time if unconsumed)
                consumed_dt = _parse_iso_dt(apr_rec.get("consumed_at"))
                exp_dt = _parse_iso_dt(apr_rec.get("expiry_time"))
                if exp_dt is None:
                    apr_issues.append("Approval expiry_time is missing or invalid.")
                elif consumed_dt is not None:
                    if exp_dt <= consumed_dt:
                        apr_issues.append("Approval was already expired when consumed.")
                elif _is_approval_expired(apr_rec):
                    apr_issues.append("Approval record is expired.")

                if command and not verify_approval_record_proof(apr_rec, command):
                    apr_issues.append("Approval cryptographic proof failed verification.")
                if principal_id and apr_rec.get("user_id") != principal_id:
                    apr_issues.append(f"Approval user mismatch: expected={principal_id}, actual={apr_rec.get('user_id')}.")
                if module and apr_rec.get("module") != module:
                    apr_issues.append(f"Approval module mismatch: expected={module}, actual={apr_rec.get('module')}.")
                if effective_act and str(apr_rec.get("action_type", "")).upper() != effective_act:
                    apr_issues.append(f"Approval action_type mismatch: expected={effective_act}, actual={apr_rec.get('action_type')}.")

                decided_by = apr_rec.get("decided_by")
                req_user = apr_rec.get("user_id") or principal_id
                if not decided_by or decided_by == req_user:
                    apr_issues.append("Separation-of-duties violation: missing distinct human approver.")

                if exec_log.get("approval_consumed") is not True or apr_rec.get("consumed") is not True:
                    apr_issues.append("Approval consumption flag is missing on execution audit or approval record.")

                # Replay detection across COMPLETED execution logs sharing same approval_id
                try:
                    with pymongo.timeout(2.0):
                        completed_with_apr = list(
                            exec_col.find(
                                {"approval_id": effective_apr_id, "status": ExecutionStatus.COMPLETED.value},
                                {"_id": 0, "execution_id": 1},
                            ).limit(10)
                        )
                    exec_ids_for_apr = {str(d.get("execution_id")) for d in completed_with_apr if isinstance(d, dict) and d.get("execution_id")}
                    if len(exec_ids_for_apr) > 1:
                        duplicate_detected = True
                        apr_issues.append(f"Approval replay detected across executions: {sorted(exec_ids_for_apr)}.")

                    with pymongo.timeout(2.0):
                        consumed_hist = hist_col.find_one(
                            {"approval_id": effective_apr_id, "event_type": "CONSUMED_FOR_EXECUTION"},
                            {"_id": 0, "approval_id": 1},
                        )
                    if not isinstance(consumed_hist, dict):
                        apr_issues.append("Approval history missing CONSUMED_FOR_EXECUTION audit event.")
                except Exception as exc:
                    apr_issues.append(f"Approval history/replay check failed ({type(exc).__name__}).")

                if apr_issues:
                    discrepancies.extend(apr_issues)
                    checks.append(
                        VerificationCheck(
                            check_name="approval_lifecycle_and_bindings",
                            passed=False,
                            severity="ERROR",
                            details="; ".join(apr_issues),
                        )
                    )
                    approval_verified = False
                else:
                    checks.append(
                        VerificationCheck(
                            check_name="approval_lifecycle_and_bindings",
                            passed=True,
                            details=f"Verified APPROVED & single-consumed approval {effective_apr_id}.",
                        )
                    )
                    approval_verified = True

    audit_verified = not any(not c.passed for c in checks) and approval_verified
    return {
        "audit_verified": audit_verified,
        "approval_verified": approval_verified,
        "partial_detected": partial_detected,
        "duplicate_detected": duplicate_detected,
        "checks": checks,
        "discrepancies": discrepancies,
        "exec_log": exec_log_snapshot,
    }


def verify_document_processing(
    *,
    document_id: str,
    reported_result: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Independently verify Document Intelligence state across documents,
    document_extractions, document_validation_logs, and document_processing_logs.
    Never invents or modifies extracted content.
    """
    checks: list[VerificationCheck] = []
    discrepancies: list[str] = []
    clean_id = (document_id or "").strip()
    needs_review = False
    verified = False

    if not clean_id:
        msg = "Missing document_id for Document Intelligence verification."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="document_id_present", passed=False, severity="ERROR", details=msg))
        return {"document_verified": False, "needs_review": True, "checks": checks, "discrepancies": discrepancies, "actual": {}}

    try:
        with pymongo.timeout(2.0):
            doc_rec = _document_mod.documents_collection.find_one({"document_id": clean_id}, {"_id": 0, "file_path": 0})
            ext_records = list(_document_mod.document_extractions_collection.find({"document_id": clean_id}, {"_id": 0}).limit(50))
            val_records = list(_document_mod.document_validation_logs_collection.find({"document_id": clean_id}, {"_id": 0}).limit(50))
            proc_logs = list(_document_mod.document_processing_logs_collection.find({"document_id": clean_id}, {"_id": 0}).limit(50))
    except Exception as exc:
        msg = f"Document store lookup failed ({type(exc).__name__})."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="document_db_lookup", passed=False, severity="ERROR", details=msg))
        return {"document_verified": False, "needs_review": True, "db_error": True, "checks": checks, "discrepancies": discrepancies, "actual": {}}

    if not isinstance(doc_rec, dict):
        msg = f"Document record '{clean_id}' missing in documents collection."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="document_record_exists", passed=False, severity="ERROR", details=msg))
        return {"document_verified": False, "needs_review": True, "checks": checks, "discrepancies": discrepancies, "actual": {}}

    latest_ext = sorted(ext_records, key=lambda r: str(r.get("extracted_at", "")))[-1] if ext_records else None
    latest_val = sorted(val_records, key=lambda r: str(r.get("validated_at", "")))[-1] if val_records else None

    proc_status = str(doc_rec.get("processing_status") or "")
    val_status = str(doc_rec.get("validation_status") or "")
    reported = reported_result if isinstance(reported_result, dict) else {}
    reported_proc_status = reported.get("processing_status")

    actual_summary: dict[str, Any] = {
        "document_id": clean_id,
        "processing_status": proc_status,
        "validation_status": val_status,
        "classified_category": doc_rec.get("classified_category"),
        "human_review_required": bool(doc_rec.get("human_review_required")),
        "extraction_present": isinstance(latest_ext, dict),
        "validation_present": isinstance(latest_val, dict),
        "processing_log_count": len(proc_logs),
    }

    if reported_proc_status and str(reported_proc_status) != proc_status:
        msg = f"Document processing_status mismatch: reported='{reported_proc_status}', DB='{proc_status}'."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="document_processing_status_match", passed=False, severity="ERROR", expected=reported_proc_status, actual=proc_status, details=msg))

    if not isinstance(latest_ext, dict) or not isinstance(latest_val, dict):
        msg = f"Missing persisted extraction ({bool(latest_ext)}) or validation log ({bool(latest_val)}) for '{clean_id}'."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="document_extraction_and_validation_logs_exist", passed=False, severity="ERROR", details=msg))
        return {"document_verified": False, "needs_review": True, "checks": checks, "discrepancies": discrepancies, "actual": actual_summary}

    if not proc_logs:
        msg = f"No document_processing_logs audit entries found for '{clean_id}'."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="document_processing_logs_exist", passed=False, severity="ERROR", details=msg))
    else:
        checks.append(VerificationCheck(check_name="document_processing_logs_exist", passed=True, details=f"Found {len(proc_logs)} processing audit logs."))

    ext_fields = latest_ext.get("extracted_fields") or {}
    total_pages = int(latest_ext.get("total_pages") or 0)
    ocr_used = bool(latest_ext.get("ocr_used"))
    pages_meta = latest_ext.get("pages_metadata") or []

    # OCR_UNAVAILABLE / UNREADABLE / FAILED integrity checks
    if proc_status in {"OCR_UNAVAILABLE", "UNREADABLE", "FAILED"}:
        if ext_fields:
            msg = f"Fabricated extracted_fields found for non-extracted document (status={proc_status})."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="no_fabricated_extraction", passed=False, severity="ERROR", details=msg))
        elif val_status == "VALID":
            msg = f"Validation falsely marked VALID when processing_status={proc_status}."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="unreadable_not_marked_valid", passed=False, severity="ERROR", details=msg))
        else:
            needs_review = True
            checks.append(
                VerificationCheck(
                    check_name="ocr_or_unreadable_status_honesty",
                    passed=True,
                    severity="WARNING",
                    expected=proc_status,
                    actual=proc_status,
                    details=f"Document status={proc_status} accurately persisted as validation={val_status} with review required.",
                )
            )
            verified = True
    elif proc_status == "EXTRACTED":
        # Verify valid source page references
        invalid_pages: list[str] = []
        for fname, fmeta in ext_fields.items():
            if not isinstance(fmeta, dict):
                continue
            sp = fmeta.get("source_page")
            if not isinstance(sp, int) or sp < 1 or (total_pages > 0 and sp > total_pages):
                invalid_pages.append(f"{fname}:{sp}")
        if invalid_pages:
            msg = f"Invalid source_page references in persisted extraction: {', '.join(invalid_pages)} (total_pages={total_pages})."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="source_page_references_valid", passed=False, severity="ERROR", details=msg))
        else:
            checks.append(VerificationCheck(check_name="source_page_references_valid", passed=True, details=f"All source_page references valid within 1..{max(1, total_pages)}."))

        # Check reported extraction matches stored DB extraction
        rep_ext = reported.get("extraction") if isinstance(reported.get("extraction"), dict) else {}
        rep_fields = rep_ext.get("extracted_fields") if isinstance(rep_ext.get("extracted_fields"), dict) else None
        if rep_fields is not None:
            rep_keys = sorted(rep_fields.keys())
            db_keys = sorted(ext_fields.keys())
            mismatched_vals = [
                k for k in set(rep_keys) & set(db_keys)
                if not _values_match(
                    rep_fields[k].get("value") if isinstance(rep_fields[k], dict) else rep_fields[k],
                    ext_fields[k].get("value") if isinstance(ext_fields[k], dict) else ext_fields[k],
                )
            ]
            if rep_keys != db_keys or mismatched_vals:
                msg = f"Stored extraction differs from reported extraction (keys match={rep_keys == db_keys}, value mismatches={mismatched_vals})."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="extraction_persistence_match", passed=False, severity="ERROR", details=msg))
            else:
                checks.append(VerificationCheck(check_name="extraction_persistence_match", passed=True, details="Reported extraction matches persisted MongoDB extraction."))

        # Check OCR metadata consistency
        ocr_methods = {str(p.get("extraction_method") or "") for p in pages_meta if isinstance(p, dict)}
        if ocr_used and not (ocr_methods & {"PDF_OCR", "IMAGE_OCR"}):
            msg = f"Document marked ocr_used=True, but pages_metadata methods are {sorted(ocr_methods)}."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="ocr_metadata_consistency", passed=False, severity="ERROR", details=msg))
        else:
            checks.append(VerificationCheck(check_name="ocr_metadata_consistency", passed=True, details=f"OCR metadata consistent (ocr_used={ocr_used}, methods={sorted(ocr_methods)})."))

        # Check validation consistency & missing-fields / injection review enforcement
        db_val_status = str(latest_val.get("validation_status") or "")
        missing_req = list(latest_val.get("missing_required_fields") or [])
        inj_detected = bool(latest_ext.get("injection_signals_detected"))
        if db_val_status != val_status:
            msg = f"documents.validation_status '{val_status}' conflicts with validation log '{db_val_status}'."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="validation_status_match", passed=False, severity="ERROR", expected=db_val_status, actual=val_status, details=msg))
        elif (missing_req or inj_detected) and val_status == "VALID":
            msg = "Missing required fields or prompt injection signals present, yet validation marked VALID."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="missing_fields_review_enforcement", passed=False, severity="ERROR", details=msg))
        else:
            checks.append(VerificationCheck(check_name="validation_status_match", passed=True, details=f"Validation status {val_status} verified cleanly."))
            if doc_rec.get("human_review_required") or val_status in {"NEEDS_REVIEW", "INVALID"} or missing_req or inj_detected:
                needs_review = True
            verified = not discrepancies
    else:
        needs_review = True
        msg = f"Document processing_status is '{proc_status}', awaiting extraction."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="document_processing_state", passed=False, severity="WARNING", details=msg))

    if discrepancies and proc_status not in {"OCR_UNAVAILABLE"}:
        verified = False

    actual_summary["missing_required_fields"] = latest_val.get("missing_required_fields", [])
    actual_summary["ocr_used"] = ocr_used
    return {
        "document_verified": verified and not discrepancies,
        "needs_review": needs_review,
        "checks": checks,
        "discrepancies": discrepancies,
        "actual": actual_summary,
    }


_DOC_PROCESS_ACTIONS = frozenset({
    "process_document", "analyze_document", "analyse_document",
    "upload_and_analyze", "upload_and_analyse",
    "analyze_marksheet", "analyse_marksheet",
    "extract_document", "validate_document", "classify_document",
    "check_missing_details", "check_document_validation",
    "check_document_missing_details", "extract_student_information",
    "extract_information", "extract_details",
    "process", "analyze", "analyse", "extract", "validate", "classify",
})
_DOC_PROCESS_NOUNS = (
    "document", "document_record", "uploaded_document",
    "document_details", "missing_details", "marksheet",
)


def _is_doc_process_action(module: Optional[str], action_key: str) -> bool:
    return module == "Document Management" and _matches_action(
        action_key,
        _DOC_PROCESS_ACTIONS,
        ("process", "analyze", "analyse", "extract", "validate", "classify", "check"),
        _DOC_PROCESS_NOUNS,
    )


def _verify_read_operation(
    *,
    module: str,
    action_key: str,
    col: Any,
    id_key: str,
    target_id: Optional[str],
    filt: dict[str, Any],
    params: dict[str, Any],
    exec_payload: dict[str, Any],
    claimed_success: Optional[bool],
) -> tuple[bool, bool, dict[str, Any], list[VerificationCheck], list[str]]:
    checks: list[VerificationCheck] = []
    discrepancies: list[str] = []
    actual: dict[str, Any] = {}

    if _is_doc_process_action(module, action_key):
        doc_ver = verify_document_processing(
            document_id=str(target_id or ""),
            reported_result=exec_payload,
        )
        checks.extend(doc_ver["checks"])
        discrepancies.extend(doc_ver["discrepancies"])
        return (
            bool(doc_ver["document_verified"]),
            bool(doc_ver.get("needs_review")),
            doc_ver["actual"],
            checks,
            discrepancies,
        )

    # Eligibility calculation check across Student + Scholarship collections
    if module == "Scholarship Management" and "eligibility" in action_key:
        sid = str(params.get("student_id") or exec_payload.get("student_id") or "").strip()
        sch_id = str(params.get("scholarship_id") or exec_payload.get("scholarship_id") or "").strip()
        stu = _get_student_col().find_one({"student_id": sid}, {"_id": 0}) if sid else None
        if not sch_id:
            if not isinstance(stu, dict):
                msg = f"Eligibility check target student '{sid}' missing in MongoDB."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="eligibility_student_exists", passed=False, severity="ERROR", details=msg))
                return False, False, {"student_found": False}, checks, discrepancies
            active_count = len(list(_get_scholarship_col().find({"active": True}, {"_id": 0}).limit(100)))
            claimed_checked = exec_payload.get("total_checked")
            if claimed_checked is not None and int(claimed_checked) != active_count:
                msg = f"Eligibility scan count mismatch: claimed={claimed_checked}, active scholarships in DB={active_count}."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="eligibility_scan_count", passed=False, severity="ERROR", expected=claimed_checked, actual=active_count, details=msg))
                return False, False, {"student_found": True, "active_scholarships": active_count}, checks, discrepancies
            checks.append(VerificationCheck(check_name="eligibility_scan_verified", passed=True, details=f"Verified eligibility evaluation across {active_count} active scholarships."))
            return True, False, {"student_found": True, "active_scholarships": active_count}, checks, discrepancies

        sch = _get_scholarship_col().find_one({"scholarship_id": sch_id}, {"_id": 0}) if sch_id else None
        actual = {"student_found": isinstance(stu, dict), "scholarship_found": isinstance(sch, dict)}
        if not isinstance(stu, dict) or not isinstance(sch, dict):
            msg = f"Eligibility check target missing in MongoDB (student={actual['student_found']}, scholarship={actual['scholarship_found']})."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="eligibility_targets_exist", passed=False, severity="ERROR", details=msg))
            return False, False, actual, checks, discrepancies
        pct = stu.get("percentage")
        min_pct = sch.get("minimum_percentage")
        expected_eligible = bool(sch.get("active", False) and pct is not None and float(pct) >= float(min_pct))
        claimed_eligible = exec_payload.get("eligible")
        if claimed_eligible is not None and bool(claimed_eligible) != expected_eligible:
            msg = f"Eligibility mismatch: claimed={claimed_eligible}, DB computes={expected_eligible}."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="eligibility_computation", passed=False, severity="ERROR", expected=expected_eligible, actual=claimed_eligible, details=msg))
            return False, False, actual, checks, discrepancies
        checks.append(VerificationCheck(check_name="eligibility_computation", passed=True, details="Verified eligibility against live student and scholarship records."))
        return True, False, actual, checks, discrepancies

    # Single-record READ
    if target_id and filt:
        rec = col.find_one(filt, {"_id": 0})
        if not isinstance(rec, dict):
            msg = f"READ verification failed: {module} record '{target_id}' not found in MongoDB."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="read_record_exists", passed=False, severity="ERROR", expected=target_id, actual=None, details=msg))
            return False, False, {"found": False, id_key: target_id}, checks, discrepancies

        actual = {"found": True, id_key: rec.get(id_key), **{k: rec.get(k) for k in ("name", "title", "department", "status", "exam_name") if k in rec}}
        # Verify Examination percentage/statistics calculation readback
        if module == "Examination Management" and ("calculate" in action_key or "percentage" in action_key or "statistics" in action_key):
            res_rows = list(_get_exam_result_col().find({"exam_id": target_id}, {"_id": 0}).limit(500))
            claimed_tot = exec_payload.get("total_students")
            if claimed_tot is not None and int(claimed_tot) != len(res_rows):
                msg = f"Exam statistics count mismatch: reported={claimed_tot}, DB results={len(res_rows)}."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="exam_statistics_count", passed=False, severity="ERROR", expected=len(res_rows), actual=claimed_tot, details=msg))
                return False, False, actual, checks, discrepancies
            actual["result_rows"] = len(res_rows)

        # Verify returned single-entity payload matches stored DB record
        nested_key_map = {
            "Student Management": "student",
            "Scholarship Management": "scholarship",
            "Attendance Management": "attendance",
            "Admission Management": "application",
            "Examination Management": "examination",
            "Faculty Management": "faculty",
            "Research Management": "project",
            "Document Management": "document",
        }
        nested = exec_payload.get(nested_key_map.get(module, "")) if isinstance(exec_payload, dict) else None
        if isinstance(nested, dict):
            if id_key in nested and str(nested.get(id_key)) != str(rec.get(id_key)):
                msg = f"READ returned entity ID mismatch: returned={nested.get(id_key)}, DB={rec.get(id_key)}."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="read_entity_id_match", passed=False, severity="ERROR", expected=rec.get(id_key), actual=nested.get(id_key), details=msg))
                return False, False, actual, checks, discrepancies
            for chk_k in ("name", "email", "department", "status", "title", "designation"):
                if chk_k in nested and chk_k in rec and not _values_match(rec[chk_k], nested[chk_k], field_name=chk_k):
                    msg = f"READ returned field mismatch on '{chk_k}': returned={nested[chk_k]}, DB={rec[chk_k]}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name=f"read_field_{chk_k}", passed=False, severity="ERROR", expected=rec[chk_k], actual=nested[chk_k], details=msg))
                    return False, False, actual, checks, discrepancies

        checks.append(VerificationCheck(check_name="read_record_verified", passed=True, details=f"Verified {module} record '{target_id}' against MongoDB."))
        return True, False, actual, checks, discrepancies

    # Filtered Search / List READ (including Attendance Management threshold & summary queries)
    if module == "Attendance Management":
        raw_dept = params.get("department") or exec_payload.get("department")
        dept = "" if str(raw_dept or "").strip().upper() == "ALL" else str(raw_dept or "").strip()
        threshold_raw = params.get("threshold") if params.get("threshold") is not None else exec_payload.get("threshold")
        condition = str(params.get("condition") or exec_payload.get("condition") or "below").strip().lower()
        q: dict[str, Any] = {}
        if dept:
            q["department"] = {"$regex": f"^{re.escape(dept)}$", "$options": "i"}
        rows = list(col.find(q, {"_id": 0}).limit(200))
        if "total_students" in exec_payload and "matching_students" not in exec_payload:
            claimed_total = exec_payload.get("total_students")
            actual = {"total_students": len(rows), "department": dept or "ALL"}
            if claimed_total is not None and int(claimed_total) != len(rows):
                msg = f"Attendance summary count mismatch: reported={claimed_total}, DB={len(rows)}."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="attendance_summary_count", passed=False, severity="ERROR", expected=claimed_total, actual=len(rows), details=msg))
                return False, False, actual, checks, discrepancies
            checks.append(VerificationCheck(check_name="attendance_summary_count", passed=True, details=f"Verified attendance summary ({len(rows)} records)."))
            return True, False, actual, checks, discrepancies
        if threshold_raw is not None:
            thresh = float(threshold_raw)
            if condition == "below":
                matched_rows = [r for r in rows if float(r.get("attendance_percentage", 0)) < thresh]
            elif condition == "above":
                matched_rows = [r for r in rows if float(r.get("attendance_percentage", 0)) > thresh]
            else:
                matched_rows = [r for r in rows if float(r.get("attendance_percentage", 0)) == thresh]
        else:
            matched_rows = rows
        actual = {"matching_students": len(matched_rows), "department": dept}
        claimed_cnt = exec_payload.get("matching_students")
        if claimed_cnt is not None and int(claimed_cnt) != len(matched_rows):
            msg = f"Attendance search count mismatch: execution reported {claimed_cnt}, MongoDB contains {len(matched_rows)}."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="attendance_readback_count", passed=False, severity="ERROR", expected=claimed_cnt, actual=len(matched_rows), details=msg))
            return False, False, actual, checks, discrepancies
        checks.append(VerificationCheck(check_name="attendance_readback_count", passed=True, expected=len(matched_rows), actual=len(matched_rows), details=f"Verified {len(matched_rows)} attendance records in MongoDB."))
        return True, False, actual, checks, discrepancies

    # Generic list/search across other modules: verify records exist consistently in MongoDB
    list_keys = ("students", "scholarships", "applications", "examinations", "results", "faculty", "projects", "documents")
    returned_items = None
    for lk in list_keys:
        if isinstance(exec_payload.get(lk), list):
            returned_items = exec_payload[lk]
            break

    all_matching = list(col.find(filt, {"_id": 0}).limit(100)) if filt else list(col.find({}, {"_id": 0}).limit(100))
    actual = {"collection_records_found": len(all_matching)}
    if returned_items is not None:
        if id_key and returned_items:
            db_ids = {str(d.get(id_key)) for d in all_matching if isinstance(d, dict) and d.get(id_key)}
            returned_ids = {str(item.get(id_key)) for item in returned_items if isinstance(item, dict) and item.get(id_key)}
            missing_in_db = sorted(returned_ids - db_ids)
            if missing_in_db:
                msg = f"READ returned IDs absent from MongoDB: {missing_in_db}."
                discrepancies.append(msg)
                checks.append(VerificationCheck(check_name="search_results_exist_in_db", passed=False, severity="ERROR", details=msg))
                return False, False, actual, checks, discrepancies
        checks.append(VerificationCheck(check_name="search_results_exist_in_db", passed=True, details=f"Verified returned {len(returned_items)} items exist in MongoDB."))
        return True, False, actual, checks, discrepancies

    checks.append(VerificationCheck(check_name="collection_accessible", passed=True, details=f"Readback verified ({len(all_matching)} records inspected)."))
    return True, False, actual, checks, discrepancies


def verify_database_state(
    *,
    module: Optional[str],
    action_type: Optional[str],
    requested_action: Optional[str],
    params: dict[str, Any],
    exec_payload: Optional[dict[str, Any]] = None,
    claimed_success: Optional[bool] = None,
    pre_snapshot: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Independently verify actual MongoDB state across any of the 8 supported domain modules.
    Strictly read-only: never executes insert, update, delete, or arbitrary queries.
    """
    checks: list[VerificationCheck] = []
    discrepancies: list[str] = []
    payload_dict = exec_payload if isinstance(exec_payload, dict) else {}

    if not module or module not in SUPPORTED_MODULES:
        msg = f"Unsupported or missing module '{module}' for database verification."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="module_allowlist", passed=False, severity="ERROR", details=msg))
        return {"database_verified": False, "needs_review": False, "expected": {}, "actual": {}, "checks": checks, "discrepancies": discrepancies}

    act_type = (action_type or "").strip().upper()
    action_key = (requested_action or "").strip().lower().replace(" ", "_")
    col_getter, id_key, target_id, filt = _resolve_domain_target(module, action_key, params, payload_dict)
    if col_getter is None:
        msg = f"No allowlisted collection mapping for {module}/{action_key}."
        discrepancies.append(msg)
        checks.append(VerificationCheck(check_name="collection_allowlist", passed=False, severity="ERROR", details=msg))
        return {"database_verified": False, "needs_review": False, "expected": {}, "actual": {}, "checks": checks, "discrepancies": discrepancies}

    col = col_getter()
    expected_fields = _expected_fields_for_operation(module, act_type, action_key, params, payload_dict)
    expected_summary: dict[str, Any] = {"action_type": act_type, "id_key": id_key, "target_id": target_id, "fields": expected_fields}

    try:
        with pymongo.timeout(2.0):
            if _is_doc_process_action(module, action_key):
                doc_ver = verify_document_processing(
                    document_id=str(target_id or ""),
                    reported_result=payload_dict,
                )
                checks.extend(doc_ver["checks"])
                discrepancies.extend(doc_ver["discrepancies"])
                return {
                    "database_verified": bool(doc_ver["document_verified"]),
                    "needs_review": bool(doc_ver.get("needs_review")),
                    "expected": _sanitize_for_storage(expected_summary),
                    "actual": _sanitize_for_storage(doc_ver["actual"]),
                    "checks": checks,
                    "discrepancies": discrepancies,
                }

            if act_type == ActionType.READ.value:
                db_ok, needs_rev, actual, r_checks, r_disc = _verify_read_operation(
                    module=module,
                    action_key=action_key,
                    col=col,
                    id_key=id_key,
                    target_id=target_id,
                    filt=filt,
                    params=params,
                    exec_payload=payload_dict,
                    claimed_success=claimed_success,
                )
                checks.extend(r_checks)
                discrepancies.extend(r_disc)
                return {
                    "database_verified": db_ok,
                    "needs_review": needs_rev,
                    "expected": _sanitize_for_storage(expected_summary),
                    "actual": _sanitize_for_storage(actual),
                    "checks": checks,
                    "discrepancies": discrepancies,
                }

            if act_type == ActionType.CREATE.value:
                if not filt:
                    msg = f"Missing target identifier ({id_key}) to verify CREATE in {module}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="create_identifier_present", passed=False, severity="ERROR", details=msg))
                    return {"database_verified": False, "needs_review": True, "expected": _sanitize_for_storage(expected_summary), "actual": {}, "checks": checks, "discrepancies": discrepancies}

                matches = list(col.find(filt, {"_id": 0}).limit(5))
                if not matches:
                    msg = f"CREATE verification failed: expected record {filt} was not found in MongoDB."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="create_record_persisted", passed=False, severity="ERROR", expected=filt, actual=None, details=msg))
                    return {"database_verified": False, "needs_review": False, "expected": _sanitize_for_storage(expected_summary), "actual": {"found": False}, "checks": checks, "discrepancies": discrepancies}

                if len(matches) > 1:
                    msg = f"Duplicate records detected for {filt} in {module} (count={len(matches)})."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="create_uniqueness", passed=False, severity="ERROR", expected=1, actual=len(matches), details=msg))
                    return {"database_verified": False, "needs_review": True, "expected": _sanitize_for_storage(expected_summary), "actual": {"count": len(matches)}, "checks": checks, "discrepancies": discrepancies}

                rec = matches[0]
                if not isinstance(rec, dict):
                    msg = f"Unexpected non-document returned by MongoDB for {filt}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="create_record_persisted", passed=False, severity="ERROR", details=msg))
                    return {"database_verified": False, "needs_review": False, "expected": _sanitize_for_storage(expected_summary), "actual": {}, "checks": checks, "discrepancies": discrepancies}

                # Check secondary email uniqueness where applicable
                if module in {"Student Management", "Faculty Management"} and expected_fields.get("email"):
                    dup_emails = list(col.find({"email": expected_fields["email"]}, {"_id": 0}).limit(5))
                    if len(dup_emails) > 1:
                        msg = f"Duplicate email detected in {module}: {expected_fields['email']} (count={len(dup_emails)})."
                        discrepancies.append(msg)
                        checks.append(VerificationCheck(check_name="unique_email_check", passed=False, severity="ERROR", expected=1, actual=len(dup_emails), details=msg))

                mismatches: list[str] = []
                for f_name, exp_val in expected_fields.items():
                    if not _values_match(exp_val, rec.get(f_name), field_name=f_name):
                        mismatches.append(f"{f_name} (expected={exp_val!r}, actual={rec.get(f_name)!r})")
                if mismatches:
                    msg = f"Created record field mismatches in {module}: {', '.join(mismatches)}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="create_fields_match", passed=False, severity="ERROR", expected=expected_fields, actual=_sanitize_for_storage(rec), details=msg))
                else:
                    checks.append(VerificationCheck(check_name="create_record_verified", passed=True, details=f"Created {module} record {filt} persisted with matching fields."))

                return {
                    "database_verified": not discrepancies,
                    "needs_review": False,
                    "expected": _sanitize_for_storage(expected_summary),
                    "actual": _sanitize_for_storage(rec),
                    "checks": checks,
                    "discrepancies": discrepancies,
                }

            if act_type == ActionType.UPDATE.value:
                if not filt:
                    msg = f"Missing target identifier ({id_key}) to verify UPDATE in {module}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="update_identifier_present", passed=False, severity="ERROR", details=msg))
                    return {"database_verified": False, "needs_review": True, "expected": _sanitize_for_storage(expected_summary), "actual": {}, "checks": checks, "discrepancies": discrepancies}

                matches = list(col.find(filt, {"_id": 0}).limit(5))
                if not matches:
                    msg = f"UPDATE verification failed: target record {filt} missing in MongoDB."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="update_record_exists", passed=False, severity="ERROR", expected=filt, actual=None, details=msg))
                    return {"database_verified": False, "needs_review": False, "expected": _sanitize_for_storage(expected_summary), "actual": {"found": False}, "checks": checks, "discrepancies": discrepancies}

                if len(matches) > 1:
                    msg = f"Duplicate target records detected during UPDATE check for {filt}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="update_uniqueness", passed=False, severity="ERROR", details=msg))
                    return {"database_verified": False, "needs_review": True, "expected": _sanitize_for_storage(expected_summary), "actual": {"count": len(matches)}, "checks": checks, "discrepancies": discrepancies}

                rec = matches[0]
                if id_key in expected_summary and target_id and ":" not in str(target_id):
                    if str(rec.get(id_key) or "") != str(target_id):
                        msg = f"Incorrect entity ID in database: expected={target_id}, actual={rec.get(id_key)}."
                        discrepancies.append(msg)
                        checks.append(VerificationCheck(check_name="update_entity_id", passed=False, severity="ERROR", expected=target_id, actual=rec.get(id_key), details=msg))

                mismatches = []
                for f_name, exp_val in expected_fields.items():
                    if not _values_match(exp_val, rec.get(f_name), field_name=f_name):
                        mismatches.append(f"{f_name} (expected={exp_val!r}, actual={rec.get(f_name)!r})")
                if mismatches:
                    msg = f"Incomplete or incorrect UPDATE in {module}: {', '.join(mismatches)}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="update_fields_match", passed=False, severity="ERROR", expected=expected_fields, actual=_sanitize_for_storage(rec), details=msg))
                else:
                    checks.append(VerificationCheck(check_name="update_fields_match", passed=True, details=f"Verified updated fields in {module} for {filt}."))

                # Detect unexpected field mutations when pre_snapshot is available
                if isinstance(pre_snapshot, dict) and pre_snapshot:
                    allowed_changed = set(expected_fields.keys()) | _NON_MUTATION_AUDIT_FIELDS
                    if module == "Examination Management" and "marks_obtained" in expected_fields:
                        allowed_changed |= {"percentage", "grade"}
                    if module == "Document Management" and expected_fields.get("status"):
                        allowed_changed |= {"verified", "verified_at"}
                    unexpected_changes: list[str] = []
                    for key in set(pre_snapshot.keys()) | set(rec.keys()):
                        if key in allowed_changed or key == "_id":
                            continue
                        if not _values_match(pre_snapshot.get(key), rec.get(key), field_name=key):
                            unexpected_changes.append(f"{key} ({pre_snapshot.get(key)!r} -> {rec.get(key)!r})")
                    if unexpected_changes:
                        msg = f"Unexpected field modifications detected in {module}: {', '.join(unexpected_changes)}."
                        discrepancies.append(msg)
                        checks.append(VerificationCheck(check_name="no_unexpected_modifications", passed=False, severity="ERROR", details=msg))
                    else:
                        checks.append(VerificationCheck(check_name="no_unexpected_modifications", passed=True, details="No unrelated business fields were modified."))

                return {
                    "database_verified": not discrepancies,
                    "needs_review": False,
                    "expected": _sanitize_for_storage(expected_summary),
                    "actual": _sanitize_for_storage(rec),
                    "checks": checks,
                    "discrepancies": discrepancies,
                }

            if act_type == ActionType.DELETE.value:
                if not filt:
                    msg = f"Missing target identifier ({id_key}) to verify DELETE in {module}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="delete_identifier_present", passed=False, severity="ERROR", details=msg))
                    return {"database_verified": False, "needs_review": True, "expected": _sanitize_for_storage(expected_summary), "actual": {}, "checks": checks, "discrepancies": discrepancies}

                remaining = list(col.find(filt, {"_id": 0}).limit(5))
                if remaining:
                    msg = f"DELETE verification failed: record {filt} still exists in {module}."
                    discrepancies.append(msg)
                    checks.append(VerificationCheck(check_name="delete_record_absent", passed=False, severity="ERROR", expected="ABSENT", actual=f"EXISTS({len(remaining)})", details=msg))
                    return {"database_verified": False, "needs_review": False, "expected": _sanitize_for_storage(expected_summary), "actual": {"still_exists": True, "count": len(remaining)}, "checks": checks, "discrepancies": discrepancies}

                checks.append(VerificationCheck(check_name="delete_record_absent", passed=True, details=f"Confirmed {filt} is absent from MongoDB after DELETE."))

                # Verify unrelated records remain intact when pre_snapshot context is provided
                if isinstance(pre_snapshot, dict):
                    sibling_ids = pre_snapshot.get("unrelated_ids")
                    if isinstance(sibling_ids, list) and id_key:
                        missing_siblings = [
                            sid for sid in sibling_ids
                            if col.find_one({id_key: sid}, {"_id": 1}) is None
                        ]
                        if missing_siblings:
                            msg = f"Unrelated records unexpectedly missing after DELETE: {missing_siblings}."
                            discrepancies.append(msg)
                            checks.append(VerificationCheck(check_name="unrelated_records_intact", passed=False, severity="ERROR", details=msg))
                        else:
                            checks.append(VerificationCheck(check_name="unrelated_records_intact", passed=True, details="Verified unrelated records remain untouched."))

                return {
                    "database_verified": not discrepancies,
                    "needs_review": False,
                    "expected": _sanitize_for_storage(expected_summary),
                    "actual": {"found": False, "deleted": True},
                    "checks": checks,
                    "discrepancies": discrepancies,
                }

    except Exception as exc:
        err = f"MongoDB verification readback failed ({type(exc).__name__})."
        discrepancies.append(err)
        checks.append(VerificationCheck(check_name="mongodb_readback", passed=False, severity="ERROR", details=err))
        return {
            "database_verified": False,
            "needs_review": True,
            "db_error": True,
            "expected": _sanitize_for_storage(expected_summary),
            "actual": {},
            "checks": checks,
            "discrepancies": discrepancies,
        }

    msg = f"Unsupported action_type '{act_type}' for database verification."
    discrepancies.append(msg)
    checks.append(VerificationCheck(check_name="action_type_allowlist", passed=False, severity="ERROR", details=msg))
    return {"database_verified": False, "needs_review": False, "expected": {}, "actual": {}, "checks": checks, "discrepancies": discrepancies}


# ---------------------------------------------------------------------------
# Verification Record Persistence (Mandatory Fail-Closed Audit)
# ---------------------------------------------------------------------------

def _persist_verification_record(result: VerificationResult) -> tuple[bool, Optional[str]]:
    doc = result.model_dump(mode="json")
    try:
        with pymongo.timeout(2.0):
            database[VERIFICATION_COLLECTION].insert_one(doc)
        return True, None
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error("Failed persisting verification record %s: %s", result.verification_id, err_name)
        return False, f"Verification persistence failed ({err_name})."


# ---------------------------------------------------------------------------
# Primary Verification Agent Entrypoint
# ---------------------------------------------------------------------------

def verify_execution_result(
    *,
    execution_result: Optional[Union[ExecutionResult, dict[str, Any]]] = None,
    execution_id: Optional[str] = None,
    command: Optional[str] = None,
    command_id: Optional[str] = None,
    nlu_result: Optional[Union[NLUResult, dict[str, Any]]] = None,
    risk_result: Optional[Union[RiskDecisionResult, dict[str, Any]]] = None,
    decision_result: Optional[Union[DecisionAgentResult, dict[str, Any]]] = None,
    approval_result: Optional[Union[ApprovalResult, dict[str, Any]]] = None,
    document_intelligence_result: Optional[dict[str, Any]] = None,
    payload: Optional[dict[str, Any]] = None,
    pre_snapshot: Optional[dict[str, Any]] = None,
    untrusted_context: Optional[dict[str, Any]] = None,
    persist: bool = True,
) -> VerificationResult:
    """
    Independently verify an Execution Agent result by reading MongoDB domain collections,
    execution audit logs, approval records, cryptographic proofs, and Document Intelligence state.
    Never trusts Execution Agent's success flag or frontend claims. Fails closed on persistence errors.
    """
    verification_id = f"VER-{uuid4().hex[:10].upper()}"
    verified_at = datetime.now(timezone.utc).isoformat()
    exec_dict = _as_dict(execution_result) or {}
    nlu_dict = _as_dict(nlu_result)
    risk_dict = _as_dict(risk_result)
    dec_dict = _as_dict(decision_result)
    apr_dict = _as_dict(approval_result)

    effective_exec_id = (execution_id or exec_dict.get("execution_id") or "").strip() or None
    checks: list[VerificationCheck] = []
    discrepancies: list[str] = []

    # Reject any spoofed frontend/untrusted verification override attempts cleanly (record as warning/discrepancy if tampered)
    if isinstance(untrusted_context, dict):
        spoofed = [k for k in untrusted_context.keys() if str(k).lower() in VERIFY_UNTRUSTED_KEYS]
        if spoofed:
            msg = f"Ignored untrusted verification/authorization context keys: {sorted(spoofed)}."
            checks.append(VerificationCheck(check_name="untrusted_claims_rejected", passed=True, severity="INFO", details=msg))

    # If invoked only by execution_id, bootstrap metadata from persisted execution_logs record (still verified below!)
    bootstrapped_log: Optional[dict[str, Any]] = None
    if effective_exec_id and not exec_dict:
        try:
            with pymongo.timeout(2.0):
                bootstrapped_log = _execution_mod.database[EXECUTION_AUDIT_COLLECTION].find_one(
                    {"execution_id": effective_exec_id},
                    {"_id": 0},
                )
        except Exception as exc:
            err = f"Execution audit lookup failed ({type(exc).__name__})."
            result = VerificationResult(
                verification_id=verification_id,
                execution_id=effective_exec_id,
                command_id=command_id,
                verification_status=VerificationStatus.FAILED,
                discrepancies=[err],
                checks_performed=[VerificationCheck(check_name="execution_lookup", passed=False, severity="ERROR", details=err)],
                audit_verified=False,
                approval_verified=False,
                database_verified=False,
                persistence_status="NOT_ATTEMPTED",
                verified_at=verified_at,
                failure_reason=err,
                recommended_action="Check MongoDB Atlas connectivity and retry verification.",
                human_review_required=True,
            )
            if persist:
                ok, _ = _persist_verification_record(result)
                result.persistence_status = "RECORDED" if ok else "FAILED"
            return result
        if isinstance(bootstrapped_log, dict):
            exec_dict = dict(bootstrapped_log)

    module = (
        exec_dict.get("module")
        or (nlu_dict.get("module") if isinstance(nlu_dict, dict) else None)
    )
    action_type = (
        _enum_str(exec_dict.get("action_type"))
        or (_enum_str(risk_dict.get("action_type")) if isinstance(risk_dict, dict) else None)
    )
    if not action_type and isinstance(nlu_dict, dict) and nlu_dict.get("message_type"):
        try:
            action_type = identify_action_type(NLUResult.model_validate(nlu_dict), command or "").value
        except Exception:
            action_type = None

    requested_action = (
        exec_dict.get("requested_action")
        or (
            (nlu_dict.get("requested_actions") or [None])[0]
            if isinstance(nlu_dict, dict)
            else None
        )
    )
    principal_id = exec_dict.get("principal_id") or (risk_dict.get("risk_factors", {}).get("principal_id") if isinstance(risk_dict, dict) else None)
    effective_cmd_id = command_id or exec_dict.get("command_id")
    effective_apr_id = exec_dict.get("approval_id") or (apr_dict.get("approval_id") if isinstance(apr_dict, dict) else None)
    effective_risk_lvl = _enum_str(exec_dict.get("risk_level")) or (_enum_str(risk_dict.get("risk_level")) if isinstance(risk_dict, dict) else None)

    claimed_status = _enum_str(exec_dict.get("status"))
    claimed_success = exec_dict.get("success") if "success" in exec_dict else (claimed_status == ExecutionStatus.COMPLETED.value)
    exec_payload = exec_dict.get("result") if isinstance(exec_dict.get("result"), dict) else {}

    # Detect cross-agent action_type spoofing between Risk/Decision and Execution
    if isinstance(risk_dict, dict) and risk_dict.get("action_type") and action_type:
        risk_act = _enum_str(risk_dict.get("action_type"))
        if risk_act != action_type:
            msg = f"Action type contradiction: Risk Assessment={risk_act}, Execution={action_type}."
            discrepancies.append(msg)
            checks.append(VerificationCheck(check_name="action_type_consistency", passed=False, severity="ERROR", expected=risk_act, actual=action_type, details=msg))

    params = _normalize_param_map(nlu_dict, payload)
    if not params and isinstance(exec_payload, dict):
        for k in ("student_id", "scholarship_id", "application_id", "exam_id", "result_id", "faculty_id", "project_id", "document_id", "department"):
            if exec_payload.get(k) is not None:
                params[k] = exec_payload[k]

    # 1. Check execution status before database readback
    exec_failed_before_completion = (
        claimed_success is False
        or claimed_status in {
            ExecutionStatus.FAILED.value,
            ExecutionStatus.BLOCKED.value,
            ExecutionStatus.ROLLED_BACK.value,
            ExecutionStatus.PENDING_APPROVAL.value,
            ExecutionStatus.REJECTED.value,
        }
    )
    if exec_failed_before_completion:
        msg = str(exec_dict.get("error") or exec_dict.get("message") or f"Execution did not complete successfully (status={claimed_status}).")
        discrepancies.append(msg)
        checks.append(
            VerificationCheck(
                check_name="execution_completion_claim",
                passed=False,
                severity="ERROR",
                expected="COMPLETED",
                actual=claimed_status,
                details=msg,
            )
        )

    # 2. Independently inspect database state across allowlisted 8-module mapping
    db_res = verify_database_state(
        module=module,
        action_type=action_type,
        requested_action=requested_action,
        params=params,
        exec_payload=exec_payload,
        claimed_success=claimed_success,
        pre_snapshot=pre_snapshot,
    )
    checks.extend(db_res["checks"])
    discrepancies.extend(db_res["discrepancies"])
    database_verified = bool(db_res.get("database_verified"))

    # 3. Document Intelligence verification (if document_intelligence_result supplied or Document Management)
    document_verified: Optional[bool] = None
    doc_needs_review = bool(db_res.get("needs_review"))
    doc_id_from_intel = (
        document_intelligence_result.get("document_id")
        if isinstance(document_intelligence_result, dict)
        else None
    )
    if doc_id_from_intel and module != "Document Management":
        doc_ver = verify_document_processing(
            document_id=str(doc_id_from_intel),
            reported_result=document_intelligence_result,
        )
        document_verified = bool(doc_ver["document_verified"])
        if bool(doc_ver.get("needs_review")) and not effective_apr_id:
            doc_needs_review = True
        checks.extend(doc_ver["checks"])
        discrepancies.extend(doc_ver["discrepancies"])
    elif module == "Document Management" and (
        _is_doc_process_action(module, (requested_action or "").strip().lower().replace(" ", "_"))
        or (action_type == ActionType.READ.value and (params.get("document_id") or exec_payload.get("document_id")))
    ):
        document_verified = database_verified

    # 4. Independently verify Execution Audit, Approval Lifecycle & Proofs
    audit_res = verify_execution_audit(
        execution_id=effective_exec_id,
        command=command,
        command_id=effective_cmd_id,
        principal_id=principal_id,
        module=module,
        action_type=action_type,
        requested_action=requested_action,
        idempotency_key=exec_dict.get("idempotency_key"),
        approval_id=effective_apr_id,
        risk_level=effective_risk_lvl,
        risk_result=risk_dict,
        decision_result=dec_dict,
        claimed_execution_status=claimed_status,
        claimed_success=claimed_success,
        db_mutated=database_verified and action_type in {"CREATE", "UPDATE", "DELETE"},
    )
    checks.extend(audit_res["checks"])
    discrepancies.extend(audit_res["discrepancies"])
    audit_verified = bool(audit_res.get("audit_verified"))
    approval_verified = bool(audit_res.get("approval_verified"))
    partial_detected = bool(audit_res.get("partial_detected"))
    duplicate_detected = bool(audit_res.get("duplicate_detected"))

    # Deduplicate discrepancies preserving order
    unique_discrepancies = list(dict.fromkeys(d for d in discrepancies if d))

    # 5. Determine authoritative VerificationStatus (NEVER report VERIFIED on discrepancies or missing checks)
    has_db_error = bool(db_res.get("db_error") or audit_res.get("db_error"))
    has_hard_error = any(not c.passed and c.severity == "ERROR" for c in checks)

    if exec_failed_before_completion or has_db_error or duplicate_detected or not database_verified or not approval_verified:
        final_status = VerificationStatus.FAILED
        human_review = True
    elif partial_detected and database_verified:
        final_status = VerificationStatus.PARTIALLY_VERIFIED
        human_review = True
    elif has_hard_error or not audit_verified:
        final_status = VerificationStatus.FAILED
        human_review = True
    elif doc_needs_review:
        final_status = VerificationStatus.NEEDS_REVIEW
        human_review = True
    else:
        final_status = VerificationStatus.VERIFIED
        human_review = False

    failure_reason = "; ".join(unique_discrepancies[:5]) if unique_discrepancies and final_status != VerificationStatus.VERIFIED else None

    if final_status == VerificationStatus.VERIFIED:
        recommended_action = "Operation independently verified against database and audit records."
    elif final_status == VerificationStatus.PARTIALLY_VERIFIED:
        recommended_action = (
            "Partial execution or incomplete audit update detected. Inspect execution_logs and domain record manually before retrying; do not auto-replay mutation."
        )
    elif final_status == VerificationStatus.NEEDS_REVIEW:
        recommended_action = (
            "Document extraction/validation or OCR status requires human review before downstream administrative action."
        )
    else:
        recommended_action = (
            "Verification failed. Inspect discrepancies, verify MongoDB state and audit trails, and route to administrator review before any recovery."
        )

    expected_out = _sanitize_for_storage(
        {
            "execution_status": ExecutionStatus.COMPLETED.value,
            **db_res.get("expected", {}),
            "audit_recorded": True,
            "approval_required": bool(
                (action_type in {"UPDATE", "DELETE"})
                or (effective_risk_lvl in {RiskLevel.HIGH.value, RiskLevel.CRITICAL.value})
                or effective_apr_id
            ),
        }
    )
    actual_out = _sanitize_for_storage(
        {
            "execution_status": claimed_status,
            "database": db_res.get("actual", {}),
            "execution_audit": audit_res.get("exec_log", {}),
        }
    )

    result = VerificationResult(
        verification_id=verification_id,
        execution_id=effective_exec_id,
        command_id=effective_cmd_id,
        module=module,
        action_type=action_type,
        requested_action=requested_action,
        principal_id=principal_id,
        verification_status=final_status,
        expected_result=expected_out,
        actual_result=actual_out,
        checks_performed=checks,
        discrepancies=unique_discrepancies,
        audit_verified=audit_verified,
        approval_verified=approval_verified,
        database_verified=database_verified,
        document_verified=document_verified,
        persistence_status="NOT_ATTEMPTED",
        verified_at=verified_at,
        failure_reason=failure_reason,
        recommended_action=recommended_action,
        human_review_required=human_review,
    )

    # 6. Mandatory Verification Persistence (Fail Closed!)
    if persist:
        persisted_ok, persist_err = _persist_verification_record(result)
        if not persisted_ok:
            result.persistence_status = "FAILED"
            result.verification_status = VerificationStatus.FAILED
            result.human_review_required = True
            if persist_err and persist_err not in result.discrepancies:
                result.discrepancies.append(persist_err)
            result.failure_reason = persist_err or "Verification persistence failed; failing closed."
            result.recommended_action = "Verification persistence failed. Escalate to system administrator immediately."
        else:
            result.persistence_status = "RECORDED"

    logger.info(
        "Verification %s completed: status=%s exec=%s module=%s db=%s audit=%s approval=%s persisted=%s",
        verification_id,
        result.verification_status.value,
        effective_exec_id,
        module,
        database_verified,
        audit_verified,
        approval_verified,
        result.persistence_status,
    )
    return result


# ---------------------------------------------------------------------------
# Authenticated Verification Query Helpers (Read-Only, RBAC-Enforced)
# ---------------------------------------------------------------------------

def _authorize_verification_caller(actor_auth_token: Optional[str]) -> tuple[Optional[Any], Optional[dict[str, Any]]]:
    principal = verify_backend_auth_token(actor_auth_token)
    if not principal.authenticated or not principal.user_id or principal.role not in ROLE_PERMISSIONS:
        return None, {"success": False, "status_code": 401, "message": "Valid backend authentication is required."}
    # Students do not have administrative verification access
    if principal.role == "STUDENT":
        return None, {"success": False, "status_code": 403, "message": "Insufficient permissions to access verification records."}
    return principal, None


def get_verification_record(
    verification_id: str,
    *,
    actor_auth_token: str,
) -> dict[str, Any]:
    """Retrieve a single Verification record by verification_id (RBAC-enforced)."""
    clean_id = (verification_id or "").strip()
    if not clean_id:
        return {"success": False, "status_code": 400, "message": "verification_id is required."}

    principal, auth_err = _authorize_verification_caller(actor_auth_token)
    if auth_err or principal is None:
        return auth_err or {"success": False, "status_code": 401, "message": "Authentication required."}

    try:
        with pymongo.timeout(2.0):
            record = database[VERIFICATION_COLLECTION].find_one({"verification_id": clean_id}, {"_id": 0})
    except Exception as exc:
        return {"success": False, "status_code": 500, "message": f"Verification lookup failed ({type(exc).__name__})."}

    if not isinstance(record, dict):
        return {"success": False, "status_code": 404, "message": "Verification record not found."}

    perms = set(principal.permissions)
    is_privileged = bool({"approval:grant", "system:admin"} & perms)
    if not is_privileged and record.get("principal_id") != principal.user_id:
        return {"success": False, "status_code": 403, "message": "Access denied to verification record."}

    return {"success": True, "verification": record}


def get_verification_by_execution_id(
    execution_id: str,
    *,
    actor_auth_token: str,
) -> dict[str, Any]:
    """Retrieve verification record(s) for an execution_id (RBAC-enforced)."""
    clean_id = (execution_id or "").strip()
    if not clean_id:
        return {"success": False, "status_code": 400, "message": "execution_id is required."}

    principal, auth_err = _authorize_verification_caller(actor_auth_token)
    if auth_err or principal is None:
        return auth_err or {"success": False, "status_code": 401, "message": "Authentication required."}

    try:
        with pymongo.timeout(2.0):
            records = list(database[VERIFICATION_COLLECTION].find({"execution_id": clean_id}, {"_id": 0}).limit(25))
    except Exception as exc:
        return {"success": False, "status_code": 500, "message": f"Verification lookup failed ({type(exc).__name__})."}

    if not records:
        return {"success": False, "status_code": 404, "message": "Verification record not found for execution_id."}

    latest = sorted(records, key=lambda r: str(r.get("verified_at", "")))[-1]
    perms = set(principal.permissions)
    is_privileged = bool({"approval:grant", "system:admin"} & perms)
    if not is_privileged and latest.get("principal_id") != principal.user_id:
        return {"success": False, "status_code": 403, "message": "Access denied to verification record."}

    return {"success": True, "verification": latest, "total": len(records), "verifications": records}


def list_verification_records(
    *,
    actor_auth_token: str,
    verification_status: Optional[str] = None,
    module: Optional[str] = None,
    execution_id: Optional[str] = None,
) -> dict[str, Any]:
    """List verification audit records visible to the authenticated caller."""
    principal, auth_err = _authorize_verification_caller(actor_auth_token)
    if auth_err or principal is None:
        return auth_err or {"success": False, "status_code": 401, "message": "Authentication required."}

    query: dict[str, Any] = {}
    if verification_status:
        query["verification_status"] = verification_status.strip().upper()
    if module:
        clean_mod = module.strip()
        if clean_mod not in SUPPORTED_MODULES:
            return {"success": False, "status_code": 400, "message": f"Unsupported module filter '{clean_mod}'."}
        query["module"] = clean_mod
    if execution_id:
        query["execution_id"] = execution_id.strip()

    perms = set(principal.permissions)
    is_privileged = bool({"approval:grant", "system:admin"} & perms)
    if not is_privileged:
        query["principal_id"] = principal.user_id

    try:
        with pymongo.timeout(2.0):
            docs = list(database[VERIFICATION_COLLECTION].find(query, {"_id": 0}).limit(100))
    except Exception as exc:
        return {"success": False, "status_code": 500, "message": f"Failed retrieving verification records ({type(exc).__name__})."}

    return {"success": True, "total": len(docs), "verifications": docs}

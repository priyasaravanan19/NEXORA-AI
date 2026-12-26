from __future__ import annotations

import copy
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional
from uuid import uuid4

import pymongo
from pydantic import BaseModel, Field
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError

from app.agents import (
    admission_agent as _admission_mod,
    attendance_agent as _attendance_mod,
    document_agent as _document_mod,
    examination_agent as _examination_mod,
    faculty_agent as _faculty_mod,
    research_agent as _research_mod,
    scholarship_agent as _scholarship_mod,
    student_agent as _student_mod,
)
from app.agents.admission_agent import (
    create_admission,
    delete_admission,
    get_admission,
    search_admissions,
    update_admission_status,
)
from app.agents.attendance_agent import (
    AttendanceRecord,
    add_attendance_record,
    delete_attendance_record,
    generate_attendance_summary,
    get_attendance_record,
    search_attendance,
    update_attendance_record,
)
from app.agents.approval_agent import (
    ApprovalStatus,
    resolve_verified_approval_token,
    revalidate_approval_for_execution,
)
from app.agents.capability_agent import CapabilityResult
from app.agents.decision_agent import (
    AuthorizationStatus,
    CriticalSecurityPolicy,
    DECISION_UNTRUSTED_KEYS,
    DecisionAgentResult,
    FinalDecision,
    _is_critical_operation_permitted_by_policy,
    get_configured_critical_policy,
    verify_decision_result_proof,
)
from app.agents.document_agent import (
    UPLOAD_DIR,
    authorize_document_access,
    delete_document,
    filter_accessible_documents,
    get_document,
    process_document,
    request_document_verification,
    search_documents,
    update_document_metadata,
    update_document_status,
    upload_document,
)
from app.agents.examination_agent import (
    calculate_exam_statistics,
    create_examination,
    delete_examination,
    get_examination,
    get_student_exam_results,
    publish_examination_results,
    record_student_marks,
    request_result_publication,
    search_examinations,
    update_examination,
    update_student_marks,
)
from app.agents.faculty_agent import (
    create_faculty,
    delete_faculty,
    get_faculty,
    search_faculty,
    update_faculty,
)
from app.agents.nlu_agent import NLUResult
from app.agents.research_agent import (
    create_research_project,
    delete_research_project,
    get_research_project,
    request_research_approval,
    search_research_projects,
    track_research_progress,
    update_research_project,
    update_research_status,
)
from app.agents.risk_decision_agent import (
    ActionType,
    DecisionStatus,
    ROLE_PERMISSIONS,
    RiskDecisionResult,
    RiskLevel,
    SUPPORTED_MODULES,
    UNTRUSTED_AUTH_KEYS,
    _required_permissions,
    compute_command_digest,
    verify_approval_token,
    verify_backend_auth_token,
    verify_decision_proof,
    verify_enhanced_auth_token,
)
from app.agents.scholarship_agent import (
    apply_for_scholarship,
    check_eligibility,
    check_student_eligible_scholarships,
    create_scholarship,
    delete_application,
    delete_scholarship,
    get_application,
    get_scholarship,
    search_applications,
    search_scholarships,
    update_application_status,
    update_scholarship,
)
from app.agents.student_agent import (
    delete_student,
    get_student,
    register_student,
    search_students,
    update_student,
)
from app.database import database

logger = logging.getLogger(__name__)
if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO)

EXECUTION_AUDIT_COLLECTION = "execution_logs"
EXECUTION_IDEMPOTENCY_COLLECTION = "execution_idempotency"

# Actions that this agent is allowed to execute.
SUPPORTED_ACTIONS = {
    "READ",
    "CREATE",
    "UPDATE",
    "DELETE",
    "APPROVE",
    "REJECT",
    "PUBLISH",
}

# Actions that always require human approval.
SENSITIVE_ACTIONS = {
    "UPDATE",
    "DELETE",
    "APPROVE",
    "REJECT",
    "PUBLISH",
}

EXECUTION_UNTRUSTED_KEYS = (
    UNTRUSTED_AUTH_KEYS
    | DECISION_UNTRUSTED_KEYS
    | frozenset({
        "skip_execution_audit",
        "bypass_approval",
        "force_execute",
        "bypass_critical_policy",
        "approval_consumed",
        "idempotency_bypass",
    })
)

_TARGET_BINDING_KEYS = (
    "student_id",
    "faculty_id",
    "application_id",
    "exam_id",
    "project_id",
    "document_id",
    "scholarship_id",
    "department",
)

_INDEXED_COLLECTIONS: set[int] = set()


class ExecutionStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    ROLLED_BACK = "ROLLED_BACK"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    REJECTED = "REJECTED"


class ExecutionResult(BaseModel):
    success: bool
    status: ExecutionStatus
    execution_id: str
    idempotency_key: Optional[str] = None
    command_id: Optional[str] = None
    module: Optional[str] = None
    requested_action: Optional[str] = None
    action_type: Optional[str] = None
    risk_level: Optional[str] = None
    message: str
    error: Optional[str] = None
    result: Any = None
    principal_id: Optional[str] = None
    principal_role: Optional[str] = None
    assessment_id: Optional[str] = None
    decision_id: Optional[str] = None
    approval_id: Optional[str] = None
    approver_id: Optional[str] = None
    approval_consumed: bool = False
    audit_logged: bool = False
    audit_status: str = "NOT_ATTEMPTED"
    audit_error: Optional[str] = None
    rollback_attempted: bool = False
    rollback_succeeded: bool = False
    executed_at: str


@dataclass(frozen=True)
class _PreparedOperation:
    module: str
    action_key: str
    action_type: ActionType
    params: dict[str, Any]
    execute_fn: Callable[[dict[str, Any], bool, dict[str, Callable[..., Any]]], Any]
    snapshot_fn: Optional[Callable[[dict[str, Any]], Any]] = None
    rollback_fn: Optional[Callable[[dict[str, Any], Any, Any], bool]] = None
    post_audit_fn: Optional[Callable[[dict[str, Any], Any], None]] = None


# ---------------------------------------------------------------------------
# Lightweight Legacy Wrapper (Preserved for Existing Callers)
# ---------------------------------------------------------------------------

def execute_task(
    action: str,
    payload: dict,
    handler: Callable[[dict], Any],
    approval_status: str = "NOT_REQUIRED",
):
    """
    Safely executes an approved task using a registered handler.

    The handler must be supplied by the trusted backend/orchestrator.
    This agent never executes arbitrary code or user-provided commands.
    """
    action = action.strip().upper()

    if action not in SUPPORTED_ACTIONS:
        return {
            "success": False,
            "status": "REJECTED",
            "message": f"Unsupported action: {action}",
        }

    if not isinstance(payload, dict):
        return {
            "success": False,
            "status": "REJECTED",
            "message": "Payload must be a dictionary",
        }

    if not callable(handler):
        return {
            "success": False,
            "status": "REJECTED",
            "message": "No valid task handler is registered",
        }

    if action in SENSITIVE_ACTIONS and approval_status != "APPROVED":
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval is required before execution",
        }

    if action not in SENSITIVE_ACTIONS:
        if approval_status not in {"NOT_REQUIRED", "APPROVED"}:
            return {
                "success": False,
                "status": "PENDING_APPROVAL",
                "message": "Task approval is not complete",
            }

    try:
        result = handler(payload)

        return {
            "success": True,
            "status": "COMPLETED",
            "action": action,
            "message": "Task executed successfully",
            "result": result,
            "executed_at": datetime.now(timezone.utc).isoformat(),
        }

    except Exception as error:
        return {
            "success": False,
            "status": "FAILED",
            "action": action,
            "message": "Task execution failed",
            "error": str(error),
            "executed_at": datetime.now(timezone.utc).isoformat(),
        }


# ---------------------------------------------------------------------------
# Security, Sanitization, Idempotency & Audit Helpers
# ---------------------------------------------------------------------------

def _serialize_result(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


def _contains_unsafe_payload_keys(obj: Any, depth: int = 0) -> Optional[str]:
    """Reject MongoDB operator keys (`$...`), dotted keys, or untrusted auth claims."""
    if depth > 6:
        return "Payload nesting depth exceeds security limit."
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                return "Payload keys must be strings."
            if k.startswith("$") or "." in k:
                return f"Disallowed operator or dotted key in payload: '{k}'."
            if k in EXECUTION_UNTRUSTED_KEYS and v is not None:
                return f"Untrusted authorization or policy claim '{k}' in payload."
            nested_err = _contains_unsafe_payload_keys(v, depth + 1)
            if nested_err:
                return nested_err
    elif isinstance(obj, list):
        for item in obj:
            nested_err = _contains_unsafe_payload_keys(item, depth + 1)
            if nested_err:
                return nested_err
    return None


def _detect_untrusted_context(untrusted_context: Optional[dict[str, Any]]) -> bool:
    if not isinstance(untrusted_context, dict) or not untrusted_context:
        return False
    return any(
        key in untrusted_context and untrusted_context[key] is not None
        for key in EXECUTION_UNTRUSTED_KEYS
    )


def _ensure_idempotency_index(col: Any) -> None:
    if not isinstance(col, Collection):
        return
    col_id = id(col)
    if col_id in _INDEXED_COLLECTIONS:
        return
    with pymongo.timeout(2.0):
        col.create_index("claim_key", unique=True)
    _INDEXED_COLLECTIONS.add(col_id)


def _build_claim_keys(
    *,
    decision_id: str,
    command_id: Optional[str],
    idempotency_key: Optional[str],
    approval_id: Optional[str],
    approval_token_aid: Optional[str],
    approval_needed: bool,
) -> list[str]:
    keys = [f"DEC:{decision_id}"]
    if idempotency_key and idempotency_key.strip():
        keys.append(f"IDEMP:{idempotency_key.strip()}")
    if command_id and command_id.strip():
        keys.append(f"CMD:{command_id.strip()}")
    if approval_id and approval_id.strip():
        keys.append(f"APR:{approval_id.strip()}")
    if approval_token_aid and approval_needed:
        keys.append(f"ATOK:{approval_token_aid.strip()}")
    # Deduplicate preserving order
    return list(dict.fromkeys(keys))


def _claim_idempotency(
    *,
    execution_id: str,
    claim_keys: list[str],
    principal_id: str,
    command_digest: str,
) -> tuple[bool, Optional[str], Optional[str]]:
    """
    Atomically claim execution idempotency keys in MongoDB before running any domain logic.
    Returns (claimed_ok, error_code, error_message).
    """
    col = database[EXECUTION_IDEMPOTENCY_COLLECTION]
    now_iso = datetime.now(timezone.utc).isoformat()
    inserted_keys: list[str] = []

    try:
        _ensure_idempotency_index(col)
        with pymongo.timeout(2.0):
            existing = col.find_one(
                {"$or": [{"claim_key": key} for key in claim_keys]},
                {"_id": 0},
            )
        if isinstance(existing, dict) and existing.get("claim_key"):
            return (
                False,
                "DUPLICATE_EXECUTION",
                f"Duplicate or replayed execution blocked (claim={existing.get('claim_key')}).",
            )

        for key in claim_keys:
            doc = {
                "claim_key": key,
                "execution_id": execution_id,
                "principal_id": principal_id,
                "command_digest": command_digest,
                "status": "IN_PROGRESS",
                "created_at": now_iso,
            }
            with pymongo.timeout(2.0):
                col.insert_one(doc)
            inserted_keys.append(key)

        return True, None, None

    except DuplicateKeyError:
        _release_idempotency_claims(inserted_keys, execution_id)
        return (
            False,
            "CONCURRENT_DUPLICATE",
            "Concurrent duplicate execution blocked: operation is already claimed.",
        )
    except Exception as exc:
        _release_idempotency_claims(inserted_keys, execution_id)
        err_name = type(exc).__name__
        logger.error("Execution idempotency persistence failed (%s): %s", execution_id, err_name)
        return (
            False,
            "PERSISTENCE_ERROR",
            f"Execution idempotency store unavailable ({err_name}). Failing closed.",
        )


def _release_idempotency_claims(claim_keys: list[str], execution_id: str) -> None:
    """Release uncommitted IN_PROGRESS claims only if aborted before approval consumption/mutation."""
    if not claim_keys:
        return
    col = database[EXECUTION_IDEMPOTENCY_COLLECTION]
    for key in claim_keys:
        try:
            with pymongo.timeout(2.0):
                if hasattr(col, "delete_one"):
                    col.delete_one({"claim_key": key, "execution_id": execution_id})
                else:
                    col.update_one(
                        {"claim_key": key, "execution_id": execution_id},
                        {"$set": {"status": "RELEASED"}},
                    )
        except Exception:
            pass


def _finalize_idempotency_claims(
    claim_keys: list[str],
    execution_id: str,
    final_status: str,
) -> None:
    col = database[EXECUTION_IDEMPOTENCY_COLLECTION]
    now_iso = datetime.now(timezone.utc).isoformat()
    for key in claim_keys:
        try:
            with pymongo.timeout(2.0):
                col.update_one(
                    {"claim_key": key, "execution_id": execution_id},
                    {"$set": {"status": final_status, "updated_at": now_iso}},
                )
        except Exception as exc:
            logger.warning(
                "Failed updating idempotency claim %s for %s: %s",
                key,
                execution_id,
                type(exc).__name__,
            )


def _insert_execution_audit(audit_doc: dict[str, Any]) -> tuple[bool, Optional[str]]:
    try:
        with pymongo.timeout(2.0):
            database[EXECUTION_AUDIT_COLLECTION].insert_one(audit_doc)
        return True, None
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error(
            "Execution audit insert failed for %s: %s",
            audit_doc.get("execution_id"),
            err_name,
        )
        return False, f"Execution audit persistence failed ({err_name})"


def _update_execution_audit(
    execution_id: str,
    updates: dict[str, Any],
) -> tuple[bool, Optional[str]]:
    try:
        with pymongo.timeout(2.0):
            res = database[EXECUTION_AUDIT_COLLECTION].update_one(
                {"execution_id": execution_id},
                {"$set": updates},
            )
        if getattr(res, "matched_count", 1) == 0:
            return False, "Execution audit record not found for update."
        return True, None
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error("Execution audit update failed for %s: %s", execution_id, err_name)
        return False, f"Execution audit update failed ({err_name})"


# ---------------------------------------------------------------------------
# Snapshot & Compensating Rollback Helpers
# ---------------------------------------------------------------------------

def _snapshot_by_filter(col: Any, filt: dict[str, Any]) -> Any:
    try:
        doc = col.find_one(filt)
        return copy.deepcopy(doc) if isinstance(doc, dict) else None
    except Exception:
        return None


def _rollback_delete_created(col: Any, filt: dict[str, Any]) -> bool:
    try:
        res = col.delete_one(filt)
        return getattr(res, "deleted_count", 0) >= 1
    except Exception:
        return False


def _rollback_restore_updated(col: Any, filt: dict[str, Any], snapshot: Any) -> bool:
    if not isinstance(snapshot, dict):
        return False
    restore_fields = {k: v for k, v in snapshot.items() if k != "_id"}
    if not restore_fields:
        return False
    try:
        res = col.update_one(filt, {"$set": restore_fields})
        return getattr(res, "matched_count", 0) >= 1
    except Exception:
        return False


def _rollback_reinsert_deleted(col: Any, snapshot: Any) -> bool:
    if not isinstance(snapshot, dict):
        return False
    try:
        col.insert_one(copy.deepcopy(snapshot))
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Input Parameter Extraction, Binding Checks & Allowlisted Domain Handlers
# ---------------------------------------------------------------------------

def _extract_entities_and_params(
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
    allowed_fields: set[str],
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    entities_map: dict[str, str] = {}
    for ent in nlu_result.entities:
        if ent.name and ent.value is not None:
            entities_map[ent.name.strip().lower()] = str(ent.value).strip()

    params: dict[str, Any] = {
        k: v for k, v in entities_map.items() if k in allowed_fields
    }

    if payload is not None:
        if not isinstance(payload, dict):
            return None, "Execution payload must be a dictionary."
        unexpected = set(payload.keys()) - allowed_fields
        if unexpected:
            return (
                None,
                "Disallowed payload field(s): " + ", ".join(sorted(unexpected)),
            )
        for key in _TARGET_BINDING_KEYS:
            if key in entities_map and key in payload and payload[key] is not None:
                if str(payload[key]).strip().casefold() != entities_map[key].casefold():
                    return (
                        None,
                        f"Binding mismatch for '{key}': payload does not match command entity.",
                    )
        for k, v in payload.items():
            if v is not None:
                params[k] = v

    return params, None


def _require_non_empty_str(params: dict[str, Any], key: str) -> tuple[Optional[str], Optional[str]]:
    val = params.get(key)
    if not isinstance(val, str) or not val.strip():
        return None, f"Missing or invalid required parameter '{key}'."
    return val.strip(), None


def _parse_float_param(
    params: dict[str, Any],
    key: str,
    *,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> tuple[Optional[float], Optional[str]]:
    if key not in params or params[key] is None:
        return None, f"Missing required numeric parameter '{key}'."
    try:
        num = float(params[key])
    except (TypeError, ValueError):
        return None, f"Parameter '{key}' must be a valid number."
    if min_val is not None and num < min_val:
        return None, f"Parameter '{key}' must be >= {min_val}."
    if max_val is not None and num > max_val:
        return None, f"Parameter '{key}' must be <= {max_val}."
    return num, None


def _matches_action(
    action_key: str,
    exact: set[str],
    verb_prefixes: tuple[str, ...],
    allowed_nouns: tuple[str, ...],
) -> bool:
    """Match an exact allowlisted action or an explicit (verb, singular_noun) pair."""
    if action_key in exact:
        return True
    for verb in verb_prefixes:
        prefix = f"{verb}_"
        if action_key.startswith(prefix):
            if action_key[len(prefix):] in allowed_nouns:
                return True
    return False


def _prepare_student_op(
    action_key: str,
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show", "list", "search", "find", "get", "lookup",
        "show_students", "list_students", "search_students",
        "filter_students_by_department", "show_student_records",
        "list_student_records", "retrieve_students", "retrieve_student_records",
        "get_students", "get_student_records", "get_student",
        "find_student", "lookup_student", "retrieve_student",
    }
    create_actions = {"register_student", "create_student", "add_student", "enroll_student", "register", "create", "add", "enroll"}
    update_actions = {"update_student", "modify_student", "edit_student", "update_student_profile", "update", "modify", "edit"}
    delete_actions = {"delete_student", "remove_student", "delete", "remove"}

    stu_singular = ("student", "student_record", "student_profile", "student_details", "new_student")
    stu_read_nouns = stu_singular + ("students", "student_records")
    stu_upd_nouns = stu_singular + ("student_email", "student_department", "student_year", "student_name")

    if _matches_action(action_key, read_actions, ("show", "list", "search", "find", "get", "retrieve", "view"), stu_read_nouns):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"student_id", "name", "student_name", "department", "year"}
        )
        if err or params is None:
            return None, err
        if "student_name" in params and "name" not in params:
            params["name"] = params["student_name"]

        def _exec_read(p: dict[str, Any], _app: bool, overrides: dict[str, Callable]) -> Any:
            if p.get("student_id"):
                fn = overrides.get("get_student", get_student)
                return fn(str(p["student_id"]).strip())
            fn = overrides.get("search_students", search_students)
            return fn(name=p.get("name"), department=p.get("department"), year=p.get("year"))

        return _PreparedOperation("Student Management", action_key, ActionType.READ, params, _exec_read), None

    if _matches_action(action_key, create_actions, ("create", "register", "add", "enroll"), stu_singular):
        params, err = _extract_entities_and_params(
            nlu_result,
            payload,
            {"student_id", "name", "student_name", "email", "department", "year", "phone", "percentage"},
        )
        if err or params is None:
            return None, err
        if "student_name" in params and "name" not in params:
            params["name"] = params["student_name"]
        for req in ("student_id", "name", "email", "department"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        if params.get("year") is None:
            return None, "Missing required parameter 'year'."

        def _exec_create(p: dict[str, Any], _app: bool, _ov: dict[str, Callable]) -> Any:
            return register_student(dict(p))

        def _rb_create(p: dict[str, Any], _snap: Any, _res: Any) -> bool:
            return _rollback_delete_created(
                _student_mod.students_collection, {"student_id": str(p["student_id"]).strip()}
            )

        return (
            _PreparedOperation(
                "Student Management",
                action_key,
                ActionType.CREATE,
                params,
                _exec_create,
                rollback_fn=_rb_create,
            ),
            None,
        )

    if _matches_action(action_key, update_actions, ("update", "modify", "edit"), stu_upd_nouns):
        params, err = _extract_entities_and_params(
            nlu_result,
            payload,
            {"student_id", "name", "email", "department", "year", "phone", "percentage"},
        )
        if err or params is None:
            return None, err
        sid, sid_err = _require_non_empty_str(params, "student_id")
        if sid_err or not sid:
            return None, sid_err
        updates = {k: v for k, v in params.items() if k != "student_id" and v is not None}
        if not updates:
            return None, "At least one updatable student field is required."
        params["student_id"] = sid
        params["_updates"] = updates

        return (
            _PreparedOperation(
                "Student Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: update_student(p["student_id"], dict(p["_updates"])),
                snapshot_fn=lambda p: _snapshot_by_filter(_student_mod.students_collection, {"student_id": p["student_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _student_mod.students_collection, {"student_id": p["student_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_actions, ("delete", "remove"), stu_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"student_id"})
        if err or params is None:
            return None, err
        sid, sid_err = _require_non_empty_str(params, "student_id")
        if sid_err or not sid:
            return None, sid_err
        params["student_id"] = sid

        return (
            _PreparedOperation(
                "Student Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_student(p["student_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_student_mod.students_collection, {"student_id": p["student_id"]}),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_student_mod.students_collection, snap),
            ),
            None,
        )

    return None, "This student operation is not enabled yet."


def _prepare_attendance_op(
    action_key: str,
    nlu_result: NLUResult,
    command: str,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show", "find", "list", "search", "get", "lookup",
        "show_attendance", "search_attendance", "filter_attendance",
        "get_attendance", "get_attendance_details", "get_attendance_record",
        "generate_attendance_summary", "show_attendance_summary",
        "show_attendance_records", "find_students", "find_attendance",
        "find_low_attendance_students", "show_low_attendance",
        "list_attendance_shortages", "show_attendance_shortage",
        "calculate_attendance_percentage",
    }
    create_actions = {"add_attendance", "add_attendance_record", "create_attendance", "record_attendance", "create", "add"}
    update_actions = {"update_attendance", "update_attendance_record", "modify_attendance", "mark_attendance", "update", "modify", "edit"}
    delete_actions = {"delete_attendance", "delete_attendance_record", "remove_attendance", "delete", "remove"}

    att_singular = ("attendance", "attendance_record", "attendance_details")
    att_read_nouns = att_singular + ("attendance_records", "students", "student_attendance", "attendance_summary")
    att_upd_nouns = att_singular + ("student_attendance",)

    if _matches_action(action_key, read_actions, ("show", "find", "list", "search", "get", "filter", "view", "generate"), att_read_nouns):
        params, err = _extract_entities_and_params(
            nlu_result,
            payload,
            {"student_id", "department", "attendance_percentage", "threshold", "condition"},
        )
        if err or params is None:
            return None, err

        # Single-student attendance lookup
        if params.get("student_id") and params.get("threshold") is None and params.get("attendance_percentage") is None:
            params["student_id"] = str(params["student_id"]).strip()
            return (
                _PreparedOperation(
                    "Attendance Management",
                    action_key,
                    ActionType.READ,
                    params,
                    lambda p, _app, _ov: get_attendance_record(p["student_id"]),
                ),
                None,
            )

        # Attendance summary generation
        if "summary" in action_key or "summary" in f"{command} {nlu_result.intent}".lower():
            return (
                _PreparedOperation(
                    "Attendance Management",
                    action_key,
                    ActionType.READ,
                    params,
                    lambda p, _app, _ov: generate_attendance_summary(department=p.get("department")),
                ),
                None,
            )

        dept = str(params["department"]).strip() if params.get("department") else None
        raw_thresh = params.get("threshold") if params.get("threshold") is not None else params.get("attendance_percentage")
        if raw_thresh is None:
            return None, "Please provide an attendance percentage threshold or student_id."
        try:
            threshold = float(raw_thresh)
            if not 0 <= threshold <= 100:
                raise ValueError
        except (TypeError, ValueError):
            return None, "Invalid attendance threshold; must be between 0 and 100."

        cond = str(params.get("condition") or "").strip().lower()
        if not cond:
            combined = f"{command} {nlu_result.intent}".lower()
            if any(term in combined for term in ("below", "less than", "under", "shortage")):
                cond = "below"
            elif any(term in combined for term in ("above", "greater than", "over", "at least")):
                cond = "above"
            elif "equal" in combined:
                cond = "equal"
            else:
                return None, "Please specify whether attendance should be below, above, or equal to the threshold."
        if cond not in {"below", "above", "equal"}:
            return None, "Attendance condition must be below, above, or equal."

        if dept:
            params["department"] = dept
        params["threshold"] = threshold
        params["condition"] = cond

        def _exec_att_read(p: dict[str, Any], _app: bool, overrides: dict[str, Callable]) -> Any:
            fn = overrides.get("search_attendance", search_attendance)
            return fn(department=p.get("department"), threshold=p["threshold"], condition=p["condition"])

        return _PreparedOperation("Attendance Management", action_key, ActionType.READ, params, _exec_att_read), None

    if _matches_action(action_key, create_actions, ("add", "create", "record"), att_singular):
        params, err = _extract_entities_and_params(
            nlu_result,
            payload,
            {"student_id", "student_name", "name", "department", "attendance_percentage"},
        )
        if err or params is None:
            return None, err
        if "name" in params and "student_name" not in params:
            params["student_name"] = params["name"]
        for req in ("student_id", "student_name", "department"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        pct, pct_err = _parse_float_param(params, "attendance_percentage", min_val=0.0, max_val=100.0)
        if pct_err or pct is None:
            return None, pct_err
        record = AttendanceRecord(
            student_id=str(params["student_id"]).strip(),
            student_name=str(params["student_name"]).strip(),
            department=str(params["department"]).strip(),
            attendance_percentage=pct,
        )
        params["_record"] = record
        return (
            _PreparedOperation(
                "Attendance Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: add_attendance_record(p["_record"]),
                rollback_fn=lambda p, _snap, _res: _rollback_delete_created(
                    _attendance_mod.attendance_collection, {"student_id": p["_record"].student_id}
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_actions, ("update", "modify", "edit", "mark"), att_upd_nouns):
        params, err = _extract_entities_and_params(
            nlu_result,
            payload,
            {"student_id", "student_name", "name", "department", "attendance_percentage"},
        )
        if err or params is None:
            return None, err
        if "name" in params and "student_name" not in params:
            params["student_name"] = params["name"]
        sid, sid_err = _require_non_empty_str(params, "student_id")
        if sid_err or not sid:
            return None, sid_err
        updates = {k: v for k, v in params.items() if k != "student_id" and v is not None}
        if not updates:
            return None, "Provide at least one attendance field to update."
        params["student_id"] = sid
        params["_updates"] = updates
        return (
            _PreparedOperation(
                "Attendance Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: update_attendance_record(p["student_id"], dict(p["_updates"])),
                snapshot_fn=lambda p: _snapshot_by_filter(_attendance_mod.attendance_collection, {"student_id": p["student_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _attendance_mod.attendance_collection, {"student_id": p["student_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_actions, ("delete", "remove"), att_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"student_id"})
        if err or params is None:
            return None, err
        sid, sid_err = _require_non_empty_str(params, "student_id")
        if sid_err or not sid:
            return None, sid_err
        params["student_id"] = sid
        return (
            _PreparedOperation(
                "Attendance Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_attendance_record(p["student_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_attendance_mod.attendance_collection, {"student_id": p["student_id"]}),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_attendance_mod.attendance_collection, snap),
            ),
            None,
        )

    return None, "This attendance operation is not enabled yet."


def _prepare_scholarship_op(
    action_key: str,
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show", "list", "search", "get", "lookup",
        "show_scholarships", "list_scholarships", "search_scholarships",
        "show_active_scholarships", "show_all_active_scholarships",
        "show_available_scholarships", "list_available_scholarships",
        "find_scholarships", "get_scholarship",
        "check_eligibility", "check_scholarship_eligibility",
        "check_student_scholarship_eligibility", "check_student_eligibility",
        "search_applications", "list_scholarship_applications",
    }
    create_sch_actions = {"create_scholarship", "add_scholarship"}
    apply_actions = {"apply_for_scholarship", "submit_scholarship_application"}
    update_app_actions = {
        "update_application_status", "approve_scholarship", "reject_scholarship",
        "review_scholarship_application",
    }
    update_sch_actions = {"update_scholarship"}
    delete_sch_actions = {"delete_scholarship", "remove_scholarship"}
    delete_app_actions = {"delete_scholarship_application"}

    sch_singular = ("scholarship", "scholarship_record")
    sch_read_nouns = sch_singular + ("scholarships", "active_scholarships", "scholarship_applications", "applications")

    if _matches_action(action_key, read_actions, ("show", "list", "search", "get", "find", "check"), sch_read_nouns):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"scholarship_id", "application_id", "student_id", "name", "active", "status", "year", "academic_year", "department"}
        )
        if err or params is None:
            return None, err
        if "academic_year" in params and "year" not in params:
            params["year"] = params["academic_year"]

        def _exec_read(p: dict[str, Any], _app: bool, overrides: dict[str, Callable]) -> Any:
            if "eligibility" in action_key:
                sid = str(p.get("student_id") or "").strip()
                sch_id = str(p.get("scholarship_id") or "").strip()
                if not sid:
                    return {"success": False, "message": "student_id is required to check eligibility."}
                if sch_id:
                    return check_eligibility(sid, sch_id)
                return check_student_eligible_scholarships(sid)
            if p.get("application_id"):
                return get_application(str(p["application_id"]).strip())
            if "application" in action_key:
                return search_applications(
                    student_id=p.get("student_id"),
                    scholarship_id=p.get("scholarship_id"),
                    status=p.get("status"),
                )
            if action_key == "get_scholarship" and p.get("scholarship_id"):
                return get_scholarship(str(p["scholarship_id"]).strip())
            fn = overrides.get("search_scholarships", search_scholarships)
            active_val = p.get("active", True if "active" in action_key else None)
            return fn(name=p.get("name"), active=active_val, year=p.get("year"), department=p.get("department"))

        return _PreparedOperation("Scholarship Management", action_key, ActionType.READ, params, _exec_read), None

    if _matches_action(action_key, create_sch_actions, ("create", "add"), sch_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"scholarship_id", "name", "description", "amount", "minimum_percentage", "eligible_years", "department"}
        )
        if err or params is None:
            return None, err
        for req in ("scholarship_id", "name", "description"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        if params.get("amount") is None or params.get("minimum_percentage") is None:
            return None, "amount and minimum_percentage are required."
        return (
            _PreparedOperation(
                "Scholarship Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: create_scholarship(dict(p)),
                rollback_fn=lambda p, _snap, _res: _rollback_delete_created(
                    _scholarship_mod.scholarships_collection, {"scholarship_id": str(p["scholarship_id"]).strip()}
                ),
            ),
            None,
        )

    if action_key in apply_actions:
        params, err = _extract_entities_and_params(nlu_result, payload, {"student_id", "scholarship_id"})
        if err or params is None:
            return None, err
        sid, sid_err = _require_non_empty_str(params, "student_id")
        sch_id, sch_err = _require_non_empty_str(params, "scholarship_id")
        if sid_err or not sid or sch_err or not sch_id:
            return None, sid_err or sch_err
        params["student_id"] = sid
        params["scholarship_id"] = sch_id
        return (
            _PreparedOperation(
                "Scholarship Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: apply_for_scholarship(p["student_id"], p["scholarship_id"]),
                rollback_fn=lambda _p, _snap, res: (
                    _rollback_delete_created(
                        _scholarship_mod.applications_collection, {"application_id": res["application_id"]}
                    )
                    if isinstance(res, dict) and res.get("application_id")
                    else False
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_app_actions, ("approve", "reject", "review"), ("scholarship_application", "application")):
        params, err = _extract_entities_and_params(nlu_result, payload, {"application_id", "status", "new_status"})
        if err or params is None:
            return None, err
        app_id, app_err = _require_non_empty_str(params, "application_id")
        if app_err or not app_id:
            return None, app_err
        new_status = params.get("new_status") or params.get("status")
        if not new_status:
            if "approve" in action_key:
                new_status = "APPROVED"
            elif "reject" in action_key:
                new_status = "REJECTED"
            else:
                return None, "status or new_status is required."
        params["application_id"] = app_id
        params["new_status"] = str(new_status).strip().upper()
        return (
            _PreparedOperation(
                "Scholarship Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, app, _ov: update_application_status(
                    p["application_id"], p["new_status"], approved=app
                ),
                snapshot_fn=lambda p: _snapshot_by_filter(
                    _scholarship_mod.applications_collection, {"application_id": p["application_id"]}
                ),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _scholarship_mod.applications_collection, {"application_id": p["application_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_sch_actions, ("update", "modify", "edit"), sch_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"scholarship_id", "name", "description", "amount", "minimum_percentage", "active"}
        )
        if err or params is None:
            return None, err
        sch_id, sch_err = _require_non_empty_str(params, "scholarship_id")
        if sch_err or not sch_id:
            return None, sch_err
        updates = {k: v for k, v in params.items() if k != "scholarship_id" and v is not None}
        if not updates:
            return None, "Provide at least one scholarship field to update."
        params["scholarship_id"] = sch_id
        params["_updates"] = updates
        return (
            _PreparedOperation(
                "Scholarship Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: update_scholarship(p["scholarship_id"], dict(p["_updates"])),
                snapshot_fn=lambda p: _snapshot_by_filter(
                    _scholarship_mod.scholarships_collection, {"scholarship_id": p["scholarship_id"]}
                ),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _scholarship_mod.scholarships_collection, {"scholarship_id": p["scholarship_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_sch_actions, ("delete", "remove"), sch_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"scholarship_id"})
        if err or params is None:
            return None, err
        sch_id, sch_err = _require_non_empty_str(params, "scholarship_id")
        if sch_err or not sch_id:
            return None, sch_err
        params["scholarship_id"] = sch_id
        return (
            _PreparedOperation(
                "Scholarship Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_scholarship(p["scholarship_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(
                    _scholarship_mod.scholarships_collection, {"scholarship_id": p["scholarship_id"]}
                ),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_scholarship_mod.scholarships_collection, snap),
            ),
            None,
        )

    if action_key in delete_app_actions:
        params, err = _extract_entities_and_params(nlu_result, payload, {"application_id"})
        if err or params is None:
            return None, err
        app_id, app_err = _require_non_empty_str(params, "application_id")
        if app_err or not app_id:
            return None, app_err
        params["application_id"] = app_id
        return (
            _PreparedOperation(
                "Scholarship Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_application(p["application_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(
                    _scholarship_mod.applications_collection, {"application_id": p["application_id"]}
                ),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_scholarship_mod.applications_collection, snap),
            ),
            None,
        )

    return None, "This scholarship operation is not enabled yet."


def _prepare_admission_op(
    action_key: str,
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show_admission_applications", "list_admission_applications",
        "show_pending_admissions", "list_pending_admissions",
        "show_pending_admission_applications", "list_pending_admission_applications",
        "search_admissions", "get_admission", "show", "list", "search", "get", "lookup",
    }
    create_actions = {"create_admission", "submit_admission", "add_admission", "apply_admission", "create", "submit", "apply", "add"}
    update_actions = {"update_admission_status", "approve_admission", "reject_admission", "review_admission", "approve", "reject", "update"}
    delete_actions = {"delete_admission", "remove_admission", "delete", "remove"}

    adm_singular = ("admission", "admission_application", "application")
    adm_read_nouns = adm_singular + ("admissions", "admission_applications", "applications")

    if _matches_action(action_key, read_actions, ("show", "list", "search", "get", "find", "view"), adm_read_nouns):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"application_id", "applicant_name", "name", "program", "status"}
        )
        if err or params is None:
            return None, err
        if "name" in params and "applicant_name" not in params:
            params["applicant_name"] = params["name"]

        def _exec_read(p: dict[str, Any], _app: bool, overrides: dict[str, Callable]) -> Any:
            if p.get("application_id"):
                return get_admission(str(p["application_id"]).strip())
            fn = overrides.get("search_admissions", search_admissions)
            return fn(applicant_name=p.get("applicant_name"), program=p.get("program"), status=p.get("status"))

        return _PreparedOperation("Admission Management", action_key, ActionType.READ, params, _exec_read), None

    if _matches_action(action_key, create_actions, ("create", "submit", "apply", "add"), adm_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"applicant_name", "name", "email", "phone", "program", "academic_year"}
        )
        if err or params is None:
            return None, err
        if "name" in params and "applicant_name" not in params:
            params["applicant_name"] = params["name"]
        for req in ("applicant_name", "email", "phone", "program", "academic_year"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        return (
            _PreparedOperation(
                "Admission Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: create_admission(dict(p)),
                rollback_fn=lambda _p, _snap, res: (
                    _rollback_delete_created(
                        _admission_mod.admissions_collection, {"application_id": res["application_id"]}
                    )
                    if isinstance(res, dict) and res.get("application_id")
                    else False
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_actions, ("approve", "reject", "review", "update"), adm_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"application_id", "status", "new_status"})
        if err or params is None:
            return None, err
        app_id, app_err = _require_non_empty_str(params, "application_id")
        if app_err or not app_id:
            return None, app_err
        new_status = params.get("new_status") or params.get("status")
        if not new_status:
            if "approve" in action_key:
                new_status = "APPROVED"
            elif "reject" in action_key:
                new_status = "REJECTED"
            else:
                return None, "status or new_status is required."
        params["application_id"] = app_id
        params["new_status"] = str(new_status).strip().upper()
        return (
            _PreparedOperation(
                "Admission Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, app, _ov: update_admission_status(
                    p["application_id"], p["new_status"], approved=app
                ),
                snapshot_fn=lambda p: _snapshot_by_filter(
                    _admission_mod.admissions_collection, {"application_id": p["application_id"]}
                ),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _admission_mod.admissions_collection, {"application_id": p["application_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_actions, ("delete", "remove"), adm_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"application_id"})
        if err or params is None:
            return None, err
        app_id, app_err = _require_non_empty_str(params, "application_id")
        if app_err or not app_id:
            return None, app_err
        params["application_id"] = app_id
        return (
            _PreparedOperation(
                "Admission Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_admission(p["application_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(
                    _admission_mod.admissions_collection, {"application_id": p["application_id"]}
                ),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_admission_mod.admissions_collection, snap),
            ),
            None,
        )

    return None, "This admission operation is not enabled yet."


def _prepare_examination_op(
    action_key: str,
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show", "list", "search", "get",
        "show_examinations", "list_examinations", "search_examinations",
        "show_exam_records", "get_examination", "get_student_exam_results",
        "show_exam_results", "show_results", "get_results", "show_student_results",
        "calculate_percentage", "calculate_examination_percentage",
        "calculate_exam_statistics", "generate_result_summary",
    }
    create_actions = {"create_examination", "schedule_examination", "add_examination", "create", "schedule", "add"}
    marks_actions = {
        "record_marks", "record_student_marks", "enter_marks",
        "update_marks", "update_student_marks",
    }
    pub_req_actions = {"request_result_publication", "request_publication"}
    publish_actions = {"publish_results", "publish_examination_results", "publish"}
    update_exam_actions = {"update_examination", "update", "modify", "edit"}
    delete_actions = {"delete_examination", "remove_examination", "delete", "remove"}

    exm_singular = ("examination", "exam", "examination_record", "exam_record")
    exm_read_nouns = exm_singular + (
        "examinations", "exams", "exam_records", "exam_results",
        "student_exam_results", "results", "student_results",
        "examination_results", "percentage", "examination_percentage",
    )

    if _matches_action(action_key, read_actions, ("show", "list", "search", "get", "find", "view", "calculate", "generate"), exm_read_nouns):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"exam_id", "student_id", "exam_name", "subject", "department", "status"}
        )
        if err or params is None:
            return None, err

        def _exec_read(p: dict[str, Any], _app: bool, overrides: dict[str, Callable]) -> Any:
            if ("calculate" in action_key or "percentage" in action_key or "statistics" in action_key) and p.get("exam_id"):
                return calculate_exam_statistics(str(p["exam_id"]).strip())
            if ("result" in action_key or "summary" in action_key) and p.get("student_id"):
                return get_student_exam_results(str(p["student_id"]).strip())
            if p.get("exam_id"):
                return get_examination(str(p["exam_id"]).strip())
            fn = overrides.get("search_examinations", search_examinations)
            return fn(
                exam_name=p.get("exam_name"),
                subject=p.get("subject"),
                department=p.get("department"),
                status=p.get("status"),
            )

        return _PreparedOperation("Examination Management", action_key, ActionType.READ, params, _exec_read), None

    if _matches_action(action_key, create_actions, ("create", "schedule", "add"), exm_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"exam_name", "subject", "department", "exam_date", "total_marks"}
        )
        if err or params is None:
            return None, err
        for req in ("exam_name", "subject", "department", "exam_date"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        if params.get("total_marks") is None:
            return None, "total_marks is required."
        return (
            _PreparedOperation(
                "Examination Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: create_examination(dict(p)),
                rollback_fn=lambda _p, _snap, res: (
                    _rollback_delete_created(_examination_mod.examinations_collection, {"exam_id": res["exam_id"]})
                    if isinstance(res, dict) and res.get("exam_id")
                    else False
                ),
            ),
            None,
        )

    if action_key in marks_actions:
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"exam_id", "student_id", "marks_obtained", "marks"}
        )
        if err or params is None:
            return None, err
        exam_id, e_err = _require_non_empty_str(params, "exam_id")
        stu_id, s_err = _require_non_empty_str(params, "student_id")
        if e_err or not exam_id or s_err or not stu_id:
            return None, e_err or s_err
        raw_marks = params.get("marks_obtained") if params.get("marks_obtained") is not None else params.get("marks")
        if raw_marks is None:
            return None, "marks_obtained is required."
        try:
            marks_val = float(raw_marks)
        except (TypeError, ValueError):
            return None, "marks_obtained must be a valid number."
        params["exam_id"] = exam_id
        params["student_id"] = stu_id
        params["marks_obtained"] = marks_val

        def _exec_marks(p: dict[str, Any], app: bool, _ov: dict[str, Callable]) -> Any:
            if action_key in {"update_marks", "update_student_marks"}:
                return update_student_marks(p["exam_id"], p["student_id"], p["marks_obtained"], approved=app)
            existing = _examination_mod.results_collection.find_one({"exam_id": p["exam_id"], "student_id": p["student_id"]}, {"_id": 1})
            if existing:
                return update_student_marks(p["exam_id"], p["student_id"], p["marks_obtained"], approved=app)
            return record_student_marks(p["exam_id"], p["student_id"], p["marks_obtained"])

        def _rb_marks(p: dict[str, Any], snap: Any, res: Any) -> bool:
            if isinstance(snap, dict):
                return _rollback_restore_updated(
                    _examination_mod.results_collection, {"exam_id": p["exam_id"], "student_id": p["student_id"]}, snap
                )
            if isinstance(res, dict) and isinstance(res.get("result"), dict) and res["result"].get("result_id"):
                return _rollback_delete_created(_examination_mod.results_collection, {"result_id": res["result"]["result_id"]})
            return False

        return (
            _PreparedOperation(
                "Examination Management",
                action_key,
                ActionType.UPDATE,
                params,
                _exec_marks,
                snapshot_fn=lambda p: _snapshot_by_filter(
                    _examination_mod.results_collection, {"exam_id": p["exam_id"], "student_id": p["student_id"]}
                ),
                rollback_fn=_rb_marks,
            ),
            None,
        )

    if action_key in pub_req_actions:
        params, err = _extract_entities_and_params(nlu_result, payload, {"exam_id"})
        if err or params is None:
            return None, err
        exam_id, e_err = _require_non_empty_str(params, "exam_id")
        if e_err or not exam_id:
            return None, e_err
        params["exam_id"] = exam_id
        return (
            _PreparedOperation(
                "Examination Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: request_result_publication(p["exam_id"]),
                snapshot_fn=lambda p: _snapshot_by_filter(_examination_mod.examinations_collection, {"exam_id": p["exam_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _examination_mod.examinations_collection, {"exam_id": p["exam_id"]}, snap
                ),
            ),
            None,
        )

    if action_key in publish_actions:
        params, err = _extract_entities_and_params(nlu_result, payload, {"exam_id"})
        if err or params is None:
            return None, err
        exam_id, e_err = _require_non_empty_str(params, "exam_id")
        if e_err or not exam_id:
            return None, e_err
        params["exam_id"] = exam_id
        return (
            _PreparedOperation(
                "Examination Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, app, _ov: publish_examination_results(p["exam_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_examination_mod.examinations_collection, {"exam_id": p["exam_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _examination_mod.examinations_collection, {"exam_id": p["exam_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_exam_actions, ("update", "modify", "edit"), exm_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"exam_id", "exam_name", "subject", "department", "exam_date", "total_marks"}
        )
        if err or params is None:
            return None, err
        exam_id, e_err = _require_non_empty_str(params, "exam_id")
        if e_err or not exam_id:
            return None, e_err
        updates = {k: v for k, v in params.items() if k != "exam_id" and v is not None}
        if not updates:
            return None, "Provide at least one examination field to update."
        params["exam_id"] = exam_id
        params["_updates"] = updates
        return (
            _PreparedOperation(
                "Examination Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: update_examination(p["exam_id"], dict(p["_updates"])),
                snapshot_fn=lambda p: _snapshot_by_filter(_examination_mod.examinations_collection, {"exam_id": p["exam_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _examination_mod.examinations_collection, {"exam_id": p["exam_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_actions, ("delete", "remove"), exm_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"exam_id"})
        if err or params is None:
            return None, err
        exam_id, e_err = _require_non_empty_str(params, "exam_id")
        if e_err or not exam_id:
            return None, e_err
        params["exam_id"] = exam_id
        return (
            _PreparedOperation(
                "Examination Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_examination(p["exam_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_examination_mod.examinations_collection, {"exam_id": p["exam_id"]}),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_examination_mod.examinations_collection, snap),
            ),
            None,
        )

    return None, "This examination operation is not enabled yet."


def _prepare_faculty_op(
    action_key: str,
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show", "list", "search", "find", "get", "lookup",
        "find_faculty_member", "find_faculty_members", "show_faculty", "list_faculty",
        "search_faculty", "show_faculty_records", "get_faculty",
        "show_faculty_profile", "get_faculty_profile", "lookup_faculty",
    }
    create_actions = {"create_faculty", "register_faculty", "add_faculty", "create", "register", "add"}
    update_actions = {"update_faculty", "modify_faculty", "edit_faculty", "update", "modify", "edit"}
    delete_actions = {"delete_faculty", "remove_faculty", "delete", "remove"}

    fac_singular = ("faculty", "faculty_member", "faculty_record", "faculty_profile", "faculty_details", "new_faculty")
    fac_read_nouns = fac_singular + ("faculty_members", "faculty_records", "faculty_profiles", "profiles")
    fac_upd_nouns = fac_singular + ("faculty_designation", "faculty_department", "faculty_email", "faculty_subjects")

    if _matches_action(action_key, read_actions, ("show", "list", "search", "find", "get", "retrieve", "view"), fac_read_nouns):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"faculty_id", "faculty_name", "name", "department", "designation"}
        )
        if err or params is None:
            return None, err
        if "faculty_name" in params and "name" not in params:
            params["name"] = params["faculty_name"]

        def _exec_read(p: dict[str, Any], _app: bool, overrides: dict[str, Callable]) -> Any:
            if p.get("faculty_id"):
                fn = overrides.get("get_faculty", get_faculty)
                return fn(str(p["faculty_id"]).strip())
            fn = overrides.get("search_faculty", search_faculty)
            return fn(name=p.get("name"), department=p.get("department"), designation=p.get("designation"))

        return _PreparedOperation("Faculty Management", action_key, ActionType.READ, params, _exec_read), None

    if _matches_action(action_key, create_actions, ("create", "register", "add"), fac_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"name", "faculty_name", "email", "department", "designation", "subjects"}
        )
        if err or params is None:
            return None, err
        if "faculty_name" in params and "name" not in params:
            params["name"] = params["faculty_name"]
        for req in ("name", "email", "department", "designation"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        return (
            _PreparedOperation(
                "Faculty Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: create_faculty(dict(p)),
                rollback_fn=lambda _p, _snap, res: (
                    _rollback_delete_created(_faculty_mod.faculty_collection, {"faculty_id": res["faculty_id"]})
                    if isinstance(res, dict) and res.get("faculty_id")
                    else False
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_actions, ("update", "modify", "edit"), fac_upd_nouns):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"faculty_id", "name", "faculty_name", "email", "department", "designation", "subjects"}
        )
        if err or params is None:
            return None, err
        if "faculty_name" in params and "name" not in params:
            params["name"] = params["faculty_name"]
        fac_id, f_err = _require_non_empty_str(params, "faculty_id")
        if f_err or not fac_id:
            return None, f_err
        updates = {k: v for k, v in params.items() if k not in {"faculty_id", "faculty_name"} and v is not None}
        if not updates:
            return None, "Provide at least one faculty field to update."
        params["faculty_id"] = fac_id
        params["_updates"] = updates
        return (
            _PreparedOperation(
                "Faculty Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: update_faculty(p["faculty_id"], dict(p["_updates"])),
                snapshot_fn=lambda p: _snapshot_by_filter(_faculty_mod.faculty_collection, {"faculty_id": p["faculty_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _faculty_mod.faculty_collection, {"faculty_id": p["faculty_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_actions, ("delete", "remove"), fac_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"faculty_id"})
        if err or params is None:
            return None, err
        fac_id, f_err = _require_non_empty_str(params, "faculty_id")
        if f_err or not fac_id:
            return None, f_err
        params["faculty_id"] = fac_id
        return (
            _PreparedOperation(
                "Faculty Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_faculty(p["faculty_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_faculty_mod.faculty_collection, {"faculty_id": p["faculty_id"]}),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_faculty_mod.faculty_collection, snap),
            ),
            None,
        )

    return None, "This faculty operation is not enabled yet."


def _prepare_research_op(
    action_key: str,
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show", "list", "search", "get", "lookup",
        "show_research", "list_research", "search_research_projects", "get_research_project",
        "show_research_projects", "list_research_projects",
        "list_ongoing_research_projects", "show_ongoing_research_projects",
        "search_ongoing_research_projects", "ongoing_research_projects",
        "track_research_progress",
    }
    create_actions = {"create_research_project", "create_research", "submit_research", "add_research_project", "create", "submit", "add"}
    update_fields_actions = {"update_research_project", "update_research", "update", "modify", "edit"}
    req_app_actions = {"request_research_approval"}
    status_actions = {"approve_research", "reject_research", "update_research_status", "approve", "reject"}
    delete_actions = {"delete_research_project", "delete_research", "remove_research_project", "delete", "remove"}

    res_singular = ("research", "research_project", "project", "research_record")
    res_read_nouns = res_singular + ("research_projects", "projects")

    if _matches_action(action_key, read_actions, ("show", "list", "search", "get", "find", "view", "track"), res_read_nouns + ("research_progress", "progress")):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"project_id", "title", "department", "student_id", "guide_id", "status"}
        )
        if err or params is None:
            return None, err

        def _exec_read(p: dict[str, Any], _app: bool, _ov: dict[str, Callable]) -> Any:
            if p.get("project_id") and ("progress" in action_key or "track" in action_key):
                return track_research_progress(str(p["project_id"]).strip())
            if p.get("project_id"):
                return get_research_project(str(p["project_id"]).strip())
            return search_research_projects(
                title=p.get("title"),
                department=p.get("department"),
                student_id=p.get("student_id"),
                guide_id=p.get("guide_id"),
                status=p.get("status"),
            )

        return _PreparedOperation("Research Management", action_key, ActionType.READ, params, _exec_read), None

    if _matches_action(action_key, create_actions, ("create", "submit", "add"), res_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"title", "description", "department", "student_id", "guide_id", "research_area"}
        )
        if err or params is None:
            return None, err
        for req in ("title", "description", "department", "student_id", "guide_id"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        return (
            _PreparedOperation(
                "Research Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: create_research_project(dict(p)),
                rollback_fn=lambda _p, _snap, res: (
                    _rollback_delete_created(_research_mod.research_collection, {"project_id": res["project_id"]})
                    if isinstance(res, dict) and res.get("project_id")
                    else False
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_fields_actions, ("update", "modify", "edit"), res_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"project_id", "title", "description", "research_area", "guide_id", "progress_percentage", "progress_notes"}
        )
        if err or params is None:
            return None, err
        proj_id, p_err = _require_non_empty_str(params, "project_id")
        if p_err or not proj_id:
            return None, p_err
        updates = {k: v for k, v in params.items() if k != "project_id" and v is not None}
        if not updates:
            return None, "Provide at least one research field to update."
        params["project_id"] = proj_id
        params["_updates"] = updates
        return (
            _PreparedOperation(
                "Research Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: update_research_project(p["project_id"], dict(p["_updates"])),
                snapshot_fn=lambda p: _snapshot_by_filter(_research_mod.research_collection, {"project_id": p["project_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _research_mod.research_collection, {"project_id": p["project_id"]}, snap
                ),
            ),
            None,
        )

    if action_key in req_app_actions:
        params, err = _extract_entities_and_params(nlu_result, payload, {"project_id"})
        if err or params is None:
            return None, err
        proj_id, p_err = _require_non_empty_str(params, "project_id")
        if p_err or not proj_id:
            return None, p_err
        params["project_id"] = proj_id
        return (
            _PreparedOperation(
                "Research Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: request_research_approval(p["project_id"]),
                snapshot_fn=lambda p: _snapshot_by_filter(_research_mod.research_collection, {"project_id": p["project_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _research_mod.research_collection, {"project_id": p["project_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, status_actions, ("approve", "reject"), res_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"project_id", "status", "new_status"})
        if err or params is None:
            return None, err
        proj_id, p_err = _require_non_empty_str(params, "project_id")
        if p_err or not proj_id:
            return None, p_err
        new_status = params.get("new_status") or params.get("status")
        if not new_status:
            if "approve" in action_key:
                new_status = "APPROVED"
            elif "reject" in action_key:
                new_status = "REJECTED"
            else:
                return None, "status or new_status is required."
        params["project_id"] = proj_id
        params["new_status"] = str(new_status).strip().upper()
        return (
            _PreparedOperation(
                "Research Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, app, _ov: update_research_status(p["project_id"], p["new_status"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_research_mod.research_collection, {"project_id": p["project_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _research_mod.research_collection, {"project_id": p["project_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_actions, ("delete", "remove"), res_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"project_id"})
        if err or params is None:
            return None, err
        proj_id, p_err = _require_non_empty_str(params, "project_id")
        if p_err or not proj_id:
            return None, p_err
        params["project_id"] = proj_id
        return (
            _PreparedOperation(
                "Research Management",
                action_key,
                ActionType.DELETE,
                params,
                lambda p, app, _ov: delete_research_project(p["project_id"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_research_mod.research_collection, {"project_id": p["project_id"]}),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_research_mod.research_collection, snap),
            ),
            None,
        )

    return None, "This research operation is not enabled yet."


def _prepare_document_op(
    action_key: str,
    nlu_result: NLUResult,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    read_actions = {
        "show", "list", "search", "get", "lookup",
        "get_document", "search_documents", "list_documents", "show_documents",
    }
    process_actions = {
        "process_document", "analyze_document", "analyse_document",
        "upload_and_analyze", "upload_and_analyse",
        "analyze_marksheet", "analyse_marksheet",
        "extract_document", "validate_document", "classify_document",
        "check_missing_details", "check_document_validation",
        "check_document_missing_details", "extract_student_information",
        "extract_information", "extract_details",
        "process", "analyze", "analyse", "extract", "validate", "classify",
    }
    create_actions = {"upload_document", "create_document", "add_document", "upload", "create", "add"}
    req_ver_actions = {"request_document_verification", "request_verification"}
    status_actions = {"verify_document", "approve_document", "reject_document", "update_document_status", "verify", "approve", "reject"}
    update_meta_actions = {"update_document", "update", "modify", "edit"}
    delete_actions = {"delete_document", "remove_document", "delete", "remove"}

    doc_singular = ("document", "document_record", "uploaded_document", "document_details", "missing_details", "marksheet")
    doc_read_nouns = doc_singular + ("documents", "document_records")

    is_raw_upload = bool(isinstance(payload, dict) and payload.get("file_content") and not payload.get("document_id"))
    if not is_raw_upload and _matches_action(
        action_key,
        process_actions,
        ("process", "analyze", "analyse", "extract", "validate", "classify", "check"),
        doc_singular,
    ):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"document_id", "use_ai"}
        )
        if err or params is None:
            return None, err
        doc_id, d_err = _require_non_empty_str(params, "document_id")
        if d_err or not doc_id:
            return None, d_err
        params["document_id"] = doc_id

        def _exec_process(p: dict[str, Any], _app: bool, ov: dict[str, Callable]) -> Any:
            rec = get_document(p["document_id"])
            if not rec.get("success"):
                return rec
            allowed, deny_reason = authorize_document_access(
                rec["document"],
                actor_id=p.get("_actor_id"),
                actor_role=p.get("_actor_role"),
                actor_permissions=p.get("_actor_permissions"),
                operation="process",
            )
            if not allowed:
                return {"success": False, "message": deny_reason or "Access denied for document."}
            fn = ov.get("process_document", process_document)
            return fn(
                p["document_id"],
                actor_id=p.get("_actor_id"),
                actor_role=p.get("_actor_role"),
                use_ai=bool(p.get("use_ai", True)),
            )

        proc_action_type = ActionType.CREATE if "upload" in action_key else ActionType.READ
        return _PreparedOperation("Document Management", action_key, proc_action_type, params, _exec_process), None

    if _matches_action(action_key, read_actions, ("show", "list", "search", "get", "find", "view"), doc_read_nouns):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"document_id", "owner_id", "owner_type", "document_type", "status"}
        )
        if err or params is None:
            return None, err

        def _exec_read(p: dict[str, Any], _app: bool, _ov: dict[str, Callable]) -> Any:
            actor_id = p.get("_actor_id")
            actor_role = p.get("_actor_role")
            actor_perms = p.get("_actor_permissions")
            if p.get("document_id"):
                res = get_document(str(p["document_id"]).strip())
                if res.get("success") and isinstance(res.get("document"), dict) and actor_role:
                    allowed, deny_reason = authorize_document_access(
                        res["document"],
                        actor_id=actor_id,
                        actor_role=actor_role,
                        actor_permissions=actor_perms,
                        operation="read",
                    )
                    if not allowed:
                        return {"success": False, "message": deny_reason or "Access denied for document."}
                return res
            search_res = search_documents(
                owner_id=p.get("owner_id"),
                owner_type=p.get("owner_type"),
                document_type=p.get("document_type"),
                status=p.get("status"),
            )
            if search_res.get("success") and isinstance(search_res.get("documents"), list) and actor_role:
                accessible = filter_accessible_documents(
                    search_res["documents"],
                    actor_id=actor_id,
                    actor_role=actor_role,
                    actor_permissions=actor_perms,
                )
                search_res["documents"] = accessible
                search_res["count"] = len(accessible)
            return search_res

        return _PreparedOperation("Document Management", action_key, ActionType.READ, params, _exec_read), None

    if _matches_action(action_key, create_actions, ("upload", "create", "add"), doc_singular):
        params, err = _extract_entities_and_params(
            nlu_result, payload, {"file_name", "file_content", "owner_id", "owner_type", "document_type"}
        )
        if err or params is None:
            return None, err
        for req in ("file_name", "owner_id", "owner_type", "document_type"):
            _, req_err = _require_non_empty_str(params, req)
            if req_err:
                return None, req_err
        if not isinstance(params.get("file_content"), (bytes, bytearray)) or not params.get("file_content"):
            return None, "file_content (non-empty bytes) is required for document upload."
        params["file_content"] = bytes(params["file_content"])
        return (
            _PreparedOperation(
                "Document Management",
                action_key,
                ActionType.CREATE,
                params,
                lambda p, _app, _ov: upload_document(
                    file_name=p["file_name"],
                    file_content=p["file_content"],
                    owner_id=p["owner_id"],
                    owner_type=p["owner_type"],
                    document_type=p["document_type"],
                    uploaded_by=p.get("_actor_id"),
                    uploaded_by_role=p.get("_actor_role"),
                ),
                rollback_fn=lambda _p, _snap, res: (
                    bool(
                        delete_document(res["document_id"], approved=True, delete_file=True).get("success")
                    )
                    if isinstance(res, dict) and res.get("document_id")
                    else False
                ),
            ),
            None,
        )

    if action_key in req_ver_actions:
        params, err = _extract_entities_and_params(nlu_result, payload, {"document_id"})
        if err or params is None:
            return None, err
        doc_id, d_err = _require_non_empty_str(params, "document_id")
        if d_err or not doc_id:
            return None, d_err
        params["document_id"] = doc_id
        return (
            _PreparedOperation(
                "Document Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: request_document_verification(p["document_id"]),
                snapshot_fn=lambda p: _snapshot_by_filter(_document_mod.documents_collection, {"document_id": p["document_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _document_mod.documents_collection, {"document_id": p["document_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, status_actions, ("verify", "approve", "reject"), doc_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"document_id", "status", "new_status"})
        if err or params is None:
            return None, err
        doc_id, d_err = _require_non_empty_str(params, "document_id")
        if d_err or not doc_id:
            return None, d_err
        new_status = params.get("new_status") or params.get("status")
        if not new_status:
            if "verify" in action_key or "approve" in action_key:
                new_status = "VERIFIED"
            elif "reject" in action_key:
                new_status = "REJECTED"
            else:
                return None, "status or new_status is required."
        params["document_id"] = doc_id
        params["new_status"] = str(new_status).strip().upper()
        return (
            _PreparedOperation(
                "Document Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, app, _ov: update_document_status(p["document_id"], p["new_status"], approved=app),
                snapshot_fn=lambda p: _snapshot_by_filter(_document_mod.documents_collection, {"document_id": p["document_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _document_mod.documents_collection, {"document_id": p["document_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, update_meta_actions, ("update", "modify", "edit"), doc_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"document_id", "document_type"})
        if err or params is None:
            return None, err
        doc_id, d_err = _require_non_empty_str(params, "document_id")
        doc_type, dt_err = _require_non_empty_str(params, "document_type")
        if d_err or not doc_id or dt_err or not doc_type:
            return None, d_err or dt_err
        params["document_id"] = doc_id
        params["_updates"] = {"document_type": doc_type}
        return (
            _PreparedOperation(
                "Document Management",
                action_key,
                ActionType.UPDATE,
                params,
                lambda p, _app, _ov: update_document_metadata(p["document_id"], dict(p["_updates"])),
                snapshot_fn=lambda p: _snapshot_by_filter(_document_mod.documents_collection, {"document_id": p["document_id"]}),
                rollback_fn=lambda p, snap, _res: _rollback_restore_updated(
                    _document_mod.documents_collection, {"document_id": p["document_id"]}, snap
                ),
            ),
            None,
        )

    if _matches_action(action_key, delete_actions, ("delete", "remove"), doc_singular):
        params, err = _extract_entities_and_params(nlu_result, payload, {"document_id"})
        if err or params is None:
            return None, err
        doc_id, d_err = _require_non_empty_str(params, "document_id")
        if d_err or not doc_id:
            return None, d_err
        params["document_id"] = doc_id

        def _post_audit_unlink(_p: dict[str, Any], snap: Any) -> None:
            if isinstance(snap, dict) and snap.get("file_path"):
                try:
                    upload_root = UPLOAD_DIR.resolve()
                    candidate = Path(str(snap["file_path"])).resolve()
                    if candidate.parent == upload_root and candidate.exists():
                        candidate.unlink()
                except OSError:
                    pass

        return (
            _PreparedOperation(
                "Document Management",
                action_key,
                ActionType.DELETE,
                params,
                # Delay file unlink until mandatory execution audit succeeds so DB rollback is lossless.
                lambda p, app, _ov: delete_document(p["document_id"], approved=app, delete_file=False),
                snapshot_fn=lambda p: _snapshot_by_filter(_document_mod.documents_collection, {"document_id": p["document_id"]}),
                rollback_fn=lambda _p, snap, _res: _rollback_reinsert_deleted(_document_mod.documents_collection, snap),
                post_audit_fn=_post_audit_unlink,
            ),
            None,
        )

    return None, "This document operation is not enabled yet."


def _prepare_module_operation(
    *,
    nlu_result: NLUResult,
    command: str,
    expected_action_type: ActionType,
    payload: Optional[dict[str, Any]],
) -> tuple[Optional[_PreparedOperation], Optional[str]]:
    module = nlu_result.module or ""
    normalized_actions = [
        a.strip().lower().replace(" ", "_")
        for a in nlu_result.requested_actions
        if isinstance(a, str) and a.strip()
    ]
    if not normalized_actions:
        return None, f"This {module.split()[0].lower() if module else 'module'} operation is not enabled yet."

    unique_actions = list(dict.fromkeys(normalized_actions))
    read_synonym_verbs = frozenset({
        "show", "list", "search", "find", "get",
        "view", "fetch", "retrieve", "lookup", "filter", "inspect",
    })
    if len(unique_actions) > 1:
        if expected_action_type == ActionType.READ and all(a in read_synonym_verbs for a in unique_actions):
            unique_actions = [unique_actions[0]]
        else:
            return None, "Multiple distinct actions in one execution call are not permitted."

    action_key = unique_actions[0]

    preparers: dict[str, Callable[[], tuple[Optional[_PreparedOperation], Optional[str]]]] = {
        "Student Management": lambda: _prepare_student_op(action_key, nlu_result, payload),
        "Scholarship Management": lambda: _prepare_scholarship_op(action_key, nlu_result, payload),
        "Attendance Management": lambda: _prepare_attendance_op(action_key, nlu_result, command, payload),
        "Admission Management": lambda: _prepare_admission_op(action_key, nlu_result, payload),
        "Examination Management": lambda: _prepare_examination_op(action_key, nlu_result, payload),
        "Faculty Management": lambda: _prepare_faculty_op(action_key, nlu_result, payload),
        "Research Management": lambda: _prepare_research_op(action_key, nlu_result, payload),
        "Document Management": lambda: _prepare_document_op(action_key, nlu_result, payload),
    }

    preparer = preparers.get(module)
    if preparer is None:
        return None, f"{module} is not connected to execution yet."

    prepared, err = preparer()
    if err or prepared is None:
        return None, err or f"This {module} operation is not enabled yet."

    if prepared.action_type != expected_action_type:
        return (
            None,
            f"Action type mismatch: operation resolves to {prepared.action_type.value}, "
            f"expected {expected_action_type.value}.",
        )

    return prepared, None


# ---------------------------------------------------------------------------
# Hardened Primary Execution Agent Entrypoint
# ---------------------------------------------------------------------------

def _blocked_result(
    *,
    execution_id: str,
    executed_at: str,
    status: ExecutionStatus,
    message: str,
    error: str,
    command_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    module: Optional[str] = None,
    requested_action: Optional[str] = None,
    action_type: Optional[str] = None,
    risk_level: Optional[str] = None,
    principal_id: Optional[str] = None,
    principal_role: Optional[str] = None,
    assessment_id: Optional[str] = None,
    decision_id: Optional[str] = None,
    approval_id: Optional[str] = None,
    approver_id: Optional[str] = None,
    approval_consumed: bool = False,
    audit_logged: bool = False,
    audit_status: str = "NOT_ATTEMPTED",
    audit_error: Optional[str] = None,
    rollback_attempted: bool = False,
    rollback_succeeded: bool = False,
) -> ExecutionResult:
    return ExecutionResult(
        success=False,
        status=status,
        execution_id=execution_id,
        idempotency_key=idempotency_key,
        command_id=command_id,
        module=module,
        requested_action=requested_action,
        action_type=action_type,
        risk_level=risk_level,
        message=message,
        error=error,
        result=None,
        principal_id=principal_id,
        principal_role=principal_role,
        assessment_id=assessment_id,
        decision_id=decision_id,
        approval_id=approval_id,
        approver_id=approver_id,
        approval_consumed=approval_consumed,
        audit_logged=audit_logged,
        audit_status=audit_status,
        audit_error=audit_error,
        rollback_attempted=rollback_attempted,
        rollback_succeeded=rollback_succeeded,
        executed_at=executed_at,
    )


def execute_authorized_workflow(
    *,
    command: str,
    nlu_result: NLUResult | dict[str, Any],
    capability_result: CapabilityResult | dict[str, Any],
    risk_result: RiskDecisionResult | dict[str, Any],
    decision_result: DecisionAgentResult | dict[str, Any],
    approval_result: Optional[Any] = None,
    auth_token: Optional[str] = None,
    approval_id: Optional[str] = None,
    approval_token: Optional[str] = None,
    enhanced_auth_token: Optional[str] = None,
    command_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    payload: Optional[dict[str, Any]] = None,
    untrusted_context: Optional[dict[str, Any]] = None,
    critical_policy: Optional[CriticalSecurityPolicy] = None,
    handler_overrides: Optional[dict[str, Callable[..., Any]]] = None,
) -> ExecutionResult:
    """
    Execute an authorized college administration operation only after verifying:
    - Trusted backend authentication and RBAC permissions
    - Untrusted claims rejection and strict payload sanitization
    - Cryptographic Risk Assessment and Decision Agent proofs
    - Cross-agent command, user, module, action, and risk bindings
    - Server-side CRITICAL execution policy and enhanced authorization
    - Human Approval verification, separation of duties, and single-use consumption
    - Atomic idempotency / concurrency locking and fail-closed audit persistence
    """
    execution_id = f"EXE-{uuid4().hex[:10].upper()}"
    executed_at = datetime.now(timezone.utc).isoformat()
    effective_command = (command or "").strip()

    # 1. Validate upstream schemas safely.
    try:
        nlu_obj = nlu_result if isinstance(nlu_result, NLUResult) else NLUResult.model_validate(nlu_result)
        cap_obj = (
            capability_result
            if isinstance(capability_result, CapabilityResult)
            else CapabilityResult.model_validate(capability_result)
        )
        risk_obj = (
            risk_result
            if isinstance(risk_result, RiskDecisionResult)
            else RiskDecisionResult.model_validate(risk_result)
        )
        dec_obj = (
            decision_result
            if isinstance(decision_result, DecisionAgentResult)
            else DecisionAgentResult.model_validate(decision_result)
        )
    except Exception as exc:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            idempotency_key=idempotency_key,
            message="Execution blocked: invalid or incomplete workflow verification state.",
            error=f"Invalid verification payload ({type(exc).__name__}).",
        )

    module = nlu_obj.module
    risk_level = risk_obj.risk_level.value
    action_type = risk_obj.action_type.value
    assessment_id = risk_obj.assessment_id
    decision_id = dec_obj.decision_id
    effective_approval_id = (
        approval_id
        or (
            approval_result.get("approval_id")
            if isinstance(approval_result, dict)
            else getattr(approval_result, "approval_id", None)
        )
    )
    if isinstance(effective_approval_id, str):
        effective_approval_id = effective_approval_id.strip() or None

    risk_dict = risk_obj.model_dump(mode="json")
    dec_dict = dec_obj.model_dump(mode="json")
    if not effective_command:
        effective_command = nlu_obj.intent.strip()

    # 2. Reject untrusted caller claims and unsafe payload operators.
    if _detect_untrusted_context(untrusted_context):
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            message="Execution blocked: untrusted authorization or policy claims detected.",
            error="Untrusted authorization or approval flags are never accepted.",
        )

    if payload is not None:
        unsafe_err = _contains_unsafe_payload_keys(payload)
        if unsafe_err:
            return _blocked_result(
                execution_id=execution_id,
                executed_at=executed_at,
                status=ExecutionStatus.BLOCKED,
                command_id=command_id,
                module=module,
                action_type=action_type,
                risk_level=risk_level,
                assessment_id=assessment_id,
                decision_id=decision_id,
                approval_id=effective_approval_id,
                message=f"Execution blocked: {unsafe_err}",
                error=unsafe_err,
            )

    # 3. Verify capability & module allowlist.
    if not cap_obj.supported or nlu_obj.domain != "EDUCATION" or module not in SUPPORTED_MODULES:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            assessment_id=assessment_id,
            decision_id=decision_id,
            message="Execution blocked: unsupported capability or educational module.",
            error="Unsupported workflow or module.",
        )

    # 4. Verify backend user authentication & RBAC permissions.
    principal = verify_backend_auth_token(auth_token)
    if not principal.authenticated or not principal.user_id or principal.role not in ROLE_PERMISSIONS:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            assessment_id=assessment_id,
            decision_id=decision_id,
            message="Execution blocked: backend authorization required.",
            error="Backend user authorization is missing or invalid.",
        )

    required_perms = _required_permissions(
        module,
        risk_obj.action_type,
        risk_obj.risk_factors.operation_scope,
    )
    if risk_obj.risk_level == RiskLevel.CRITICAL and "enhanced:authorization" not in required_perms:
        required_perms.append("enhanced:authorization")
    missing_perms = [p for p in required_perms if p not in set(principal.permissions)]
    if missing_perms:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            message="Execution blocked: insufficient backend permissions.",
            error="Missing required permissions: " + ", ".join(missing_perms),
        )

    # 5. Verify Risk Assessment cryptographic proof & principal binding.
    if (
        risk_obj.decision != DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
        or risk_obj.execution_allowed is not True
        or risk_obj.risk_factors.user_authorized is not True
        or risk_obj.risk_factors.principal_id != principal.user_id
        or not verify_decision_proof(risk_dict, effective_command)
    ):
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            message="Execution blocked: backend risk authorization proof could not be verified.",
            error="Backend risk authorization proof could not be verified.",
        )

    # 6. Verify Decision Agent cryptographic proof & cross-agent bindings.
    if (
        dec_obj.decision != FinalDecision.PROCEED
        or dec_obj.execution_allowed is not True
        or dec_obj.authorization_status != AuthorizationStatus.AUTHORIZED
        or not verify_decision_result_proof(dec_dict, effective_command)
    ):
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            message="Execution blocked: decision verification failed.",
            error="Valid Decision Agent authorization proof is missing or tampered.",
        )

    if (
        dec_obj.module != module
        or dec_obj.action_type != action_type
        or dec_obj.risk_level != risk_level
        or dec_obj.decision_factors.get("principal_id") != principal.user_id
        or dec_obj.decision_factors.get("risk_assessment_id") != assessment_id
    ):
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            message="Execution blocked: workflow binding mismatch.",
            error="Decision binding mismatch across user, module, action, or risk assessment.",
        )

    # 7. Independent CRITICAL server-side policy + enhanced auth verification.
    if risk_obj.risk_level == RiskLevel.CRITICAL:
        resolved_policy = get_configured_critical_policy(critical_policy)
        crit_permitted, crit_reason = _is_critical_operation_permitted_by_policy(
            policy=resolved_policy,
            nlu_result=nlu_obj,
            capability_result=cap_obj,
            risk_result=risk_obj,
        )
        if not crit_permitted:
            return _blocked_result(
                execution_id=execution_id,
                executed_at=executed_at,
                status=ExecutionStatus.BLOCKED,
                command_id=command_id,
                module=module,
                action_type=action_type,
                risk_level=risk_level,
                principal_id=principal.user_id,
                principal_role=principal.role,
                assessment_id=assessment_id,
                decision_id=decision_id,
                message=f"Execution blocked: {crit_reason}",
                error=crit_reason,
            )

        enh_ok, _, enh_err = verify_enhanced_auth_token(enhanced_auth_token, effective_command)
        if not enh_ok or risk_obj.risk_factors.enhanced_authorization_verified is not True:
            return _blocked_result(
                execution_id=execution_id,
                executed_at=executed_at,
                status=ExecutionStatus.BLOCKED,
                command_id=command_id,
                module=module,
                action_type=action_type,
                risk_level=risk_level,
                principal_id=principal.user_id,
                principal_role=principal.role,
                assessment_id=assessment_id,
                decision_id=decision_id,
                message="Execution blocked: enhanced authorization required.",
                error=enh_err or "Enhanced authorization is required for critical operations.",
            )

    # 8. Verify Human Approval status, cryptographic proofs & separation of duties.
    raw_app_status = None
    if approval_result is not None:
        raw_app_status = (
            approval_result.get("approval_status")
            if isinstance(approval_result, dict)
            else getattr(approval_result, "approval_status", None)
        )
        if hasattr(raw_app_status, "value"):
            raw_app_status = raw_app_status.value

    if raw_app_status in {
        ApprovalStatus.PENDING.value,
        ApprovalStatus.REJECTED.value,
        ApprovalStatus.EXPIRED.value,
        ApprovalStatus.REQUEST_CHANGES.value,
    }:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.PENDING_APPROVAL
            if raw_app_status == ApprovalStatus.PENDING.value
            else ExecutionStatus.REJECTED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            message=f"Execution blocked: approval status is '{raw_app_status}'.",
            error=f"Approval status is '{raw_app_status}', cannot execute.",
        )

    approval_needed = (
        risk_obj.risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL}
        or action_type in {"UPDATE", "DELETE"}
        or dec_obj.approval_required
        or risk_obj.requires_approval
        or (raw_app_status is not None and raw_app_status != ApprovalStatus.NOT_REQUIRED.value)
        or effective_approval_id is not None
    )

    if raw_app_status is not None and raw_app_status not in {
        ApprovalStatus.NOT_REQUIRED.value,
        ApprovalStatus.APPROVED.value,
    }:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            message="Execution blocked pending valid human approval.",
            error="Approval status is missing or invalid.",
        )

    tok_aid: Optional[str] = None
    approver_id: Optional[str] = None
    effective_approval_token = (approval_token or "").strip() or None

    if approval_needed:
        if raw_app_status is not None and raw_app_status != ApprovalStatus.APPROVED.value:
            return _blocked_result(
                execution_id=execution_id,
                executed_at=executed_at,
                status=ExecutionStatus.PENDING_APPROVAL,
                command_id=command_id,
                module=module,
                action_type=action_type,
                risk_level=risk_level,
                principal_id=principal.user_id,
                principal_role=principal.role,
                assessment_id=assessment_id,
                decision_id=decision_id,
                approval_id=effective_approval_id,
                message="Execution blocked pending verified human approval.",
                error="Human approval is required before execution.",
            )

        if effective_approval_id:
            reval_ok, reval_req, reval_msg = revalidate_approval_for_execution(
                approval_id=effective_approval_id,
                command=effective_command,
                user_id=principal.user_id,
                module=module,
                action_type=action_type,
                decision_data=dec_dict,
                consume=False,
            )
            if not reval_ok or reval_req is None:
                return _blocked_result(
                    execution_id=execution_id,
                    executed_at=executed_at,
                    status=ExecutionStatus.BLOCKED,
                    command_id=command_id,
                    module=module,
                    action_type=action_type,
                    risk_level=risk_level,
                    principal_id=principal.user_id,
                    principal_role=principal.role,
                    assessment_id=assessment_id,
                    decision_id=decision_id,
                    approval_id=effective_approval_id,
                    message=f"Execution blocked: {reval_msg}",
                    error=reval_msg,
                )
            if reval_req.risk_level != risk_level:
                return _blocked_result(
                    execution_id=execution_id,
                    executed_at=executed_at,
                    status=ExecutionStatus.BLOCKED,
                    command_id=command_id,
                    module=module,
                    action_type=action_type,
                    risk_level=risk_level,
                    principal_id=principal.user_id,
                    principal_role=principal.role,
                    assessment_id=assessment_id,
                    decision_id=decision_id,
                    approval_id=effective_approval_id,
                    message="Execution blocked: approval risk_level binding mismatch.",
                    error="Approval risk_level does not match assessed risk_level.",
                )
            approver_id = reval_req.decided_by
            if not effective_approval_token:
                effective_approval_token = resolve_verified_approval_token(
                    approval_id=effective_approval_id,
                    command=effective_command,
                    user_id=principal.user_id,
                    module=module,
                    action_type=action_type,
                )

        tok_ok, tok_aid, tok_approver, tok_err = verify_approval_token(
            effective_approval_token,
            effective_command,
            module=module,
            action_type=risk_obj.action_type,
        )
        if not tok_ok or risk_obj.risk_factors.approval_verified is not True:
            return _blocked_result(
                execution_id=execution_id,
                executed_at=executed_at,
                status=ExecutionStatus.BLOCKED,
                command_id=command_id,
                module=module,
                action_type=action_type,
                risk_level=risk_level,
                principal_id=principal.user_id,
                principal_role=principal.role,
                assessment_id=assessment_id,
                decision_id=decision_id,
                approval_id=effective_approval_id,
                message="Execution blocked pending verified human approval.",
                error=tok_err or "Verified human approval is required before execution.",
            )
        approver_id = approver_id or tok_approver
        if approver_id and approver_id == principal.user_id:
            return _blocked_result(
                execution_id=execution_id,
                executed_at=executed_at,
                status=ExecutionStatus.BLOCKED,
                command_id=command_id,
                module=module,
                action_type=action_type,
                risk_level=risk_level,
                principal_id=principal.user_id,
                principal_role=principal.role,
                assessment_id=assessment_id,
                decision_id=decision_id,
                approval_id=effective_approval_id,
                approver_id=approver_id,
                message="Execution blocked: separation-of-duties violation.",
                error="Separation-of-duties violation: requester and approver cannot be identical.",
            )

    # 9. Resolve strictly allowlisted module/action handler & validate parameters BEFORE claiming/consuming.
    prepared, prep_err = _prepare_module_operation(
        nlu_result=nlu_obj,
        command=effective_command,
        expected_action_type=risk_obj.action_type,
        payload=payload,
    )
    if prep_err or prepared is None:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            module=module,
            requested_action=", ".join(nlu_obj.requested_actions),
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            approver_id=approver_id,
            message=prep_err or "Operation is not enabled for execution.",
            error=prep_err or "Unsupported or invalid operation parameters.",
        )

    # 10. Atomic idempotency & concurrency claim BEFORE execution & BEFORE consuming approval.
    cmd_digest = compute_command_digest(effective_command)
    claim_keys = _build_claim_keys(
        decision_id=decision_id,
        command_id=command_id,
        idempotency_key=idempotency_key,
        approval_id=effective_approval_id,
        approval_token_aid=tok_aid,
        approval_needed=approval_needed,
    )
    resolved_idemp = idempotency_key.strip() if isinstance(idempotency_key, str) and idempotency_key.strip() else claim_keys[0]

    claimed, claim_err_code, claim_err_msg = _claim_idempotency(
        execution_id=execution_id,
        claim_keys=claim_keys,
        principal_id=principal.user_id,
        command_digest=cmd_digest,
    )
    if not claimed:
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.BLOCKED,
            command_id=command_id,
            idempotency_key=resolved_idemp,
            module=module,
            requested_action=prepared.action_key,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            approver_id=approver_id,
            message=claim_err_msg or "Duplicate execution blocked.",
            error=f"{claim_err_code}: {claim_err_msg}",
        )

    # 11. Persist mandatory initial execution audit record (fail closed).
    audit_doc = {
        "execution_id": execution_id,
        "idempotency_key": resolved_idemp,
        "claim_keys": claim_keys,
        "command_id": command_id,
        "command_digest": cmd_digest,
        "module": module,
        "requested_action": prepared.action_key,
        "action_type": action_type,
        "risk_level": risk_level,
        "principal_id": principal.user_id,
        "principal_role": principal.role,
        "assessment_id": assessment_id,
        "decision_id": decision_id,
        "approval_id": effective_approval_id,
        "approver_id": approver_id,
        "approval_status": raw_app_status or ("APPROVED" if approval_needed else "NOT_REQUIRED"),
        "approval_consumed": False,
        "status": ExecutionStatus.IN_PROGRESS.value,
        "started_at": executed_at,
        "completed_at": None,
        "audit_status": "RECORDED",
        "rollback_attempted": False,
        "rollback_succeeded": False,
        "error": None,
    }
    audit_ok, audit_err = _insert_execution_audit(audit_doc)
    if not audit_ok:
        _release_idempotency_claims(claim_keys, execution_id)
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.FAILED,
            command_id=command_id,
            idempotency_key=resolved_idemp,
            module=module,
            requested_action=prepared.action_key,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            approver_id=approver_id,
            message="Execution blocked under fail-closed policy: mandatory execution audit failed.",
            error=audit_err or "Audit persistence failed.",
            audit_logged=False,
            audit_status="FAILED",
            audit_error=audit_err,
        )

    # 12. Atomically consume approval record if approval_id is present (single-use anti-replay).
    approval_consumed = False
    if effective_approval_id:
        consume_ok, _, consume_msg = revalidate_approval_for_execution(
            approval_id=effective_approval_id,
            command=effective_command,
            user_id=principal.user_id,
            module=module,
            action_type=action_type,
            decision_data=dec_dict,
            consume=True,
        )
        if not consume_ok:
            _update_execution_audit(
                execution_id,
                {
                    "status": ExecutionStatus.BLOCKED.value,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "error": consume_msg,
                },
            )
            _finalize_idempotency_claims(claim_keys, execution_id, ExecutionStatus.BLOCKED.value)
            return _blocked_result(
                execution_id=execution_id,
                executed_at=executed_at,
                status=ExecutionStatus.BLOCKED,
                command_id=command_id,
                idempotency_key=resolved_idemp,
                module=module,
                requested_action=prepared.action_key,
                action_type=action_type,
                risk_level=risk_level,
                principal_id=principal.user_id,
                principal_role=principal.role,
                assessment_id=assessment_id,
                decision_id=decision_id,
                approval_id=effective_approval_id,
                approver_id=approver_id,
                message=f"Execution blocked: {consume_msg}",
                error=consume_msg,
                audit_logged=True,
                audit_status="RECORDED",
            )
        approval_consumed = True

    # 13. Take pre-mutation snapshot (when applicable) and execute allowlisted domain operation.
    overrides = handler_overrides or {}
    pre_snapshot = prepared.snapshot_fn(prepared.params) if prepared.snapshot_fn else None
    exec_params = dict(prepared.params)
    exec_params.setdefault("_actor_id", principal.user_id)
    exec_params.setdefault("_actor_role", principal.role)
    exec_params.setdefault("_actor_permissions", sorted(principal.permissions))

    try:
        raw_result = prepared.execute_fn(exec_params, approval_needed, overrides)
    except Exception as exc:
        err_msg = f"Domain execution failed ({type(exc).__name__}): {exc}"
        logger.exception("Execution %s domain handler raised an error.", execution_id)
        _update_execution_audit(
            execution_id,
            {
                "status": ExecutionStatus.FAILED.value,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "approval_consumed": approval_consumed,
                "error": err_msg,
            },
        )
        _finalize_idempotency_claims(claim_keys, execution_id, ExecutionStatus.FAILED.value)
        return _blocked_result(
            execution_id=execution_id,
            executed_at=executed_at,
            status=ExecutionStatus.FAILED,
            command_id=command_id,
            idempotency_key=resolved_idemp,
            module=module,
            requested_action=prepared.action_key,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            approver_id=approver_id,
            approval_consumed=approval_consumed,
            message="Operation execution failed safely.",
            error=err_msg,
            audit_logged=True,
            audit_status="RECORDED",
        )

    serialized_result = _serialize_result(raw_result)
    handler_ok = isinstance(serialized_result, dict) and serialized_result.get("success") is True
    completed_at = datetime.now(timezone.utc).isoformat()

    if not handler_ok:
        domain_err = (
            serialized_result.get("message")
            if isinstance(serialized_result, dict)
            else "Domain operation returned unsuccessful result."
        )
        _update_execution_audit(
            execution_id,
            {
                "status": ExecutionStatus.FAILED.value,
                "completed_at": completed_at,
                "approval_consumed": approval_consumed,
                "error": domain_err,
            },
        )
        _finalize_idempotency_claims(claim_keys, execution_id, ExecutionStatus.FAILED.value)
        return ExecutionResult(
            success=False,
            status=ExecutionStatus.FAILED,
            execution_id=execution_id,
            idempotency_key=resolved_idemp,
            command_id=command_id,
            module=module,
            requested_action=prepared.action_key,
            action_type=action_type,
            risk_level=risk_level,
            message=str(domain_err or "Operation failed."),
            error=str(domain_err or "Operation failed."),
            result=serialized_result,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            approver_id=approver_id,
            approval_consumed=approval_consumed,
            audit_logged=True,
            audit_status="RECORDED",
            executed_at=completed_at,
        )

    # 14. Persist mandatory COMPLETED audit record; trigger compensating rollback if audit fails!
    audit_upd_ok, audit_upd_err = _update_execution_audit(
        execution_id,
        {
            "status": ExecutionStatus.COMPLETED.value,
            "completed_at": completed_at,
            "approval_consumed": approval_consumed,
            "result_message": serialized_result.get("message"),
        },
    )
    if not audit_upd_ok:
        rollback_attempted = False
        rollback_succeeded = False
        if prepared.rollback_fn is not None and action_type in {"CREATE", "UPDATE", "DELETE"}:
            rollback_attempted = True
            rollback_succeeded = prepared.rollback_fn(
                prepared.params, pre_snapshot, serialized_result
            )

        _finalize_idempotency_claims(
            claim_keys,
            execution_id,
            ExecutionStatus.ROLLED_BACK.value if rollback_succeeded else ExecutionStatus.FAILED.value,
        )
        return _blocked_result(
            execution_id=execution_id,
            executed_at=completed_at,
            status=ExecutionStatus.ROLLED_BACK if rollback_succeeded else ExecutionStatus.FAILED,
            command_id=command_id,
            idempotency_key=resolved_idemp,
            module=module,
            requested_action=prepared.action_key,
            action_type=action_type,
            risk_level=risk_level,
            principal_id=principal.user_id,
            principal_role=principal.role,
            assessment_id=assessment_id,
            decision_id=decision_id,
            approval_id=effective_approval_id,
            approver_id=approver_id,
            approval_consumed=approval_consumed,
            message=(
                "Execution rolled back after mandatory audit persistence failure."
                if rollback_succeeded
                else "Mandatory execution audit persistence failed; failing closed."
            ),
            error=audit_upd_err or "Audit update failed.",
            audit_logged=False,
            audit_status="FAILED",
            audit_error=audit_upd_err,
            rollback_attempted=rollback_attempted,
            rollback_succeeded=rollback_succeeded,
        )

    if prepared.post_audit_fn is not None:
        prepared.post_audit_fn(prepared.params, pre_snapshot)

    _finalize_idempotency_claims(claim_keys, execution_id, ExecutionStatus.COMPLETED.value)
    logger.info(
        "Execution %s completed: module=%s action=%s type=%s risk=%s by=%s",
        execution_id,
        module,
        prepared.action_key,
        action_type,
        risk_level,
        principal.user_id,
    )

    return ExecutionResult(
        success=True,
        status=ExecutionStatus.COMPLETED,
        execution_id=execution_id,
        idempotency_key=resolved_idemp,
        command_id=command_id,
        module=module,
        requested_action=prepared.action_key,
        action_type=action_type,
        risk_level=risk_level,
        message=str(serialized_result.get("message") or "Operation executed successfully."),
        error=None,
        result=serialized_result,
        principal_id=principal.user_id,
        principal_role=principal.role,
        assessment_id=assessment_id,
        decision_id=decision_id,
        approval_id=effective_approval_id,
        approver_id=approver_id,
        approval_consumed=approval_consumed,
        audit_logged=True,
        audit_status="RECORDED",
        executed_at=completed_at,
    )


# ---------------------------------------------------------------------------
# Execution Audit Query Helpers
# ---------------------------------------------------------------------------

def get_execution_record(
    execution_id: str,
    *,
    actor_auth_token: str,
) -> dict[str, Any]:
    """Fetch a single execution audit record for an authorized caller."""
    clean_id = (execution_id or "").strip()
    if not clean_id:
        return {"success": False, "status_code": 400, "message": "execution_id is required."}

    principal = verify_backend_auth_token(actor_auth_token)
    if not principal.authenticated:
        return {"success": False, "status_code": 401, "message": "Authentication required."}
    if principal.role == "STUDENT":
        return {"success": False, "status_code": 403, "message": "Insufficient permissions to access execution records."}

    try:
        with pymongo.timeout(2.0):
            record = database[EXECUTION_AUDIT_COLLECTION].find_one(
                {"execution_id": clean_id},
                {"_id": 0},
            )
    except Exception as exc:
        return {
            "success": False,
            "status_code": 500,
            "message": f"Execution lookup failed ({type(exc).__name__}).",
        }

    if not isinstance(record, dict):
        return {"success": False, "status_code": 404, "message": "Execution record not found."}

    is_privileged = "approval:grant" in principal.permissions or "system:admin" in principal.permissions
    if not is_privileged and record.get("principal_id") != principal.user_id:
        return {"success": False, "status_code": 403, "message": "Access denied to execution record."}

    return {"success": True, "execution": record}


def list_execution_records(
    *,
    actor_auth_token: str,
    module: Optional[str] = None,
    status: Optional[str] = None,
) -> dict[str, Any]:
    """List execution audit records visible to the authenticated backend caller."""
    principal = verify_backend_auth_token(actor_auth_token)
    if not principal.authenticated:
        return {"success": False, "status_code": 401, "message": "Authentication required."}
    if principal.role == "STUDENT":
        return {"success": False, "status_code": 403, "message": "Insufficient permissions to access execution records."}

    query: dict[str, Any] = {}
    if module:
        query["module"] = module.strip()
    if status:
        query["status"] = status.strip().upper()

    is_privileged = "approval:grant" in principal.permissions or "system:admin" in principal.permissions
    if not is_privileged:
        query["principal_id"] = principal.user_id

    try:
        with pymongo.timeout(2.0):
            docs = list(database[EXECUTION_AUDIT_COLLECTION].find(query, {"_id": 0}).limit(100))
    except Exception as exc:
        return {
            "success": False,
            "status_code": 500,
            "message": f"Failed retrieving execution logs ({type(exc).__name__}).",
        }

    return {"success": True, "total": len(docs), "executions": docs}

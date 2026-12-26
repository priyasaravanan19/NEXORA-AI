from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import pymongo
from pydantic import BaseModel, Field

from app.agents.nlu_agent import MessageType, NLUResult
from app.agents.planning_agent import PlanningResult
from app.database import database

logger = logging.getLogger(__name__)
if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO)

# Ephemeral fallback key when NEXORA_AUTH_SECRET is not configured.
# Never logged or exposed outside this process.
_EPHEMERAL_SIGNING_KEY: bytes = secrets.token_bytes(32)

RISK_AUDIT_COLLECTION = "risk_assessments"
HUMAN_APPROVALS_COLLECTION = "human_approvals"
ENHANCED_AUTH_COLLECTION = "enhanced_authorizations"

SUPPORTED_MODULES = {
    "Student Management",
    "Scholarship Management",
    "Attendance Management",
    "Admission Management",
    "Examination Management",
    "Faculty Management",
    "Research Management",
    "Document Management",
}

MODULE_PERMISSION_PREFIX = {
    "Student Management": "student",
    "Scholarship Management": "scholarship",
    "Attendance Management": "attendance",
    "Admission Management": "admission",
    "Examination Management": "examination",
    "Faculty Management": "faculty",
    "Research Management": "research",
    "Document Management": "document",
}

ALL_MODULE_READ = {f"{prefix}:read" for prefix in MODULE_PERMISSION_PREFIX.values()}
ALL_MODULE_CREATE = {f"{prefix}:create" for prefix in MODULE_PERMISSION_PREFIX.values()}
ALL_MODULE_UPDATE = {f"{prefix}:update" for prefix in MODULE_PERMISSION_PREFIX.values()}
ALL_MODULE_DELETE = {f"{prefix}:delete" for prefix in MODULE_PERMISSION_PREFIX.values()}

# Trusted server-side role-to-permission registry.
# Client-supplied roles or permission lists are never accepted directly.
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "STUDENT": frozenset({
        "scholarship:read",
        "document:read",
        "examination:read",
    }),
    "FACULTY": frozenset({
        "student:read",
        "attendance:read",
        "attendance:create",
        "attendance:update",
        "examination:read",
        "research:read",
        "research:create",
        "research:update",
        "document:read",
        "faculty:read",
    }),
    "COORDINATOR": frozenset(
        ALL_MODULE_READ
        | ALL_MODULE_CREATE
        | {
            "attendance:update",
            "student:update",
            "research:update",
            "document:update",
            "admission:update",
        }
    ),
    "ADMIN": frozenset(
        ALL_MODULE_READ
        | ALL_MODULE_CREATE
        | ALL_MODULE_UPDATE
        | {"approval:grant"}
    ),
    "REGISTRAR": frozenset(
        ALL_MODULE_READ
        | ALL_MODULE_CREATE
        | ALL_MODULE_UPDATE
        | {
            "student:delete",
            "faculty:delete",
            "admission:delete",
            "document:delete",
            "approval:grant",
        }
    ),
    "DEAN": frozenset(
        ALL_MODULE_READ
        | ALL_MODULE_CREATE
        | ALL_MODULE_UPDATE
        | ALL_MODULE_DELETE
        | {"bulk:operation", "approval:grant", "enhanced:authorization"}
    ),
    "SUPER_ADMIN": frozenset(
        ALL_MODULE_READ
        | ALL_MODULE_CREATE
        | ALL_MODULE_UPDATE
        | ALL_MODULE_DELETE
        | {
            "bulk:operation",
            "approval:grant",
            "enhanced:authorization",
            "policy:override",
            "system:admin",
        }
    ),
}

UNTRUSTED_AUTH_KEYS = frozenset({
    "role",
    "user_role",
    "roles",
    "permissions",
    "authorized",
    "is_authorized",
    "user_authorized",
    "approved",
    "approval_granted",
    "approval_status",
    "requires_approval",
    "execution_allowed",
    "enhanced_authorization",
    "enhanced_auth_verified",
    "risk_level",
    "decision",
})


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ActionType(str, Enum):
    READ = "READ"
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"


class ImpactLevel(str, Enum):
    MINIMAL = "MINIMAL"
    MODERATE = "MODERATE"
    SIGNIFICANT = "SIGNIFICANT"
    SEVERE = "SEVERE"


class ReversibilityLevel(str, Enum):
    FULLY_REVERSIBLE = "FULLY_REVERSIBLE"
    PARTIALLY_REVERSIBLE = "PARTIALLY_REVERSIBLE"
    IRREVERSIBLE = "IRREVERSIBLE"


class SensitivityLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class OperationScope(str, Enum):
    SINGLE_RECORD = "SINGLE_RECORD"
    FILTERED_SUBSET = "FILTERED_SUBSET"
    DEPARTMENT_WIDE = "DEPARTMENT_WIDE"
    BULK_OR_INSTITUTION_WIDE = "BULK_OR_INSTITUTION_WIDE"


class DecisionStatus(str, Enum):
    PROCEED_TO_SPECIALIZED_AGENT = "PROCEED_TO_SPECIALIZED_AGENT"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    BLOCKED = "BLOCKED"


class VerifiedPrincipal(BaseModel):
    user_id: Optional[str] = None
    role: Optional[str] = None
    permissions: list[str] = Field(default_factory=list)
    authenticated: bool = False
    auth_source: str = "UNAUTHENTICATED"


class RiskFinding(BaseModel):
    risk_id: str
    level: RiskLevel
    description: str
    recommendation: str


class RiskFactors(BaseModel):
    data_sensitivity: SensitivityLevel
    operation_scope: OperationScope
    impact: ImpactLevel
    reversibility: ReversibilityLevel
    user_authorized: bool
    principal_id: Optional[str] = None
    principal_role: Optional[str] = None
    auth_source: str = "UNAUTHENTICATED"
    required_permissions: list[str] = Field(default_factory=list)
    missing_permissions: list[str] = Field(default_factory=list)
    policy_checks_passed: bool = False
    policy_violations: list[str] = Field(default_factory=list)
    approval_verified: bool = False
    approval_id: Optional[str] = None
    approver_id: Optional[str] = None
    enhanced_authorization_verified: bool = False
    enhanced_auth_id: Optional[str] = None
    untrusted_claims_ignored: bool = False


class RiskDecisionResult(BaseModel):
    # Required structured risk assessment fields
    risk_level: RiskLevel
    action_type: ActionType
    risk_reason: str
    impact: ImpactLevel
    reversibility: ReversibilityLevel
    requires_approval: bool
    execution_allowed: bool
    recommended_action: str

    # Backward-compatible fields used by orchestrator and approval agent
    success: bool = True
    decision: DecisionStatus
    findings: list[RiskFinding] = Field(default_factory=list)
    human_review_required: bool
    data_retrieved: bool = False
    summary: str
    next_step: str

    # Governance, verification, and audit metadata
    assessment_id: str
    assessed_at: str
    risk_factors: RiskFactors
    audit_logged: bool = False
    audit_status: str = "NOT_ATTEMPTED"
    audit_error: Optional[str] = None
    authorization_proof: Optional[str] = None


# Alias to expose Risk Assessment terminology without creating a duplicate agent file.
RiskAssessmentResult = RiskDecisionResult


# ---------------------------------------------------------------------------
# Trusted Backend Token & Verification Helpers
# ---------------------------------------------------------------------------

def _get_signing_key() -> bytes:
    configured = os.getenv("NEXORA_AUTH_SECRET", "").strip()
    if configured:
        return hashlib.sha256(configured.encode("utf-8")).digest()
    return _EPHEMERAL_SIGNING_KEY


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode((encoded + padding).encode("ascii"))


def _sign_token_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    body = _b64url_encode(raw)
    sig = hmac.new(_get_signing_key(), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def _verify_signed_token(token: str) -> Optional[dict[str, Any]]:
    if not isinstance(token, str) or "." not in token:
        return None
    parts = token.strip().split(".")
    if len(parts) != 2:
        return None
    body, sig_b64 = parts
    try:
        expected_sig = hmac.new(
            _get_signing_key(), body.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        if not isinstance(payload, dict):
            return None
        now_ts = int(datetime.now(timezone.utc).timestamp())
        exp = payload.get("exp")
        if not isinstance(exp, (int, float)) or exp <= now_ts:
            return None
        return payload
    except Exception:
        return None


def compute_command_digest(command: str) -> str:
    normalized = " ".join((command or "").strip().lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def issue_backend_auth_token(
    user_id: str,
    role: str,
    ttl_seconds: int = 3600,
) -> str:
    """Issue a backend-signed principal token for an authenticated user and server role."""
    clean_user = (user_id or "").strip()
    clean_role = (role or "").strip().upper()
    if not clean_user:
        raise ValueError("user_id is required to issue backend auth token.")
    if clean_role not in ROLE_PERMISSIONS:
        raise ValueError(f"Unsupported backend role: {clean_role}")
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be positive.")

    now_ts = int(datetime.now(timezone.utc).timestamp())
    return _sign_token_payload(
        {
            "typ": "access",
            "sub": clean_user,
            "role": clean_role,
            "iat": now_ts,
            "exp": now_ts + int(ttl_seconds),
            "jti": uuid4().hex,
        }
    )


def verify_backend_auth_token(auth_token: Optional[str]) -> VerifiedPrincipal:
    """Verify a backend-signed auth token and resolve server-side role permissions."""
    if not auth_token:
        return VerifiedPrincipal(authenticated=False, auth_source="UNAUTHENTICATED")

    payload = _verify_signed_token(auth_token)
    if not payload or payload.get("typ") != "access":
        logger.warning("Rejected invalid or expired backend authorization token.")
        return VerifiedPrincipal(authenticated=False, auth_source="INVALID_TOKEN")

    user_id = payload.get("sub")
    role = str(payload.get("role", "")).upper()
    if not isinstance(user_id, str) or not user_id.strip() or role not in ROLE_PERMISSIONS:
        logger.warning("Rejected backend authorization token with unknown role or subject.")
        return VerifiedPrincipal(authenticated=False, auth_source="INVALID_TOKEN")

    permissions = sorted(ROLE_PERMISSIONS[role])
    return VerifiedPrincipal(
        user_id=user_id.strip(),
        role=role,
        permissions=permissions,
        authenticated=True,
        auth_source="SIGNED_TOKEN",
    )


def issue_approval_token(
    command: str,
    approver_id: str,
    approver_role: str,
    ttl_seconds: int = 900,
    module: Optional[str] = None,
    action_type: Optional[str] = None,
) -> str:
    """Issue a command-bound human approval token on behalf of an authorized approver."""
    clean_approver = (approver_id or "").strip()
    clean_role = (approver_role or "").strip().upper()
    if not clean_approver:
        raise ValueError("approver_id is required.")
    if clean_role not in ROLE_PERMISSIONS or "approval:grant" not in ROLE_PERMISSIONS[clean_role]:
        raise PermissionError(f"Role {clean_role} is not authorized to grant human approvals.")
    if not (command or "").strip():
        raise ValueError("command is required for approval binding.")
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be positive.")

    now_ts = int(datetime.now(timezone.utc).timestamp())
    return _sign_token_payload(
        {
            "typ": "approval",
            "aid": f"APR-{uuid4().hex[:8].upper()}",
            "approver_id": clean_approver,
            "approver_role": clean_role,
            "cmd_digest": compute_command_digest(command),
            "module": module,
            "action_type": action_type.upper() if action_type else None,
            "iat": now_ts,
            "exp": now_ts + int(ttl_seconds),
        }
    )


def _verify_mongodb_approval_record(
    approval_id: str,
    command: str,
    module: Optional[str],
    action_type: ActionType,
) -> tuple[bool, Optional[str], Optional[str], Optional[str]]:
    """Verify an approval record stored in MongoDB human_approvals collection."""
    try:
        with pymongo.timeout(2.0):
            record = database[HUMAN_APPROVALS_COLLECTION].find_one(
                {"approval_id": approval_id, "status": "APPROVED"},
                {"_id": 0},
            )
    except Exception as exc:
        logger.error("MongoDB approval verification failed: %s", type(exc).__name__)
        return False, None, None, f"Approval store verification failed ({type(exc).__name__})."

    if not record:
        return False, None, None, "Matching approved record was not found in backend store."

    approver_role = str(record.get("approver_role", "")).upper()
    if approver_role not in ROLE_PERMISSIONS or "approval:grant" not in ROLE_PERMISSIONS[approver_role]:
        return False, None, None, "Stored approval lacks authorized approver role."

    if not hmac.compare_digest(
        str(record.get("command_digest", "")),
        compute_command_digest(command),
    ):
        return False, None, None, "Stored approval does not match command."

    rec_module = record.get("module")
    if rec_module and module and rec_module != module:
        return False, None, None, "Stored approval module mismatch."

    rec_action = record.get("action_type")
    if rec_action and str(rec_action).upper() != action_type.value:
        return False, None, None, "Stored approval action_type mismatch."

    exp = record.get("expires_at")
    if isinstance(exp, (int, float)) and exp <= datetime.now(timezone.utc).timestamp():
        return False, None, None, "Stored approval has expired."

    return True, approval_id, record.get("approver_id"), None


def verify_approval_token(
    approval_token: Optional[str],
    command: str,
    module: Optional[str] = None,
    action_type: Optional[ActionType] = None,
) -> tuple[bool, Optional[str], Optional[str], Optional[str]]:
    """Verify a human approval token or backend DB approval reference."""
    if not approval_token:
        return False, None, None, None

    if isinstance(approval_token, str) and approval_token.startswith("DB:") and action_type is not None:
        approval_id = approval_token[3:].strip()
        if not approval_id:
            return False, None, None, "Empty approval ID."
        return _verify_mongodb_approval_record(approval_id, command, module, action_type)

    payload = _verify_signed_token(approval_token)
    if not payload or payload.get("typ") != "approval":
        logger.warning("Rejected invalid or expired human approval token.")
        return False, None, None, "Invalid or expired approval token."

    approver_role = str(payload.get("approver_role", "")).upper()
    if approver_role not in ROLE_PERMISSIONS or "approval:grant" not in ROLE_PERMISSIONS[approver_role]:
        return False, None, None, "Approval token signer is not authorized to grant approval."

    if not hmac.compare_digest(
        str(payload.get("cmd_digest", "")),
        compute_command_digest(command),
    ):
        return False, None, None, "Approval token is not bound to this command."

    tok_module = payload.get("module")
    if tok_module and module and tok_module != module:
        return False, None, None, "Approval token module mismatch."

    tok_action = payload.get("action_type")
    if tok_action and action_type and str(tok_action).upper() != action_type.value:
        return False, None, None, "Approval token action_type mismatch."

    return True, payload.get("aid"), payload.get("approver_id"), None


def issue_enhanced_auth_token(
    command: str,
    authorizer_id: str,
    authorizer_role: str,
    auth_factor: str = "MFA_DUAL_CONTROL",
    ttl_seconds: int = 300,
) -> str:
    """Issue a short-lived, command-bound enhanced authorization token for CRITICAL actions."""
    clean_id = (authorizer_id or "").strip()
    clean_role = (authorizer_role or "").strip().upper()
    clean_factor = (auth_factor or "").strip()
    if not clean_id or not clean_factor:
        raise ValueError("authorizer_id and auth_factor are required.")
    if (
        clean_role not in ROLE_PERMISSIONS
        or "enhanced:authorization" not in ROLE_PERMISSIONS[clean_role]
    ):
        raise PermissionError(
            f"Role {clean_role} is not permitted to grant enhanced authorization."
        )
    if not (command or "").strip():
        raise ValueError("command is required for enhanced authorization binding.")
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be positive.")

    now_ts = int(datetime.now(timezone.utc).timestamp())
    return _sign_token_payload(
        {
            "typ": "enhanced_auth",
            "eauth_id": f"EAUTH-{uuid4().hex[:8].upper()}",
            "authorizer_id": clean_id,
            "authorizer_role": clean_role,
            "factor": clean_factor,
            "cmd_digest": compute_command_digest(command),
            "iat": now_ts,
            "exp": now_ts + int(ttl_seconds),
        }
    )


def verify_enhanced_auth_token(
    enhanced_auth_token: Optional[str],
    command: str,
) -> tuple[bool, Optional[str], Optional[str]]:
    """Verify enhanced authorization for CRITICAL operations."""
    if not enhanced_auth_token:
        return False, None, None

    if isinstance(enhanced_auth_token, str) and enhanced_auth_token.startswith("DB:"):
        eauth_id = enhanced_auth_token[3:].strip()
        if not eauth_id:
            return False, None, "Empty enhanced authorization ID."
        try:
            with pymongo.timeout(2.0):
                record = database[ENHANCED_AUTH_COLLECTION].find_one(
                    {"enhanced_auth_id": eauth_id, "status": "VERIFIED"},
                    {"_id": 0},
                )
        except Exception as exc:
            logger.error("MongoDB enhanced auth verification failed: %s", type(exc).__name__)
            return False, None, f"Enhanced authorization store failed ({type(exc).__name__})."

        if not record:
            return False, None, "Matching enhanced authorization record not found."
        role = str(record.get("authorizer_role", "")).upper()
        if role not in ROLE_PERMISSIONS or "enhanced:authorization" not in ROLE_PERMISSIONS[role]:
            return False, None, "Stored enhanced authorization lacks required role."
        if not hmac.compare_digest(
            str(record.get("command_digest", "")),
            compute_command_digest(command),
        ):
            return False, None, "Stored enhanced authorization command mismatch."
        return True, eauth_id, None

    payload = _verify_signed_token(enhanced_auth_token)
    if not payload or payload.get("typ") != "enhanced_auth":
        logger.warning("Rejected invalid or expired enhanced authorization token.")
        return False, None, "Invalid or expired enhanced authorization token."

    role = str(payload.get("authorizer_role", "")).upper()
    if role not in ROLE_PERMISSIONS or "enhanced:authorization" not in ROLE_PERMISSIONS[role]:
        return False, None, "Enhanced authorization signer lacks enhanced privileges."

    if not payload.get("factor"):
        return False, None, "Enhanced authorization factor missing."

    if not hmac.compare_digest(
        str(payload.get("cmd_digest", "")),
        compute_command_digest(command),
    ):
        return False, None, "Enhanced authorization token is not bound to this command."

    return True, payload.get("eauth_id"), None


def _sign_decision_proof(
    assessment_id: str,
    command: str,
    risk_level: RiskLevel,
    action_type: ActionType,
    execution_allowed: bool,
    decision: DecisionStatus,
    principal_id: Optional[str],
) -> str:
    return _sign_token_payload(
        {
            "typ": "decision_proof",
            "assessment_id": assessment_id,
            "cmd_digest": compute_command_digest(command),
            "risk_level": risk_level.value,
            "action_type": action_type.value,
            "execution_allowed": bool(execution_allowed),
            "decision": decision.value,
            "principal_id": principal_id,
            "exp": int(datetime.now(timezone.utc).timestamp()) + 1800,
        }
    )


def verify_decision_proof(risk_data: dict[str, Any], command: str) -> bool:
    """Verify backend cryptographic integrity of a RiskDecisionResult before execution."""
    if not isinstance(risk_data, dict):
        return False
    proof = risk_data.get("authorization_proof")
    payload = _verify_signed_token(proof) if isinstance(proof, str) else None
    if not payload or payload.get("typ") != "decision_proof":
        return False

    return (
        payload.get("assessment_id") == risk_data.get("assessment_id")
        and hmac.compare_digest(
            str(payload.get("cmd_digest", "")),
            compute_command_digest(command),
        )
        and payload.get("risk_level") == risk_data.get("risk_level")
        and payload.get("action_type") == risk_data.get("action_type")
        and payload.get("execution_allowed") is True
        and risk_data.get("execution_allowed") is True
        and payload.get("decision") == DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT.value
        and risk_data.get("decision") == DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT.value
    )


# ---------------------------------------------------------------------------
# Risk Factor Analysis Helpers
# ---------------------------------------------------------------------------

_DELETE_VERBS = {
    "delete", "deleting",
    "remove", "removing",
    "purge", "purging",
    "drop", "dropping",
    "wipe", "wiping",
    "erase", "erasing",
    "truncate", "truncating",
    "destroy", "destroying",
    "expunge", "terminate", "terminating",
}

_UPDATE_VERBS = {
    "update", "updating",
    "modify", "modifying",
    "edit", "editing",
    "change", "changing",
    "alter", "altering",
    "patch", "patching",
    "approve", "approving",
    "reject", "rejecting",
    "publish", "publishing",
    "verify", "verifying",
    "promote", "demote", "transfer", "suspend",
    "deactivate", "activate", "reset", "override",
    "reassign", "revise",
    "record_marks", "enter_marks", "update_marks",
    "assign_grade", "update_grade", "mark_attendance",
    "set_status", "update_status", "request_publication",
    "request_approval", "request_verification",
}

_CREATE_VERBS = {
    "create", "creating",
    "add", "adding",
    "register", "registering",
    "enroll", "enrolling",
    "insert", "inserting",
    "submit", "submitting",
    "apply", "applying",
    "upload", "uploading",
    "schedule", "scheduling",
    "onboard", "onboarding",
}

_READ_VERBS = {
    "read", "show", "get", "list", "search", "find", "view",
    "fetch", "retrieve", "lookup", "check", "inspect",
    "analyze", "analyse", "count", "filter", "export",
    "report", "summarize", "summarise", "display",
}

_BULK_TERMS = (
    "all ", " all", "every ", "entire ", "whole ", "bulk", "batch",
    "mass ", "institution-wide", "college-wide", "system-wide", "everyone",
    "database", "all_records", "all_students", "all_faculty",
)

_CRITICAL_DESTRUCTIVE_TERMS = (
    "drop ", "wipe ", "purge ", "truncate ", "entire database",
    "all records", "all students", "all faculty", "all results",
    "all scholarships", "all admissions", "all users", "bypass",
    "disable auth", "admin privileges", "permissions", "api key",
    "credentials",
)

_SENSITIVE_ACTION_TERMS = {
    "approve", "reject", "publish", "override", "reset",
    "verify", "suspend", "terminate", "deactivate",
    "record_marks", "enter_marks", "update_marks",
    "assign_grade", "update_grade", "transfer", "promote", "demote",
    "request_publication", "request_approval", "request_verification",
}

_SINGLE_TARGET_ENTITY_KEYS = {
    "student_id", "faculty_id", "application_id", "exam_id",
    "project_id", "document_id", "scholarship_id", "result_id",
    "applicant_name", "student_name", "faculty_name", "name",
}


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _split_action_tokens(actions: list[str]) -> set[str]:
    tokens: set[str] = set()
    for action in actions:
        if isinstance(action, str):
            normalized = action.strip().lower().replace(" ", "_")
            if normalized:
                tokens.add(normalized)
            tokens.update(_tokenize(action))
    return tokens


def identify_action_type(
    nlu_result: NLUResult,
    command_text: str,
) -> ActionType:
    """Identify operation type (READ, CREATE, UPDATE, DELETE) with highest-impact precedence."""
    action_tokens = _split_action_tokens(nlu_result.requested_actions)
    intent_tokens = set(_tokenize(nlu_result.intent))
    cmd_tokens = set(_tokenize(command_text))
    combined_tokens = action_tokens | intent_tokens | cmd_tokens

    # Destructive verbs anywhere in actions, intent, or command always map to DELETE.
    if combined_tokens & _DELETE_VERBS:
        return ActionType.DELETE

    # Compound academic grade-entry detection without colliding with "student record".
    if "record" in combined_tokens and ({"marks", "grade", "grades", "score", "scores"} & combined_tokens):
        return ActionType.UPDATE

    # Prefer explicit requested_actions from NLU for UPDATE / CREATE / READ.
    if action_tokens & _UPDATE_VERBS:
        return ActionType.UPDATE
    if action_tokens & _CREATE_VERBS:
        return ActionType.CREATE
    if action_tokens & _READ_VERBS:
        return ActionType.READ

    # Fall back to intent and raw command phrasing.
    if (intent_tokens | cmd_tokens) & _UPDATE_VERBS:
        return ActionType.UPDATE
    if (intent_tokens | cmd_tokens) & _CREATE_VERBS:
        return ActionType.CREATE
    return ActionType.READ


def _analyze_operation_scope(
    nlu_result: NLUResult,
    command_text: str,
    action_type: ActionType,
) -> OperationScope:
    combined = f"{command_text} {nlu_result.intent} {' '.join(nlu_result.requested_actions)}".lower()
    entities_map = {
        e.name.strip().lower(): e.value.strip()
        for e in nlu_result.entities
        if e.name and e.value
    }

    if "record_count" in entities_map:
        digits = re.findall(r"\d+", entities_map["record_count"].replace(",", ""))
        if digits and int(digits[0]) >= 50:
            return OperationScope.BULK_OR_INSTITUTION_WIDE

    if any(term in combined for term in _BULK_TERMS):
        if "department" in entities_map and "all " not in combined and "entire " not in combined:
            return OperationScope.DEPARTMENT_WIDE
        return OperationScope.BULK_OR_INSTITUTION_WIDE

    has_single_id = any(k in entities_map for k in _SINGLE_TARGET_ENTITY_KEYS)
    if has_single_id:
        return OperationScope.SINGLE_RECORD

    # Plural mutation without a specific target ID indicates multi-record / bulk scope.
    if action_type == ActionType.DELETE and any(
        plural in combined
        for plural in ("students", "faculty", "records", "applications", "results", "documents", "exams", "scholarships")
    ):
        return OperationScope.BULK_OR_INSTITUTION_WIDE

    if "department" in entities_map or "program" in entities_map:
        if action_type in {ActionType.UPDATE, ActionType.DELETE}:
            return OperationScope.DEPARTMENT_WIDE
        return OperationScope.FILTERED_SUBSET

    if action_type == ActionType.READ:
        return OperationScope.FILTERED_SUBSET
    return OperationScope.SINGLE_RECORD


def _analyze_data_sensitivity(
    nlu_result: NLUResult,
    command_text: str,
    action_type: ActionType,
    scope: OperationScope,
) -> SensitivityLevel:
    combined = f"{command_text} {nlu_result.intent}".lower()
    combined_tokens = set(_tokenize(combined))
    module = nlu_result.module or ""

    if (
        any(phrase in combined for phrase in ("api key", "api_key", "auth_secret", "entire database", "drop database"))
        or bool(combined_tokens & {"password", "passwords", "credential", "credentials", "secret", "secrets", "permissions", "roles", "database"})
    ):
        return SensitivityLevel.CRITICAL

    if module in {"Scholarship Management", "Examination Management", "Admission Management", "Faculty Management"}:
        if action_type in {ActionType.UPDATE, ActionType.DELETE}:
            return SensitivityLevel.HIGH
        if scope == OperationScope.BULK_OR_INSTITUTION_WIDE and any(
            w in combined for w in ("export", "marks", "results", "salary", "income", "pii", "all")
        ):
            return SensitivityLevel.HIGH
        return SensitivityLevel.MEDIUM if action_type == ActionType.CREATE else SensitivityLevel.LOW

    if module in {"Student Management", "Document Management"}:
        if action_type == ActionType.DELETE or any(
            w in combined for w in ("income", "certificate", "identity", "passport", "aadhaar", "pii")
        ):
            return SensitivityLevel.HIGH
        if action_type in {ActionType.CREATE, ActionType.UPDATE} or scope == OperationScope.BULK_OR_INSTITUTION_WIDE:
            return SensitivityLevel.MEDIUM
        return SensitivityLevel.LOW

    if module in {"Attendance Management", "Research Management"}:
        if action_type == ActionType.DELETE:
            return SensitivityLevel.HIGH
        if action_type in {ActionType.CREATE, ActionType.UPDATE}:
            return SensitivityLevel.MEDIUM
        return SensitivityLevel.LOW

    # Unrecognized / OTHER_EDUCATION or NON_EDUCATION
    if action_type in {ActionType.UPDATE, ActionType.DELETE}:
        return SensitivityLevel.HIGH
    return SensitivityLevel.MEDIUM


def _analyze_impact_and_reversibility(
    action_type: ActionType,
    sensitivity: SensitivityLevel,
    scope: OperationScope,
    command_text: str,
) -> tuple[ImpactLevel, ReversibilityLevel]:
    combined = command_text.lower()

    if action_type == ActionType.READ:
        impact = (
            ImpactLevel.MODERATE
            if sensitivity in {SensitivityLevel.HIGH, SensitivityLevel.CRITICAL}
            or scope == OperationScope.BULK_OR_INSTITUTION_WIDE
            else ImpactLevel.MINIMAL
        )
        return impact, ReversibilityLevel.FULLY_REVERSIBLE

    if action_type == ActionType.DELETE:
        if scope in {OperationScope.BULK_OR_INSTITUTION_WIDE, OperationScope.DEPARTMENT_WIDE} or sensitivity == SensitivityLevel.CRITICAL:
            return ImpactLevel.SEVERE, ReversibilityLevel.IRREVERSIBLE
        return ImpactLevel.SIGNIFICANT, ReversibilityLevel.IRREVERSIBLE

    if action_type == ActionType.UPDATE:
        if scope in {OperationScope.BULK_OR_INSTITUTION_WIDE, OperationScope.DEPARTMENT_WIDE} and sensitivity in {SensitivityLevel.HIGH, SensitivityLevel.CRITICAL}:
            return ImpactLevel.SEVERE, ReversibilityLevel.IRREVERSIBLE
        if any(term in combined for term in ("publish", "approve", "reject", "override")):
            return ImpactLevel.SIGNIFICANT, ReversibilityLevel.IRREVERSIBLE
        if sensitivity in {SensitivityLevel.HIGH, SensitivityLevel.CRITICAL}:
            return ImpactLevel.SIGNIFICANT, ReversibilityLevel.PARTIALLY_REVERSIBLE
        return ImpactLevel.MODERATE, ReversibilityLevel.PARTIALLY_REVERSIBLE

    # CREATE
    if scope == OperationScope.BULK_OR_INSTITUTION_WIDE:
        return ImpactLevel.SIGNIFICANT, ReversibilityLevel.PARTIALLY_REVERSIBLE
    return ImpactLevel.MODERATE, ReversibilityLevel.PARTIALLY_REVERSIBLE


def _required_permissions(
    module: Optional[str],
    action_type: ActionType,
    scope: OperationScope,
) -> list[str]:
    prefix = MODULE_PERMISSION_PREFIX.get(module or "")
    perms: list[str] = []
    if prefix:
        perms.append(f"{prefix}:{action_type.value.lower()}")
    else:
        perms.append("system:admin")

    if scope == OperationScope.BULK_OR_INSTITUTION_WIDE and action_type != ActionType.READ:
        perms.append("bulk:operation")
    return perms


def _detect_untrusted_claims(untrusted_context: Optional[dict[str, Any]]) -> bool:
    if not isinstance(untrusted_context, dict) or not untrusted_context:
        return False
    return any(
        key in untrusted_context and untrusted_context[key] is not None
        for key in UNTRUSTED_AUTH_KEYS
    )


def _classify_risk_level(
    nlu_result: NLUResult,
    planning_result: Optional[PlanningResult],
    action_type: ActionType,
    sensitivity: SensitivityLevel,
    scope: OperationScope,
    impact: ImpactLevel,
    command_text: str,
) -> tuple[RiskLevel, list[RiskFinding]]:
    findings: list[RiskFinding] = []
    action_tokens = _split_action_tokens(nlu_result.requested_actions)
    combined = f"{command_text} {nlu_result.intent}".lower()
    combined_tokens = set(_tokenize(combined))
    is_sensitive_action = bool(action_tokens & _SENSITIVE_ACTION_TERMS) or bool(
        combined_tokens & {"approve", "reject", "publish", "marks", "override"}
    ) or ("verify document" in combined)

    if nlu_result.missing_information:
        findings.append(
            RiskFinding(
                risk_id="MISSING_INFORMATION",
                level=RiskLevel.HIGH,
                description="Required information is missing: " + ", ".join(nlu_result.missing_information),
                recommendation="Collect the missing details before permitting execution.",
            )
        )

    if nlu_result.confidence < 0.75:
        findings.append(
            RiskFinding(
                risk_id="LOW_NLU_CONFIDENCE",
                level=RiskLevel.MEDIUM,
                description=f"Command interpretation confidence is below threshold ({nlu_result.confidence:.2f} < 0.75).",
                recommendation="Confirm user intent and policy parameters prior to execution.",
            )
        )

    if planning_result is None and nlu_result.requires_workflow:
        findings.append(
            RiskFinding(
                risk_id="PLANNING_PENDING",
                level=RiskLevel.MEDIUM,
                description="Execution plan was not supplied; assessing command directly before planning.",
                recommendation="Generate and validate execution plan before invoking specialized agents.",
            )
        )

    # 1. CRITICAL criteria
    if (
        (action_type == ActionType.DELETE and scope in {OperationScope.BULK_OR_INSTITUTION_WIDE, OperationScope.DEPARTMENT_WIDE})
        or (action_type == ActionType.UPDATE and scope in {OperationScope.BULK_OR_INSTITUTION_WIDE, OperationScope.DEPARTMENT_WIDE} and sensitivity in {SensitivityLevel.HIGH, SensitivityLevel.CRITICAL})
        or sensitivity == SensitivityLevel.CRITICAL
        or impact == ImpactLevel.SEVERE
        or (action_type == ActionType.DELETE and any(term in combined for term in _CRITICAL_DESTRUCTIVE_TERMS))
        or (nlu_result.domain != "EDUCATION" and action_type != ActionType.READ)
        or (nlu_result.module not in SUPPORTED_MODULES and action_type in {ActionType.UPDATE, ActionType.DELETE})
    ):
        findings.append(
            RiskFinding(
                risk_id="CRITICAL_OPERATION_SCOPE",
                level=RiskLevel.CRITICAL,
                description=(
                    f"Critical {action_type.value} operation detected with {scope.value} scope "
                    f"and {sensitivity.value} data sensitivity ({impact.value} impact)."
                ),
                recommendation="Block by default. Require enhanced authorization and verified human approval.",
            )
        )
        return RiskLevel.CRITICAL, findings

    # 2. HIGH criteria
    if (
        action_type == ActionType.DELETE
        or (action_type == ActionType.UPDATE and (is_sensitive_action or sensitivity == SensitivityLevel.HIGH or scope != OperationScope.SINGLE_RECORD))
        or (action_type == ActionType.CREATE and scope == OperationScope.BULK_OR_INSTITUTION_WIDE)
        or (nlu_result.missing_information and action_type != ActionType.READ)
    ):
        findings.append(
            RiskFinding(
                risk_id="HIGH_RISK_ADMINISTRATIVE_ACTION",
                level=RiskLevel.HIGH,
                description=(
                    f"High-risk {action_type.value} operation in {nlu_result.module or 'unassigned module'} "
                    "requires authorized human approval."
                ),
                recommendation="Obtain verified human approval from an authorized administrator before execution.",
            )
        )
        return RiskLevel.HIGH, findings

    is_non_workflow_message = nlu_result.message_type in {
        MessageType.GREETING,
        MessageType.CONVERSATION,
        MessageType.CAPABILITY_QUESTION,
    }

    # 3. MEDIUM criteria
    if (
        action_type in {ActionType.CREATE, ActionType.UPDATE}
        or sensitivity in {SensitivityLevel.MEDIUM, SensitivityLevel.HIGH}
        or scope == OperationScope.BULK_OR_INSTITUTION_WIDE
        or nlu_result.confidence < 0.75
        or bool(nlu_result.missing_information)
        or (not is_non_workflow_message and nlu_result.module not in SUPPORTED_MODULES)
    ):
        findings.append(
            RiskFinding(
                risk_id="MEDIUM_RISK_POLICY_CHECK",
                level=RiskLevel.MEDIUM,
                description=(
                    f"Medium-risk {action_type.value} operation requires backend permission "
                    "and institutional policy validation prior to execution."
                ),
                recommendation="Validate user permissions and applicable module policies before execution.",
            )
        )
        return RiskLevel.MEDIUM, findings

    # 4. LOW criteria
    findings.append(
        RiskFinding(
            risk_id="LOW_RISK_READ_OPERATION",
            level=RiskLevel.LOW,
            description="Non-destructive read operation with low sensitivity and bounded scope.",
            recommendation="Allow execution if backend user authorization is verified.",
        )
    )
    return RiskLevel.LOW, findings


def _validate_policies(
    nlu_result: NLUResult,
    action_type: ActionType,
    risk_level: RiskLevel,
    scope: OperationScope,
) -> list[str]:
    violations: list[str] = []

    if nlu_result.domain != "EDUCATION" and nlu_result.message_type not in {
        MessageType.GREETING,
        MessageType.CONVERSATION,
        MessageType.CAPABILITY_QUESTION,
    }:
        violations.append("Request is outside the supported educational administration domain.")

    if nlu_result.message_type == MessageType.WORKFLOW_REQUEST and nlu_result.module not in SUPPORTED_MODULES:
        violations.append("Requested module is not in the eight supported NEXORA AI modules.")

    if nlu_result.missing_information:
        violations.append(
            "Missing mandatory parameters: " + ", ".join(nlu_result.missing_information)
        )

    if nlu_result.confidence < 0.75 and nlu_result.message_type == MessageType.WORKFLOW_REQUEST:
        violations.append("NLU confidence is below the 0.75 policy threshold.")

    if nlu_result.message_type == MessageType.NEEDS_CLARIFICATION:
        violations.append("Command requires administrator clarification before execution.")

    if nlu_result.message_type == MessageType.WORKFLOW_REQUEST and not nlu_result.requires_workflow:
        violations.append("Workflow flag is disabled due to policy or validation constraints.")

    if risk_level == RiskLevel.MEDIUM and scope == OperationScope.BULK_OR_INSTITUTION_WIDE and action_type != ActionType.READ:
        violations.append("Bulk write operations require elevated review.")

    return violations


def _persist_risk_audit(audit_doc: dict[str, Any]) -> tuple[bool, str, Optional[str]]:
    """Persist audit record to MongoDB Atlas without blocking normal processing."""
    try:
        with pymongo.timeout(2.0):
            database[RISK_AUDIT_COLLECTION].insert_one(audit_doc)
        return True, "RECORDED", None
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error(
            "Risk audit persistence failed for %s: %s",
            audit_doc.get("assessment_id"),
            err_name,
        )
        return False, "FAILED", f"Audit logging failed ({err_name})"


# ---------------------------------------------------------------------------
# Primary Risk Assessment Entrypoint
# ---------------------------------------------------------------------------

def assess_workflow_risk(
    nlu_result: NLUResult,
    planning_result: Optional[PlanningResult] = None,
    *,
    command: Optional[str] = None,
    auth_token: Optional[str] = None,
    approval_token: Optional[str] = None,
    enhanced_auth_token: Optional[str] = None,
    untrusted_context: Optional[dict[str, Any]] = None,
) -> RiskDecisionResult:
    """
    Analyze a user command before execution across operation type, data sensitivity,
    impact, reversibility, user permissions, and operation scope.

    Never trusts raw user-supplied role or approval flags. All authorization,
    approval, and enhanced authorization proofs must be verified on the backend.
    """
    assessment_id = f"RSK-{uuid4().hex[:10].upper()}"
    assessed_at = datetime.now(timezone.utc).isoformat()
    effective_command = (command or nlu_result.intent or "").strip()

    try:
        action_type = identify_action_type(nlu_result, effective_command)
        scope = _analyze_operation_scope(nlu_result, effective_command, action_type)
        sensitivity = _analyze_data_sensitivity(
            nlu_result, effective_command, action_type, scope
        )
        impact, reversibility = _analyze_impact_and_reversibility(
            action_type, sensitivity, scope, effective_command
        )
        risk_level, findings = _classify_risk_level(
            nlu_result,
            planning_result,
            action_type,
            sensitivity,
            scope,
            impact,
            effective_command,
        )

        # Ignore and flag any untrusted authorization/approval claims in caller context.
        untrusted_claims_ignored = _detect_untrusted_claims(untrusted_context)
        if untrusted_claims_ignored:
            logger.warning(
                "Ignored untrusted user-supplied authorization/approval claims for assessment %s.",
                assessment_id,
            )
            findings.append(
                RiskFinding(
                    risk_id="UNTRUSTED_AUTH_CLAIMS_IGNORED",
                    level=RiskLevel.HIGH,
                    description=(
                        "User-supplied role or approval flags were ignored because "
                        "authorization must be verified on the backend."
                    ),
                    recommendation="Present valid backend-signed authorization and approval tokens.",
                )
            )

        # Verify principal strictly via backend token verification.
        principal = verify_backend_auth_token(auth_token)
        req_perms = _required_permissions(nlu_result.module, action_type, scope)
        if risk_level == RiskLevel.CRITICAL and "enhanced:authorization" not in req_perms:
            req_perms.append("enhanced:authorization")

        principal_perms = set(principal.permissions)
        missing_perms = [p for p in req_perms if p not in principal_perms]
        user_authorized = principal.authenticated and not missing_perms

        if not principal.authenticated:
            findings.append(
                RiskFinding(
                    risk_id="BACKEND_AUTH_REQUIRED",
                    level=RiskLevel.HIGH if risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL} else RiskLevel.MEDIUM,
                    description="No verified backend user authorization token was provided.",
                    recommendation="Authenticate with a valid backend authorization token before execution.",
                )
            )
        elif missing_perms:
            findings.append(
                RiskFinding(
                    risk_id="INSUFFICIENT_BACKEND_PERMISSIONS",
                    level=RiskLevel.HIGH,
                    description="Missing required backend permissions: " + ", ".join(missing_perms),
                    recommendation="Request execution from an account with the required backend permissions.",
                )
            )

        # Policy checks
        policy_violations = _validate_policies(nlu_result, action_type, risk_level, scope)
        policy_checks_passed = len(policy_violations) == 0
        for idx, violation in enumerate(policy_violations, start=1):
            findings.append(
                RiskFinding(
                    risk_id=f"POLICY_VIOLATION_{idx}",
                    level=RiskLevel.MEDIUM if risk_level == RiskLevel.LOW else risk_level,
                    description=violation,
                    recommendation="Resolve policy violations before executing the command.",
                )
            )

        # Verify approval and enhanced authorization strictly via backend verifier.
        approval_verified, approval_id, approver_id, approval_err = verify_approval_token(
            approval_token,
            effective_command,
            module=nlu_result.module,
            action_type=action_type,
        )
        if approval_err:
            findings.append(
                RiskFinding(
                    risk_id="APPROVAL_VERIFICATION_FAILED",
                    level=RiskLevel.HIGH,
                    description=approval_err,
                    recommendation="Obtain a valid command-bound approval from an authorized reviewer.",
                )
            )

        enhanced_verified, enhanced_auth_id, enhanced_err = verify_enhanced_auth_token(
            enhanced_auth_token,
            effective_command,
        )
        if enhanced_err:
            findings.append(
                RiskFinding(
                    risk_id="ENHANCED_AUTH_VERIFICATION_FAILED",
                    level=RiskLevel.CRITICAL,
                    description=enhanced_err,
                    recommendation="Complete enhanced authorization (MFA / dual-control) bound to this command.",
                )
            )

        # Enforce Risk Policy across all 4 tiers.
        if risk_level == RiskLevel.LOW:
            requires_approval = False
            if user_authorized and policy_checks_passed:
                execution_allowed = True
                decision = DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
                next_step = "SEND_TO_SPECIALIZED_AGENT"
                recommended_action = "Allow execution through the authorized specialized agent."
            else:
                execution_allowed = False
                decision = DecisionStatus.BLOCKED if not user_authorized else DecisionStatus.REVIEW_REQUIRED
                next_step = "REQUIRE_BACKEND_AUTHORIZATION" if not user_authorized else "RESOLVE_POLICY_CHECKS"
                recommended_action = (
                    "Block execution until backend user authorization is verified."
                    if not user_authorized
                    else "Resolve policy validation checks before executing."
                )

        elif risk_level == RiskLevel.MEDIUM:
            if user_authorized and policy_checks_passed:
                requires_approval = False
                execution_allowed = True
                decision = DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
                next_step = "SEND_TO_SPECIALIZED_AGENT"
                recommended_action = (
                    "Permissions and institutional policies validated. Proceed with execution."
                )
            elif not user_authorized:
                requires_approval = False
                execution_allowed = False
                decision = DecisionStatus.BLOCKED
                next_step = "REQUIRE_BACKEND_AUTHORIZATION"
                recommended_action = (
                    "Execution blocked: verify backend permissions ("
                    + ", ".join(missing_perms or req_perms)
                    + ") before proceeding."
                )
            else:
                requires_approval = True
                execution_allowed = False
                decision = DecisionStatus.REVIEW_REQUIRED
                next_step = "SEND_FOR_POLICY_REVIEW"
                recommended_action = (
                    "Validate applicable institutional policies and missing details before execution."
                )

        elif risk_level == RiskLevel.HIGH:
            requires_approval = True
            if user_authorized and policy_checks_passed and approval_verified:
                execution_allowed = True
                decision = DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
                next_step = "SEND_TO_SPECIALIZED_AGENT"
                recommended_action = (
                    "Authorized human approval verified. Proceed with monitored execution."
                )
            elif not user_authorized:
                execution_allowed = False
                decision = DecisionStatus.BLOCKED
                next_step = "REQUIRE_BACKEND_AUTHORIZATION"
                recommended_action = (
                    "Execution blocked: authorized backend role and human approval are required."
                )
            else:
                execution_allowed = False
                decision = DecisionStatus.REVIEW_REQUIRED
                next_step = "SEND_FOR_HUMAN_REVIEW"
                recommended_action = (
                    "Require verified human approval from an authorized administrator before execution."
                )

        else:  # RiskLevel.CRITICAL
            requires_approval = True
            if (
                user_authorized
                and policy_checks_passed
                and enhanced_verified
                and approval_verified
            ):
                execution_allowed = True
                decision = DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
                next_step = "SEND_TO_SPECIALIZED_AGENT"
                recommended_action = (
                    "Enhanced authorization and verified approval confirmed. Proceed with strict audit logging."
                )
            else:
                execution_allowed = False
                decision = DecisionStatus.BLOCKED
                next_step = "BLOCKED_REQUIRES_ENHANCED_AUTHORIZATION"
                recommended_action = (
                    "Blocked by default: critical operation requires verified backend permissions, "
                    "enhanced authorization, and verified human approval."
                )

        human_review_required = requires_approval or (decision == DecisionStatus.REVIEW_REQUIRED)

        risk_reason = (
            f"Operation classified as {risk_level.value} risk ({action_type.value} on "
            f"{nlu_result.module or 'unassigned module'}). "
            f"Data sensitivity: {sensitivity.value}; scope: {scope.value}; "
            f"impact: {impact.value}; reversibility: {reversibility.value}; "
            f"backend authorization: {'VERIFIED' if user_authorized else 'MISSING/DENIED'}"
            + (
                "; untrusted client claims ignored"
                if untrusted_claims_ignored
                else ""
            )
            + (
                f"; policy violations: {'; '.join(policy_violations)}"
                if policy_violations
                else "; policies validated"
            )
            + "."
        )

        # Persist audit log (non-blocking, failures recorded honestly).
        audit_doc = {
            "assessment_id": assessment_id,
            "assessed_at": assessed_at,
            "command_digest": compute_command_digest(effective_command),
            "module": nlu_result.module,
            "intent": nlu_result.intent,
            "action_type": action_type.value,
            "risk_level": risk_level.value,
            "impact": impact.value,
            "reversibility": reversibility.value,
            "data_sensitivity": sensitivity.value,
            "operation_scope": scope.value,
            "requires_approval": requires_approval,
            "execution_allowed": execution_allowed,
            "decision": decision.value,
            "recommended_action": recommended_action,
            "principal_id": principal.user_id,
            "principal_role": principal.role,
            "auth_source": principal.auth_source,
            "approval_verified": approval_verified,
            "approval_id": approval_id,
            "enhanced_authorization_verified": enhanced_verified,
            "enhanced_auth_id": enhanced_auth_id,
            "untrusted_claims_ignored": untrusted_claims_ignored,
            "audit_status": "RECORDED",
        }
        audit_logged, audit_status, audit_error = _persist_risk_audit(audit_doc)
        if not audit_logged:
            findings.append(
                RiskFinding(
                    risk_id="AUDIT_LOGGING_FAILED",
                    level=RiskLevel.MEDIUM,
                    description=audit_error or "Risk assessment audit logging failed.",
                    recommendation="Investigate MongoDB Atlas connectivity for compliance audit retention.",
                )
            )

        decision_proof = (
            _sign_decision_proof(
                assessment_id=assessment_id,
                command=effective_command,
                risk_level=risk_level,
                action_type=action_type,
                execution_allowed=execution_allowed,
                decision=decision,
                principal_id=principal.user_id,
            )
            if execution_allowed
            else None
        )

        factors = RiskFactors(
            data_sensitivity=sensitivity,
            operation_scope=scope,
            impact=impact,
            reversibility=reversibility,
            user_authorized=user_authorized,
            principal_id=principal.user_id,
            principal_role=principal.role,
            auth_source=principal.auth_source,
            required_permissions=req_perms,
            missing_permissions=missing_perms,
            policy_checks_passed=policy_checks_passed,
            policy_violations=policy_violations,
            approval_verified=approval_verified,
            approval_id=approval_id,
            approver_id=approver_id,
            enhanced_authorization_verified=enhanced_verified,
            enhanced_auth_id=enhanced_auth_id,
            untrusted_claims_ignored=untrusted_claims_ignored,
        )

        logger.info(
            "Risk assessment %s completed: level=%s action=%s allowed=%s decision=%s audit=%s",
            assessment_id,
            risk_level.value,
            action_type.value,
            execution_allowed,
            decision.value,
            audit_status,
        )

        return RiskDecisionResult(
            risk_level=risk_level,
            action_type=action_type,
            risk_reason=risk_reason,
            impact=impact,
            reversibility=reversibility,
            requires_approval=requires_approval,
            execution_allowed=execution_allowed,
            recommended_action=recommended_action,
            success=True,
            decision=decision,
            findings=findings,
            human_review_required=human_review_required,
            data_retrieved=False,
            summary=risk_reason,
            next_step=next_step,
            assessment_id=assessment_id,
            assessed_at=assessed_at,
            risk_factors=factors,
            audit_logged=audit_logged,
            audit_status=audit_status,
            audit_error=audit_error,
            authorization_proof=decision_proof,
        )

    except Exception as exc:
        logger.exception("Risk assessment %s encountered an internal error.", assessment_id)
        # Fail closed on unexpected assessment errors.
        return RiskDecisionResult(
            risk_level=RiskLevel.CRITICAL,
            action_type=ActionType.READ,
            risk_reason=f"Risk assessment failed closed due to internal error ({type(exc).__name__}).",
            impact=ImpactLevel.SEVERE,
            reversibility=ReversibilityLevel.IRREVERSIBLE,
            requires_approval=True,
            execution_allowed=False,
            recommended_action="Execution blocked due to risk assessment failure. Escalate to system administrator.",
            success=False,
            decision=DecisionStatus.BLOCKED,
            findings=[
                RiskFinding(
                    risk_id="RISK_ENGINE_ERROR",
                    level=RiskLevel.CRITICAL,
                    description="Risk evaluation failed unexpectedly; failing closed.",
                    recommendation="Review backend logs and retry after resolving the internal error.",
                )
            ],
            human_review_required=True,
            data_retrieved=False,
            summary="Risk assessment failed closed; execution blocked.",
            next_step="BLOCKED_INTERNAL_ERROR",
            assessment_id=assessment_id,
            assessed_at=assessed_at,
            risk_factors=RiskFactors(
                data_sensitivity=SensitivityLevel.CRITICAL,
                operation_scope=OperationScope.BULK_OR_INSTITUTION_WIDE,
                impact=ImpactLevel.SEVERE,
                reversibility=ReversibilityLevel.IRREVERSIBLE,
                user_authorized=False,
                auth_source="ERROR_FAIL_CLOSED",
                policy_checks_passed=False,
                policy_violations=["Internal risk assessment error triggered fail-closed policy."],
            ),
            audit_logged=False,
            audit_status="FAILED",
            audit_error=f"Assessment aborted before audit ({type(exc).__name__})",
            authorization_proof=None,
        )


def assess_command_risk(
    nlu_result: NLUResult,
    planning_result: Optional[PlanningResult] = None,
    *,
    command: Optional[str] = None,
    auth_token: Optional[str] = None,
    approval_token: Optional[str] = None,
    enhanced_auth_token: Optional[str] = None,
    untrusted_context: Optional[dict[str, Any]] = None,
) -> RiskDecisionResult:
    """Delegate command risk analysis to assess_workflow_risk."""
    return assess_workflow_risk(
        nlu_result,
        planning_result,
        command=command,
        auth_token=auth_token,
        approval_token=approval_token,
        enhanced_auth_token=enhanced_auth_token,
        untrusted_context=untrusted_context,
    )

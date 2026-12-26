from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import pymongo
from pydantic import BaseModel, Field

from app.agents.decision_agent import (
    DecisionAgentResult,
    FinalDecision,
    verify_decision_approval_proof,
    verify_decision_result_proof,
)
from app.agents.nlu_agent import NLUResult
from app.agents.risk_decision_agent import (
    ActionType,
    DecisionStatus,
    ROLE_PERMISSIONS,
    RiskDecisionResult,
    RiskLevel,
    SensitivityLevel,
    compute_command_digest,
    issue_approval_token,
    verify_backend_auth_token,
)
from app.database import database

logger = logging.getLogger(__name__)
if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO)

APPROVAL_REQUESTS_COLLECTION = "approval_requests"
APPROVAL_HISTORY_COLLECTION = "approval_history"

# Ephemeral fallback signing key when NEXORA_APPROVAL_SECRET / NEXORA_AUTH_SECRET
# are not configured. Never logged or exposed.
_APPROVAL_EPHEMERAL_KEY: bytes = secrets.token_bytes(32)

# Actions that require administrator approval when policy applies.
SENSITIVE_ACTIONS = {
    "delete",
    "remove",
    "update",
    "modify",
    "approve",
    "reject",
    "submit",
    "publish",
    "enroll",
    "register",
    "change",
    "transfer",
}


class ApprovalStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    REQUEST_CHANGES = "REQUEST_CHANGES"
    EXPIRED = "EXPIRED"


class ApprovalDecisionAction(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    REQUEST_CHANGES = "REQUEST_CHANGES"


class ApprovalPolicyConfig(BaseModel):
    """Server-side configurable approval rules (never accepted from client payloads)."""

    ttl_seconds: int = Field(default=900, gt=0)
    low_requires_approval: bool = False
    medium_requires_approval: bool = False
    high_requires_approval: bool = True
    critical_requires_approval: bool = True
    sensitive_modules: frozenset[str] = frozenset()
    sensitive_data_levels: frozenset[str] = frozenset(
        {SensitivityLevel.HIGH.value, SensitivityLevel.CRITICAL.value}
    )
    approver_roles_by_risk: dict[str, list[str]] = Field(
        default_factory=lambda: {
            RiskLevel.LOW.value: ["ADMIN", "REGISTRAR", "DEAN", "SUPER_ADMIN"],
            RiskLevel.MEDIUM.value: ["ADMIN", "REGISTRAR", "DEAN", "SUPER_ADMIN"],
            RiskLevel.HIGH.value: ["ADMIN", "REGISTRAR", "DEAN", "SUPER_ADMIN"],
            RiskLevel.CRITICAL.value: ["DEAN", "SUPER_ADMIN"],
        }
    )
    default_assigned_role_by_risk: dict[str, str] = Field(
        default_factory=lambda: {
            RiskLevel.LOW.value: "ADMIN",
            RiskLevel.MEDIUM.value: "ADMIN",
            RiskLevel.HIGH.value: "REGISTRAR",
            RiskLevel.CRITICAL.value: "DEAN",
        }
    )
    require_distinct_approver: bool = True


def _parse_bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes"}


def _parse_csv_set_env(name: str, default: frozenset[str]) -> frozenset[str]:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return frozenset(item.strip() for item in raw.split(",") if item.strip())


def get_configured_approval_policy(
    policy_override: Optional[ApprovalPolicyConfig] = None,
) -> ApprovalPolicyConfig:
    """Resolve server-side approval policy from explicit override or environment."""
    if policy_override is not None:
        return policy_override

    raw_ttl = os.getenv("NEXORA_APPROVAL_TTL_SECONDS", "900").strip()
    try:
        ttl_seconds = max(1, int(raw_ttl))
    except ValueError:
        ttl_seconds = 900

    default_roles = {
        RiskLevel.LOW.value: os.getenv("NEXORA_DEFAULT_APPROVER_LOW", "ADMIN").strip().upper() or "ADMIN",
        RiskLevel.MEDIUM.value: os.getenv("NEXORA_DEFAULT_APPROVER_MEDIUM", "ADMIN").strip().upper() or "ADMIN",
        RiskLevel.HIGH.value: os.getenv("NEXORA_DEFAULT_APPROVER_HIGH", "REGISTRAR").strip().upper() or "REGISTRAR",
        RiskLevel.CRITICAL.value: os.getenv("NEXORA_DEFAULT_APPROVER_CRITICAL", "DEAN").strip().upper() or "DEAN",
    }
    for risk_key, role_val in default_roles.items():
        if role_val not in ROLE_PERMISSIONS or "approval:grant" not in ROLE_PERMISSIONS[role_val]:
            default_roles[risk_key] = "DEAN" if risk_key == RiskLevel.CRITICAL.value else "REGISTRAR"

    return ApprovalPolicyConfig(
        ttl_seconds=ttl_seconds,
        low_requires_approval=_parse_bool_env("NEXORA_APPROVAL_LOW_REQUIRED", False),
        medium_requires_approval=_parse_bool_env("NEXORA_APPROVAL_MEDIUM_REQUIRED", False),
        high_requires_approval=_parse_bool_env("NEXORA_APPROVAL_HIGH_REQUIRED", True),
        critical_requires_approval=_parse_bool_env("NEXORA_APPROVAL_CRITICAL_REQUIRED", True),
        sensitive_modules=_parse_csv_set_env("NEXORA_APPROVAL_SENSITIVE_MODULES", frozenset()),
        sensitive_data_levels=_parse_csv_set_env(
            "NEXORA_APPROVAL_SENSITIVE_LEVELS",
            frozenset({SensitivityLevel.HIGH.value, SensitivityLevel.CRITICAL.value}),
        ),
        default_assigned_role_by_risk=default_roles,
    )


class ApprovalRequest(BaseModel):
    approval_id: str
    command_id: str
    user_id: Optional[str] = None
    requested_action: str
    module: Optional[str] = None
    risk_level: str
    data_sensitivity: str
    reason_for_approval: str
    requested_at: str
    assigned_approver: Optional[str] = None
    status: ApprovalStatus
    decision: Optional[ApprovalDecisionAction] = None
    comments: Optional[str] = None
    decided_at: Optional[str] = None
    expiry_time: str

    # Server-side binding and anti-replay metadata
    command_digest: str
    action_type: str
    user_role: Optional[str] = None
    decision_id: Optional[str] = None
    decision_proof_digest: Optional[str] = None
    decided_by: Optional[str] = None
    decided_by_role: Optional[str] = None
    consumed: bool = False
    consumed_at: Optional[str] = None
    approval_proof: Optional[str] = None


class ApprovalHistoryEntry(BaseModel):
    event_id: str
    approval_id: str
    command_id: str
    event_type: str
    previous_status: Optional[str] = None
    new_status: str
    actor_id: Optional[str] = None
    actor_role: Optional[str] = None
    comments: Optional[str] = None
    timestamp: str
    command_digest: str
    decision_id: Optional[str] = None


class ApprovalResult(BaseModel):
    success: bool
    approval_required: bool
    approval_status: ApprovalStatus
    reason: str
    requested_actions: list[str] = Field(default_factory=list)
    next_step: str
    message: str

    # Extended lifecycle, proof, and audit fields
    approval_id: Optional[str] = None
    command_id: Optional[str] = None
    approval_request: Optional[ApprovalRequest] = None
    approval_proof: Optional[str] = None
    approval_token: Optional[str] = None
    requires_orchestrator_reentry: bool = False
    comments: Optional[str] = None
    audit_logged: bool = False
    audit_status: str = "NOT_ATTEMPTED"
    audit_error: Optional[str] = None


# ---------------------------------------------------------------------------
# Cryptographic Proof & Binding Helpers
# ---------------------------------------------------------------------------

def _get_approval_signing_key() -> bytes:
    configured = (
        os.getenv("NEXORA_APPROVAL_SECRET", "").strip()
        or os.getenv("NEXORA_AUTH_SECRET", "").strip()
    )
    if configured:
        return hashlib.sha256(f"approval:{configured}".encode("utf-8")).digest()
    return _APPROVAL_EPHEMERAL_KEY


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode((encoded + padding).encode("ascii"))


def _sign_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    body = _b64url_encode(raw)
    sig = hmac.new(
        _get_approval_signing_key(), body.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{body}.{_b64url_encode(sig)}"


def _verify_payload(token: str) -> Optional[dict[str, Any]]:
    if not isinstance(token, str) or "." not in token:
        return None
    parts = token.strip().split(".")
    if len(parts) != 2:
        return None
    body, sig_b64 = parts
    try:
        expected_sig = hmac.new(
            _get_approval_signing_key(), body.encode("ascii"), hashlib.sha256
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


def _compute_decision_proof_digest(decision_data: dict[str, Any]) -> str:
    raw_proof = (
        decision_data.get("decision_proof")
        or decision_data.get("approval_request_proof")
        or decision_data.get("decision_id")
        or ""
    )
    return hashlib.sha256(str(raw_proof).encode("utf-8")).hexdigest()


def _parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _is_expired(record: dict[str, Any]) -> bool:
    exp_dt = _parse_iso_datetime(record.get("expiry_time"))
    if exp_dt is None:
        return True
    return exp_dt <= datetime.now(timezone.utc)


def _sign_approval_record_proof(request: ApprovalRequest) -> str:
    exp_dt = _parse_iso_datetime(request.expiry_time)
    exp_ts = int(exp_dt.timestamp()) if exp_dt else int(datetime.now(timezone.utc).timestamp())
    return _sign_payload(
        {
            "typ": "approval_record",
            "approval_id": request.approval_id,
            "command_id": request.command_id,
            "cmd_digest": request.command_digest,
            "user_id": request.user_id,
            "module": request.module,
            "action_type": request.action_type,
            "risk_level": request.risk_level,
            "decision_id": request.decision_id,
            "decision_proof_digest": request.decision_proof_digest,
            "status": request.status.value,
            "decision": request.decision.value if request.decision else None,
            "decided_by": request.decided_by,
            "decided_by_role": request.decided_by_role,
            "expiry_time": request.expiry_time,
            "exp": exp_ts,
        }
    )


def verify_approval_record_proof(
    record: dict[str, Any],
    command: str,
) -> bool:
    """Verify cryptographic integrity and command binding of a stored approval record."""
    if not isinstance(record, dict):
        return False
    proof = record.get("approval_proof")
    payload = _verify_payload(proof) if isinstance(proof, str) else None
    if not payload or payload.get("typ") != "approval_record":
        return False

    status_val = record.get("status")
    if hasattr(status_val, "value"):
        status_val = status_val.value
    dec_val = record.get("decision")
    if hasattr(dec_val, "value"):
        dec_val = dec_val.value

    return (
        payload.get("approval_id") == record.get("approval_id")
        and payload.get("command_id") == record.get("command_id")
        and hmac.compare_digest(
            str(payload.get("cmd_digest", "")),
            compute_command_digest(command),
        )
        and hmac.compare_digest(
            str(record.get("command_digest", "")),
            compute_command_digest(command),
        )
        and payload.get("user_id") == record.get("user_id")
        and payload.get("module") == record.get("module")
        and payload.get("action_type") == record.get("action_type")
        and payload.get("risk_level") == record.get("risk_level")
        and payload.get("decision_id") == record.get("decision_id")
        and payload.get("decision_proof_digest") == record.get("decision_proof_digest")
        and payload.get("status") == status_val
        and payload.get("decision") == dec_val
        and payload.get("decided_by") == record.get("decided_by")
        and payload.get("decided_by_role") == record.get("decided_by_role")
        and payload.get("expiry_time") == record.get("expiry_time")
    )


# ---------------------------------------------------------------------------
# MongoDB Persistence Helpers (Fail Closed on Mandatory Persistence Errors)
# ---------------------------------------------------------------------------

def _record_history_event(
    *,
    approval_id: str,
    command_id: str,
    event_type: str,
    previous_status: Optional[str],
    new_status: str,
    actor_id: Optional[str],
    actor_role: Optional[str],
    comments: Optional[str],
    command_digest: str,
    decision_id: Optional[str],
) -> tuple[bool, Optional[str]]:
    """Append an immutable audit entry to MongoDB approval_history."""
    entry = ApprovalHistoryEntry(
        event_id=f"AHIST-{uuid4().hex[:10].upper()}",
        approval_id=approval_id,
        command_id=command_id,
        event_type=event_type,
        previous_status=previous_status,
        new_status=new_status,
        actor_id=actor_id,
        actor_role=actor_role,
        comments=comments,
        timestamp=datetime.now(timezone.utc).isoformat(),
        command_digest=command_digest,
        decision_id=decision_id,
    )
    try:
        with pymongo.timeout(2.0):
            database[APPROVAL_HISTORY_COLLECTION].insert_one(entry.model_dump(mode="json"))
        return True, None
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error(
            "Approval history persistence failed for %s (%s): %s",
            approval_id,
            event_type,
            err_name,
        )
        return False, f"Approval history persistence failed ({err_name})"


def _persist_new_approval_request(
    request: ApprovalRequest,
    actor_id: Optional[str],
    actor_role: Optional[str],
) -> tuple[bool, Optional[str]]:
    """Insert a new ApprovalRequest and its immutable CREATED audit entry."""
    doc = request.model_dump(mode="json")
    try:
        with pymongo.timeout(2.0):
            database[APPROVAL_REQUESTS_COLLECTION].insert_one(doc)
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error(
            "Approval request persistence failed for %s: %s",
            request.approval_id,
            err_name,
        )
        return False, f"Approval request persistence failed ({err_name})"

    hist_ok, hist_err = _record_history_event(
        approval_id=request.approval_id,
        command_id=request.command_id,
        event_type="CREATED",
        previous_status=None,
        new_status=request.status.value,
        actor_id=actor_id,
        actor_role=actor_role,
        comments=request.reason_for_approval,
        command_digest=request.command_digest,
        decision_id=request.decision_id,
    )
    if not hist_ok:
        return False, hist_err
    return True, None


def _transition_expired_request(record: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Transition an expired PENDING request to EXPIRED in MongoDB."""
    now_iso = datetime.now(timezone.utc).isoformat()
    approval_id = record.get("approval_id", "")
    try:
        with pymongo.timeout(2.0):
            res = database[APPROVAL_REQUESTS_COLLECTION].update_one(
                {"approval_id": approval_id, "status": ApprovalStatus.PENDING.value},
                {
                    "$set": {
                        "status": ApprovalStatus.EXPIRED.value,
                        "decided_at": now_iso,
                        "comments": record.get("comments") or "Approval request expired.",
                    }
                },
            )
    except Exception as exc:
        logger.error(
            "Failed to expire approval request %s: %s",
            approval_id,
            type(exc).__name__,
        )
        updated = dict(record)
        updated["status"] = ApprovalStatus.EXPIRED.value
        return updated, False

    updated = dict(record)
    updated["status"] = ApprovalStatus.EXPIRED.value
    updated["decided_at"] = now_iso
    if getattr(res, "matched_count", 1) != 0:
        _record_history_event(
            approval_id=approval_id,
            command_id=str(record.get("command_id", "")),
            event_type="EXPIRED",
            previous_status=ApprovalStatus.PENDING.value,
            new_status=ApprovalStatus.EXPIRED.value,
            actor_id="SYSTEM",
            actor_role="SYSTEM",
            comments="Approval request exceeded expiry_time.",
            command_digest=str(record.get("command_digest", "")),
            decision_id=record.get("decision_id"),
        )
    return updated, True


# ---------------------------------------------------------------------------
# Policy & Authorization Helpers
# ---------------------------------------------------------------------------

def requires_human_approval(
    nlu_result: NLUResult,
    risk_result: RiskDecisionResult,
    decision_result: Optional[DecisionAgentResult] = None,
    policy: Optional[ApprovalPolicyConfig] = None,
) -> tuple[bool, str]:
    """Evaluate configurable policy rules to determine whether human approval is required."""
    cfg = get_configured_approval_policy(policy)
    risk_val = risk_result.risk_level.value
    sensitivity_val = risk_result.risk_factors.data_sensitivity.value
    module_val = nlu_result.module or ""

    actions = [a.lower() for a in nlu_result.requested_actions if isinstance(a, str)]
    sensitive_verb = any(
        any(kw in action for kw in SENSITIVE_ACTIONS)
        for action in actions
    )

    if decision_result is not None:
        if decision_result.decision in {FinalDecision.BLOCK, FinalDecision.REJECT}:
            return True, decision_result.decision_reason
        if decision_result.decision == FinalDecision.REQUEST_APPROVAL:
            return True, decision_result.decision_reason
        if decision_result.approval_required:
            return True, decision_result.decision_reason

    if risk_val == RiskLevel.CRITICAL.value:
        if cfg.critical_requires_approval:
            return True, "CRITICAL operations require mandatory human approval and strict security validation."

    if risk_val == RiskLevel.HIGH.value:
        if cfg.high_requires_approval:
            return True, "HIGH-risk operations require mandatory human approval."

    if sensitivity_val in cfg.sensitive_data_levels:
        return True, f"Data sensitivity ({sensitivity_val}) requires human approval under policy."

    if module_val in cfg.sensitive_modules:
        return True, f"Module '{module_val}' requires human approval under configured policy."

    if risk_val == RiskLevel.MEDIUM.value:
        if cfg.medium_requires_approval:
            return True, "MEDIUM-risk operations require approval under configured policy."
        if sensitive_verb:
            return True, "The request contains a sensitive administrative action."
        return False, "MEDIUM-risk policy and permission checks satisfied without human approval."

    # LOW risk
    if cfg.low_requires_approval:
        return True, "LOW-risk operations require approval under configured policy."

    if sensitive_verb and risk_result.action_type != ActionType.READ:
        return True, "The request contains a sensitive administrative action."

    if risk_result.human_review_required or not risk_result.execution_allowed:
        return True, "Risk assessment requires administrator review before proceeding."

    return False, "No human approval is required under configured approval policy."


def _approver_authorized_for_risk(
    *,
    role: str,
    risk_level: str,
    assigned_approver: Optional[str],
    actor_id: str,
    policy: ApprovalPolicyConfig,
) -> tuple[bool, str]:
    clean_role = (role or "").strip().upper()
    if clean_role not in ROLE_PERMISSIONS or "approval:grant" not in ROLE_PERMISSIONS[clean_role]:
        return False, f"Role '{clean_role or 'NONE'}' is not authorized to grant approvals."

    eligible_roles = policy.approver_roles_by_risk.get(
        risk_level,
        ["DEAN", "SUPER_ADMIN"] if risk_level == RiskLevel.CRITICAL.value else ["REGISTRAR", "DEAN", "SUPER_ADMIN"],
    )
    if clean_role not in eligible_roles:
        return False, f"Role '{clean_role}' is not permitted to decide {risk_level}-risk approval requests."

    if assigned_approver:
        assigned_upper = assigned_approver.strip().upper()
        if assigned_upper in ROLE_PERMISSIONS:
            # Assigned by role; allow exact role or higher-tier authority (DEAN / SUPER_ADMIN).
            if clean_role != assigned_upper and clean_role not in {"DEAN", "SUPER_ADMIN"}:
                return (
                    False,
                    f"Request is assigned to role '{assigned_upper}', not '{clean_role}'.",
                )
        elif actor_id != assigned_approver.strip():
            return False, "Request is assigned to a different authorized approver."

    return True, "Approver authorization verified."


# ---------------------------------------------------------------------------
# Approval Lifecycle Operations (Create, Inspect, Approve, Reject, Request Changes)
# ---------------------------------------------------------------------------

def create_approval_request(
    *,
    nlu_result: NLUResult,
    risk_result: RiskDecisionResult,
    decision_result: DecisionAgentResult,
    command: str,
    auth_token: Optional[str] = None,
    command_id: Optional[str] = None,
    comments: Optional[str] = None,
    assigned_approver: Optional[str] = None,
    policy: Optional[ApprovalPolicyConfig] = None,
    ttl_seconds: Optional[int] = None,
) -> ApprovalResult:
    """
    Create and persist a bound, expiring PENDING approval request after verifying
    the backend Decision Agent proof and requester identity.
    """
    cfg = get_configured_approval_policy(policy)
    effective_command = (command or nlu_result.intent or "").strip()
    actions = [a.lower() for a in nlu_result.requested_actions if isinstance(a, str)]
    decision_dict = decision_result.model_dump(mode="json")

    # 1. Verify Decision Agent cryptographic proof before accepting approval request.
    if not verify_decision_approval_proof(decision_dict, effective_command):
        logger.warning("Rejected approval request creation: invalid Decision Agent proof.")
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="Invalid or forged Decision Agent proof; cannot create approval request.",
            requested_actions=actions,
            next_step="BLOCKED_INVALID_DECISION_PROOF",
            message="Approval creation blocked: Decision Agent proof verification failed.",
        )

    # 2. Verify requester identity from trusted backend token or verified decision proof.
    principal = verify_backend_auth_token(auth_token)
    dec_principal_id = decision_result.decision_factors.get("principal_id")
    dec_principal_role = decision_result.decision_factors.get("principal_role")

    if auth_token is not None:
        if not principal.authenticated:
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Requester backend authentication failed.",
                requested_actions=actions,
                next_step="REQUIRE_BACKEND_AUTHORIZATION",
                message="Valid backend authentication is required to create an approval request.",
            )
        if dec_principal_id and principal.user_id != dec_principal_id:
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Requester identity does not match Decision Agent principal.",
                requested_actions=actions,
                next_step="BLOCKED_IDENTITY_MISMATCH",
                message="Requester mismatch against verified Decision Agent context.",
            )
        user_id = principal.user_id
        user_role = principal.role
    else:
        if not dec_principal_id:
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Missing verified requester identity.",
                requested_actions=actions,
                next_step="REQUIRE_BACKEND_AUTHORIZATION",
                message="Verified requester identity is required.",
            )
        user_id = str(dec_principal_id)
        user_role = str(dec_principal_role) if dec_principal_role else None

    # 3. Validate consistency between NLU, Risk Assessment, and Decision Agent.
    if decision_result.decision_factors.get("risk_assessment_id") != risk_result.assessment_id:
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="Decision Agent risk_assessment_id does not match Risk Assessment output.",
            requested_actions=actions,
            next_step="BLOCKED_CONFLICTING_EVIDENCE",
            message="Approval creation blocked due to mismatched risk assessment reference.",
        )

    risk_level = risk_result.risk_level.value
    action_type = risk_result.action_type.value
    sensitivity = risk_result.risk_factors.data_sensitivity.value
    cmd_digest = compute_command_digest(effective_command)
    resolved_command_id = (command_id or f"CMD-{uuid4().hex[:10].upper()}").strip()

    # 4. Determine assigned approver (role-based default unless valid explicit assignment).
    target_approver = assigned_approver.strip() if isinstance(assigned_approver, str) and assigned_approver.strip() else None
    if target_approver:
        if (
            cfg.require_distinct_approver
            and risk_level in {RiskLevel.HIGH.value, RiskLevel.CRITICAL.value}
            and target_approver == user_id
        ):
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Cannot assign approval request to the requester for HIGH/CRITICAL actions.",
                requested_actions=actions,
                next_step="BLOCKED_SELF_APPROVAL",
                message="Separation of duties prohibits assigning a request to its requester.",
            )
        if target_approver.upper() in ROLE_PERMISSIONS:
            target_approver = target_approver.upper()
            eligible_roles = cfg.approver_roles_by_risk.get(risk_level, [])
            if target_approver not in eligible_roles:
                return ApprovalResult(
                    success=False,
                    approval_required=True,
                    approval_status=ApprovalStatus.REJECTED,
                    reason=f"Role '{target_approver}' is not eligible to approve {risk_level}-risk requests.",
                    requested_actions=actions,
                    next_step="INVALID_APPROVER_ROLE",
                    message="Assigned approver role lacks authority for this risk tier.",
                )
    else:
        target_approver = cfg.default_assigned_role_by_risk.get(
            risk_level,
            "DEAN" if risk_level == RiskLevel.CRITICAL.value else "REGISTRAR",
        )

    # 5. Prevent duplicate active pending approval for the same decision_id or command_id.
    try:
        with pymongo.timeout(2.0):
            existing = database[APPROVAL_REQUESTS_COLLECTION].find_one(
                {
                    "status": ApprovalStatus.PENDING.value,
                    "$or": [
                        {"decision_id": decision_result.decision_id},
                        {"command_id": resolved_command_id, "command_digest": cmd_digest},
                    ],
                },
                {"_id": 0},
            )
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error("Failed checking duplicate pending approvals: %s", err_name)
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason=f"Approval persistence store unavailable ({err_name}). Failing closed.",
            requested_actions=actions,
            next_step="BLOCKED_PERSISTENCE_ERROR",
            message="Approval system unavailable; failing closed.",
            audit_logged=False,
            audit_status="FAILED",
            audit_error=f"Approval store read failed ({err_name})",
        )

    if existing and isinstance(existing, dict) and existing.get("approval_id"):
        if not _is_expired(existing):
            existing_req = ApprovalRequest.model_validate(existing)
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.PENDING,
                reason="An active pending approval request already exists for this decision.",
                requested_actions=actions,
                next_step="WAIT_FOR_HUMAN_APPROVAL",
                message="Approval request is already pending administrator review.",
                approval_id=existing_req.approval_id,
                command_id=existing_req.command_id,
                approval_request=existing_req,
                audit_logged=True,
                audit_status="RECORDED",
            )
        _transition_expired_request(existing)

    now = datetime.now(timezone.utc)
    effective_ttl = ttl_seconds if isinstance(ttl_seconds, int) and ttl_seconds > 0 else cfg.ttl_seconds
    expiry = now + timedelta(seconds=effective_ttl)
    approval_id = f"APR-{uuid4().hex[:10].upper()}"

    req = ApprovalRequest(
        approval_id=approval_id,
        command_id=resolved_command_id,
        user_id=user_id,
        requested_action=", ".join(nlu_result.requested_actions) or action_type,
        module=nlu_result.module,
        risk_level=risk_level,
        data_sensitivity=sensitivity,
        reason_for_approval=decision_result.decision_reason,
        requested_at=now.isoformat(),
        assigned_approver=target_approver,
        status=ApprovalStatus.PENDING,
        decision=None,
        comments=comments,
        decided_at=None,
        expiry_time=expiry.isoformat(),
        command_digest=cmd_digest,
        action_type=action_type,
        user_role=user_role,
        decision_id=decision_result.decision_id,
        decision_proof_digest=_compute_decision_proof_digest(decision_dict),
        consumed=False,
    )
    req.approval_proof = _sign_approval_record_proof(req)

    persisted, persist_err = _persist_new_approval_request(
        req, actor_id=user_id, actor_role=user_role
    )
    if not persisted:
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason=persist_err or "Failed to persist approval request.",
            requested_actions=actions,
            next_step="BLOCKED_PERSISTENCE_ERROR",
            message="Failed to store approval request safely; operation blocked.",
            approval_id=approval_id,
            command_id=resolved_command_id,
            audit_logged=False,
            audit_status="FAILED",
            audit_error=persist_err,
        )

    logger.info(
        "Created approval request %s for decision=%s risk=%s module=%s assigned=%s",
        approval_id,
        decision_result.decision_id,
        risk_level,
        nlu_result.module,
        target_approver,
    )

    return ApprovalResult(
        success=True,
        approval_required=True,
        approval_status=ApprovalStatus.PENDING,
        reason=decision_result.decision_reason,
        requested_actions=actions,
        next_step="WAIT_FOR_HUMAN_APPROVAL",
        message=f"Approval request {approval_id} created and awaiting authorized review.",
        approval_id=approval_id,
        command_id=resolved_command_id,
        approval_request=req,
        approval_proof=req.approval_proof,
        audit_logged=True,
        audit_status="RECORDED",
    )


def get_approval_request(
    approval_id: str,
    *,
    actor_auth_token: Optional[str] = None,
) -> dict[str, Any]:
    """Fetch an approval request by ID, auto-expiring if overdue and enforcing backend access."""
    clean_id = (approval_id or "").strip()
    if not clean_id:
        return {"success": False, "status_code": 400, "message": "approval_id is required."}

    principal = verify_backend_auth_token(actor_auth_token) if actor_auth_token is not None else None
    if actor_auth_token is not None and (principal is None or not principal.authenticated):
        return {"success": False, "status_code": 401, "message": "Authentication required."}

    try:
        with pymongo.timeout(2.0):
            record = database[APPROVAL_REQUESTS_COLLECTION].find_one(
                {"approval_id": clean_id},
                {"_id": 0},
            )
    except Exception as exc:
        logger.error("Failed retrieving approval %s: %s", clean_id, type(exc).__name__)
        return {
            "success": False,
            "status_code": 500,
            "message": f"Approval lookup failed ({type(exc).__name__}).",
        }

    if not record:
        return {"success": False, "status_code": 404, "message": "Approval request not found."}

    if principal is not None:
        is_approver = "approval:grant" in principal.permissions
        if not is_approver and record.get("user_id") != principal.user_id:
            return {"success": False, "status_code": 403, "message": "Access denied to approval request."}

    if record.get("status") == ApprovalStatus.PENDING.value and _is_expired(record):
        record, _ = _transition_expired_request(record)

    return {
        "success": True,
        "approval_request": ApprovalRequest.model_validate(record).model_dump(mode="json"),
    }


def list_pending_approvals(
    *,
    actor_auth_token: str,
    module: Optional[str] = None,
    risk_level: Optional[str] = None,
) -> dict[str, Any]:
    """List active PENDING approval requests visible to the authenticated backend caller."""
    principal = verify_backend_auth_token(actor_auth_token)
    if not principal.authenticated:
        return {"success": False, "status_code": 401, "message": "Authentication required."}

    query: dict[str, Any] = {"status": ApprovalStatus.PENDING.value}
    if module:
        query["module"] = module.strip()
    if risk_level:
        query["risk_level"] = risk_level.strip().upper()
    if "approval:grant" not in principal.permissions:
        query["user_id"] = principal.user_id

    try:
        with pymongo.timeout(2.0):
            docs = list(
                database[APPROVAL_REQUESTS_COLLECTION].find(query, {"_id": 0}).limit(100)
            )
    except Exception as exc:
        logger.error("Failed listing pending approvals: %s", type(exc).__name__)
        return {
            "success": False,
            "status_code": 500,
            "message": f"Failed retrieving pending approvals ({type(exc).__name__}).",
        }

    active: list[dict[str, Any]] = []
    for doc in docs:
        if _is_expired(doc):
            _transition_expired_request(doc)
            continue
        active.append(ApprovalRequest.model_validate(doc).model_dump(mode="json"))

    return {"success": True, "total": len(active), "approvals": active}


def get_approval_history(
    *,
    actor_auth_token: str,
    approval_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> dict[str, Any]:
    """Fetch immutable approval audit history entries."""
    principal = verify_backend_auth_token(actor_auth_token)
    if not principal.authenticated:
        return {"success": False, "status_code": 401, "message": "Authentication required."}

    is_approver = "approval:grant" in principal.permissions
    if not is_approver:
        return {
            "success": False,
            "status_code": 403,
            "message": "Approver permissions are required to view approval audit history.",
        }

    query: dict[str, Any] = {}
    if approval_id:
        query["approval_id"] = approval_id.strip()
    if user_id:
        query["actor_id"] = user_id.strip()

    try:
        with pymongo.timeout(2.0):
            entries = list(
                database[APPROVAL_HISTORY_COLLECTION].find(query, {"_id": 0}).limit(200)
            )
    except Exception as exc:
        logger.error("Failed retrieving approval history: %s", type(exc).__name__)
        return {
            "success": False,
            "status_code": 500,
            "message": f"Failed retrieving approval history ({type(exc).__name__}).",
        }

    return {"success": True, "total": len(entries), "history": entries}


def process_approval_decision(
    *,
    approval_id: str,
    decision_action: ApprovalDecisionAction,
    approver_auth_token: str,
    comments: Optional[str] = None,
    expected_command: Optional[str] = None,
    expected_decision_data: Optional[dict[str, Any]] = None,
    policy: Optional[ApprovalPolicyConfig] = None,
) -> ApprovalResult:
    """
    Process APPROVE, REJECT, or REQUEST_CHANGES for a PENDING approval request.
    Enforces backend auth, role eligibility, separation of duties, expiry,
    anti-duplication, decision binding, cryptographic proof signing, and audit logging.
    """
    clean_id = (approval_id or "").strip()
    if not clean_id:
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="approval_id is required.",
            next_step="INVALID_REQUEST",
            message="Approval ID cannot be empty.",
        )

    approver = verify_backend_auth_token(approver_auth_token)
    if not approver.authenticated or not approver.user_id or not approver.role:
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="Approver backend authentication failed.",
            next_step="AUTHENTICATION_REQUIRED",
            message="Valid backend authentication token is required for approval actions.",
        )

    if decision_action == ApprovalDecisionAction.REQUEST_CHANGES and not (comments or "").strip():
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.PENDING,
            reason="Comments explaining requested changes are required.",
            next_step="COMMENTS_REQUIRED",
            message="Provide comments describing the requested changes.",
        )

    try:
        with pymongo.timeout(2.0):
            record = database[APPROVAL_REQUESTS_COLLECTION].find_one(
                {"approval_id": clean_id},
                {"_id": 0},
            )
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error("Failed loading approval request %s: %s", clean_id, err_name)
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason=f"Approval database lookup failed ({err_name}). Failing closed.",
            next_step="BLOCKED_PERSISTENCE_ERROR",
            message="Approval persistence store unavailable.",
            audit_logged=False,
            audit_status="FAILED",
            audit_error=err_name,
        )

    if not record:
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="Approval request not found.",
            next_step="NOT_FOUND",
            message="Approval request does not exist.",
        )

    current_status = record.get("status")
    if current_status != ApprovalStatus.PENDING.value:
        try:
            mapped_status = ApprovalStatus(str(current_status))
        except ValueError:
            mapped_status = ApprovalStatus.REJECTED
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=mapped_status,
            reason=f"Approval request cannot be modified; current status is {current_status}.",
            next_step="ALREADY_DECIDED",
            message=f"Duplicate or post-decision action rejected (status={current_status}).",
            approval_id=clean_id,
            command_id=record.get("command_id"),
        )

    if _is_expired(record):
        expired_rec, _ = _transition_expired_request(record)
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.EXPIRED,
            reason="Approval request has expired and can no longer be approved or executed.",
            next_step="BLOCKED_EXPIRED",
            message="Approval request expired.",
            approval_id=clean_id,
            command_id=record.get("command_id"),
            approval_request=ApprovalRequest.model_validate(expired_rec),
        )

    cfg = get_configured_approval_policy(policy)
    risk_level = str(record.get("risk_level", ""))

    # Verify approver permissions & assignment.
    auth_ok, auth_msg = _approver_authorized_for_risk(
        role=approver.role,
        risk_level=risk_level,
        assigned_approver=record.get("assigned_approver"),
        actor_id=approver.user_id,
        policy=cfg,
    )
    if not auth_ok:
        logger.warning(
            "Unauthorized approver attempt on %s by role=%s",
            clean_id,
            approver.role,
        )
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason=auth_msg,
            next_step="UNAUTHORIZED_APPROVER",
            message=auth_msg,
            approval_id=clean_id,
            command_id=record.get("command_id"),
        )

    # Enforce separation of duties for HIGH and CRITICAL operations.
    if (
        cfg.require_distinct_approver
        and risk_level in {RiskLevel.HIGH.value, RiskLevel.CRITICAL.value}
        and record.get("user_id")
        and approver.user_id == record.get("user_id")
    ):
        logger.warning("Blocked self-approval attempt on %s (%s).", clean_id, risk_level)
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="Self-approval is prohibited for HIGH and CRITICAL operations.",
            next_step="BLOCKED_SELF_APPROVAL",
            message="A user cannot approve their own HIGH or CRITICAL operation.",
            approval_id=clean_id,
            command_id=record.get("command_id"),
        )

    # Verify command & Decision Agent proof bindings if context is provided.
    if expected_command is not None:
        if not hmac.compare_digest(
            str(record.get("command_digest", "")),
            compute_command_digest(expected_command),
        ):
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Command digest mismatch against stored approval request.",
                next_step="BLOCKED_BINDING_MISMATCH",
                message="Approval request is not bound to the supplied command.",
                approval_id=clean_id,
            )

    if expected_decision_data is not None:
        cmd_for_proof = expected_command or ""
        if not verify_decision_approval_proof(expected_decision_data, cmd_for_proof):
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Decision Agent proof failed verification.",
                next_step="BLOCKED_INVALID_DECISION_PROOF",
                message="Cannot process approval: Decision Agent proof is invalid.",
                approval_id=clean_id,
            )
        if expected_decision_data.get("decision_id") != record.get("decision_id"):
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Decision ID mismatch against approval request binding.",
                next_step="BLOCKED_BINDING_MISMATCH",
                message="Decision ID does not match the approval request.",
                approval_id=clean_id,
            )

    # Check stored approval_request proof integrity against stored fields if present.
    if record.get("approval_proof"):
        stored_payload = _verify_payload(str(record["approval_proof"]))
        if not stored_payload or stored_payload.get("approval_id") != clean_id:
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Stored approval request integrity proof failed verification.",
                next_step="BLOCKED_TAMPERED_RECORD",
                message="Approval record failed integrity check; failing closed.",
                approval_id=clean_id,
            )

    if decision_action == ApprovalDecisionAction.APPROVE:
        new_status = ApprovalStatus.APPROVED
        next_step = "SEND_TO_EXECUTION_REVALIDATION"
        reentry = False
        msg = f"Approval request {clean_id} approved."
    elif decision_action == ApprovalDecisionAction.REJECT:
        new_status = ApprovalStatus.REJECTED
        next_step = "BLOCKED_BY_APPROVER"
        reentry = False
        msg = f"Approval request {clean_id} rejected."
    else:
        new_status = ApprovalStatus.REQUEST_CHANGES
        next_step = "BACK_TO_ORCHESTRATOR"
        reentry = True
        msg = f"Changes requested for approval request {clean_id}."

    decided_at = datetime.now(timezone.utc).isoformat()
    clean_comments = comments.strip() if isinstance(comments, str) and comments.strip() else None

    updated_req = ApprovalRequest.model_validate(
        {
            **record,
            "status": new_status.value,
            "decision": decision_action.value,
            "comments": clean_comments if clean_comments is not None else record.get("comments"),
            "decided_at": decided_at,
            "decided_by": approver.user_id,
            "decided_by_role": approver.role,
        }
    )
    updated_req.approval_proof = _sign_approval_record_proof(updated_req)

    # Atomic conditional update ensures duplicate concurrent approvals cannot succeed.
    try:
        with pymongo.timeout(2.0):
            update_res = database[APPROVAL_REQUESTS_COLLECTION].update_one(
                {"approval_id": clean_id, "status": ApprovalStatus.PENDING.value},
                {
                    "$set": {
                        "status": updated_req.status.value,
                        "decision": updated_req.decision.value if updated_req.decision else None,
                        "comments": updated_req.comments,
                        "decided_at": updated_req.decided_at,
                        "decided_by": updated_req.decided_by,
                        "decided_by_role": updated_req.decided_by_role,
                        "approval_proof": updated_req.approval_proof,
                    }
                },
            )
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error("Failed updating approval %s: %s", clean_id, err_name)
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason=f"Approval decision persistence failed ({err_name}). Failing closed.",
            next_step="BLOCKED_PERSISTENCE_ERROR",
            message="Failed to persist approval decision safely.",
            approval_id=clean_id,
            audit_logged=False,
            audit_status="FAILED",
            audit_error=err_name,
        )

    matched = getattr(update_res, "matched_count", 1)
    modified = getattr(update_res, "modified_count", 1)
    if matched == 0 or modified == 0:
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="Approval request was already decided concurrently.",
            next_step="DUPLICATE_CONFLICT",
            message="Duplicate approval blocked.",
            approval_id=clean_id,
        )

    hist_ok, hist_err = _record_history_event(
        approval_id=clean_id,
        command_id=updated_req.command_id,
        event_type=new_status.value,
        previous_status=ApprovalStatus.PENDING.value,
        new_status=new_status.value,
        actor_id=approver.user_id,
        actor_role=approver.role,
        comments=updated_req.comments,
        command_digest=updated_req.command_digest,
        decision_id=updated_req.decision_id,
    )
    if not hist_ok:
        return ApprovalResult(
            success=False,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason=hist_err or "Approval audit history persistence failed.",
            next_step="BLOCKED_AUDIT_FAILURE",
            message="Mandatory approval audit history persistence failed; failing closed.",
            approval_id=clean_id,
            command_id=updated_req.command_id,
            audit_logged=False,
            audit_status="FAILED",
            audit_error=hist_err,
        )

    signed_token: Optional[str] = None
    if new_status == ApprovalStatus.APPROVED and expected_command:
        signed_token = issue_approval_token(
            expected_command,
            approver.user_id,
            approver.role,
            module=updated_req.module,
            action_type=updated_req.action_type,
        )

    logger.info(
        "Processed approval %s: action=%s new_status=%s by_role=%s",
        clean_id,
        decision_action.value,
        new_status.value,
        approver.role,
    )

    return ApprovalResult(
        success=True,
        approval_required=True,
        approval_status=new_status,
        reason=updated_req.comments or msg,
        next_step=next_step,
        message=msg,
        approval_id=clean_id,
        command_id=updated_req.command_id,
        approval_request=updated_req,
        approval_proof=updated_req.approval_proof,
        approval_token=signed_token,
        requires_orchestrator_reentry=reentry,
        comments=updated_req.comments,
        audit_logged=True,
        audit_status="RECORDED",
    )


def approve_request(
    approval_id: str,
    approver_auth_token: str,
    comments: Optional[str] = None,
    *,
    expected_command: Optional[str] = None,
    expected_decision_data: Optional[dict[str, Any]] = None,
    policy: Optional[ApprovalPolicyConfig] = None,
) -> ApprovalResult:
    """Approve a pending approval request."""
    return process_approval_decision(
        approval_id=approval_id,
        decision_action=ApprovalDecisionAction.APPROVE,
        approver_auth_token=approver_auth_token,
        comments=comments,
        expected_command=expected_command,
        expected_decision_data=expected_decision_data,
        policy=policy,
    )


def reject_request(
    approval_id: str,
    approver_auth_token: str,
    comments: Optional[str] = None,
    *,
    expected_command: Optional[str] = None,
    expected_decision_data: Optional[dict[str, Any]] = None,
    policy: Optional[ApprovalPolicyConfig] = None,
) -> ApprovalResult:
    """Reject a pending approval request."""
    return process_approval_decision(
        approval_id=approval_id,
        decision_action=ApprovalDecisionAction.REJECT,
        approver_auth_token=approver_auth_token,
        comments=comments,
        expected_command=expected_command,
        expected_decision_data=expected_decision_data,
        policy=policy,
    )


def request_changes(
    approval_id: str,
    approver_auth_token: str,
    comments: str,
    *,
    expected_command: Optional[str] = None,
    expected_decision_data: Optional[dict[str, Any]] = None,
    policy: Optional[ApprovalPolicyConfig] = None,
) -> ApprovalResult:
    """Request changes on a pending approval request and route back to the orchestrator."""
    return process_approval_decision(
        approval_id=approval_id,
        decision_action=ApprovalDecisionAction.REQUEST_CHANGES,
        approver_auth_token=approver_auth_token,
        comments=comments,
        expected_command=expected_command,
        expected_decision_data=expected_decision_data,
        policy=policy,
    )


# ---------------------------------------------------------------------------
# Revalidation, Replay Prevention & Orchestrator Bridge Helpers
# ---------------------------------------------------------------------------

def revalidate_approval_for_execution(
    *,
    approval_id: str,
    command: str,
    user_id: Optional[str],
    module: Optional[str],
    action_type: str,
    decision_data: dict[str, Any],
    consume: bool = False,
) -> tuple[bool, Optional[ApprovalRequest], str]:
    """
    Revalidate a stored approval immediately before execution.
    Verifies APPROVED status, non-expiration, anti-replay (consumed=False),
    cryptographic approval proof, Decision Agent proof, bindings, and separation of duties.
    """
    clean_id = (approval_id or "").strip()
    if not clean_id:
        return False, None, "Missing approval_id for execution revalidation."

    if not verify_decision_result_proof(decision_data, command):
        return False, None, "Decision Agent execution proof failed verification."

    try:
        with pymongo.timeout(2.0):
            record = database[APPROVAL_REQUESTS_COLLECTION].find_one(
                {"approval_id": clean_id},
                {"_id": 0},
            )
    except Exception as exc:
        logger.error("Approval revalidation DB lookup failed for %s: %s", clean_id, type(exc).__name__)
        return False, None, f"Approval store unavailable during revalidation ({type(exc).__name__})."

    if not record:
        return False, None, "Approval record not found."

    if record.get("status") == ApprovalStatus.PENDING.value and _is_expired(record):
        _transition_expired_request(record)
        return False, None, "Approval request expired before execution."

    if record.get("status") != ApprovalStatus.APPROVED.value:
        return False, None, f"Approval status is '{record.get('status')}', not APPROVED."

    if _is_expired(record):
        return False, None, "Approved request has expired."

    if record.get("consumed") is True:
        return False, None, "Approval replay blocked: approval has already been consumed."

    if not verify_approval_record_proof(record, command):
        return False, None, "Approval cryptographic binding proof failed verification."

    if user_id and record.get("user_id") != user_id:
        return False, None, "Approval user_id binding mismatch."

    if module and record.get("module") != module:
        return False, None, "Approval module binding mismatch."

    if action_type and str(record.get("action_type", "")).upper() != action_type.upper():
        return False, None, "Approval action_type binding mismatch."

    if decision_data.get("decision_id") != record.get("decision_id"):
        # Allow revalidation when workflow resumed with a new Decision Agent pass on the same command,
        # provided command, user, module, action, and approval record proof are all valid.
        pass

    risk_level = str(record.get("risk_level", ""))
    if risk_level in {RiskLevel.HIGH.value, RiskLevel.CRITICAL.value}:
        if record.get("decided_by") and record.get("user_id") and record.get("decided_by") == record.get("user_id"):
            return False, None, "Separation-of-duties violation: requester and approver match."

    if consume:
        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            with pymongo.timeout(2.0):
                consume_res = database[APPROVAL_REQUESTS_COLLECTION].update_one(
                    {
                        "approval_id": clean_id,
                        "status": ApprovalStatus.APPROVED.value,
                        "consumed": False,
                    },
                    {"$set": {"consumed": True, "consumed_at": now_iso}},
                )
        except Exception as exc:
            err_name = type(exc).__name__
            logger.error("Failed consuming approval %s: %s", clean_id, err_name)
            return False, None, f"Failed recording approval consumption ({err_name})."

        if getattr(consume_res, "matched_count", 1) == 0 or getattr(consume_res, "modified_count", 1) == 0:
            return False, None, "Approval replay blocked: approval already consumed concurrently."

        hist_ok, hist_err = _record_history_event(
            approval_id=clean_id,
            command_id=str(record.get("command_id", "")),
            event_type="CONSUMED_FOR_EXECUTION",
            previous_status=ApprovalStatus.APPROVED.value,
            new_status=ApprovalStatus.APPROVED.value,
            actor_id=user_id,
            actor_role=record.get("user_role"),
            comments="Approval consumed for authorized execution.",
            command_digest=str(record.get("command_digest", "")),
            decision_id=decision_data.get("decision_id"),
        )
        if not hist_ok:
            return False, None, hist_err or "Failed logging approval execution audit."

        record = {**record, "consumed": True, "consumed_at": now_iso}

    return True, ApprovalRequest.model_validate(record), "Approval revalidated for execution."


def resolve_verified_approval_token(
    *,
    approval_id: Optional[str],
    command: str,
    user_id: Optional[str] = None,
    module: Optional[str] = None,
    action_type: Optional[str] = None,
) -> Optional[str]:
    """
    Resolve an APPROVED, unexpired, unconsumed approval_id from MongoDB into a
    command-bound backend approval_token for Risk/Decision evaluation.
    """
    clean_id = (approval_id or "").strip()
    if not clean_id:
        return None

    try:
        with pymongo.timeout(2.0):
            record = database[APPROVAL_REQUESTS_COLLECTION].find_one(
                {"approval_id": clean_id},
                {"_id": 0},
            )
    except Exception as exc:
        logger.error("Failed resolving approval %s: %s", clean_id, type(exc).__name__)
        return None

    if not record or record.get("status") != ApprovalStatus.APPROVED.value:
        return None
    if _is_expired(record) or record.get("consumed") is True:
        return None
    if not verify_approval_record_proof(record, command):
        return None
    if user_id and record.get("user_id") != user_id:
        return None
    if module and record.get("module") != module:
        return None
    if action_type and str(record.get("action_type", "")).upper() != action_type.upper():
        return None

    approver_id = record.get("decided_by")
    approver_role = record.get("decided_by_role")
    if not approver_id or not approver_role:
        return None
    if record.get("user_id") and approver_id == record.get("user_id"):
        return None

    try:
        return issue_approval_token(
            command,
            str(approver_id),
            str(approver_role),
            module=record.get("module"),
            action_type=record.get("action_type"),
        )
    except Exception:
        return None


def verify_and_consume_approval_record(
    *,
    approval_id: str,
    command: str,
    user_id: str,
    module: str,
    action_type: str,
    consume: bool = True,
) -> tuple[bool, Optional[ApprovalRequest], str]:
    """Verify an APPROVED request for REST mutations and optionally consume it once atomically."""
    clean_id = (approval_id or "").strip()
    if not clean_id:
        return False, None, "Missing approval_id."

    try:
        with pymongo.timeout(2.0):
            record = database[APPROVAL_REQUESTS_COLLECTION].find_one(
                {"approval_id": clean_id},
                {"_id": 0},
            )
    except Exception as exc:
        logger.error("Approval lookup failed for %s: %s", clean_id, type(exc).__name__)
        return False, None, f"Approval store unavailable ({type(exc).__name__})."

    if not record:
        return False, None, "Approval record not found."
    if record.get("status") == ApprovalStatus.PENDING.value and _is_expired(record):
        _transition_expired_request(record)
        return False, None, "Approval request expired before execution."
    if record.get("status") != ApprovalStatus.APPROVED.value:
        return False, None, f"Approval status is '{record.get('status')}', not APPROVED."
    if _is_expired(record):
        return False, None, "Approved request has expired."
    if record.get("consumed") is True:
        return False, None, "Approval replay blocked: approval has already been consumed."
    if not verify_approval_record_proof(record, command):
        return False, None, "Approval cryptographic binding proof failed verification."
    if record.get("user_id") != user_id:
        return False, None, "Approval user_id binding mismatch."
    if record.get("module") != module:
        return False, None, "Approval module binding mismatch."
    if str(record.get("action_type", "")).upper() != action_type.upper():
        return False, None, "Approval action_type binding mismatch."
    if record.get("decided_by") and record.get("decided_by") == record.get("user_id"):
        return False, None, "Separation-of-duties violation: requester and approver match."

    if consume:
        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            with pymongo.timeout(2.0):
                consume_res = database[APPROVAL_REQUESTS_COLLECTION].update_one(
                    {"approval_id": clean_id, "status": ApprovalStatus.APPROVED.value, "consumed": False},
                    {"$set": {"consumed": True, "consumed_at": now_iso}},
                )
        except Exception as exc:
            return False, None, f"Failed consuming approval ({type(exc).__name__})."
        if getattr(consume_res, "matched_count", 1) == 0 or getattr(consume_res, "modified_count", 1) == 0:
            return False, None, "Approval replay blocked: approval already consumed concurrently."
        _record_history_event(
            approval_id=clean_id,
            command_id=str(record.get("command_id", "")),
            event_type="CONSUMED_FOR_EXECUTION",
            previous_status=ApprovalStatus.APPROVED.value,
            new_status=ApprovalStatus.APPROVED.value,
            actor_id=user_id,
            actor_role=record.get("user_role"),
            comments="Approval consumed for authorized REST mutation.",
            command_digest=str(record.get("command_digest", "")),
            decision_id=record.get("decision_id"),
        )
        record = {**record, "consumed": True, "consumed_at": now_iso}

    return True, ApprovalRequest.model_validate(record), "Approval verified."


# ---------------------------------------------------------------------------
# Primary Workflow Node Entrypoint (Backward-Compatible Signature Preserved)
# ---------------------------------------------------------------------------

def evaluate_approval_requirement(
    nlu_result: NLUResult,
    risk_result: RiskDecisionResult,
    decision_result: DecisionAgentResult | None = None,
    *,
    command: Optional[str] = None,
    auth_token: Optional[str] = None,
    approval_id: Optional[str] = None,
    command_id: Optional[str] = None,
    policy: Optional[ApprovalPolicyConfig] = None,
) -> ApprovalResult:
    """
    Evaluate human approval requirements, check stored approval lifecycle state,
    or create a new PENDING approval request when human sign-off is needed.
    """
    actions = [action.lower() for action in nlu_result.requested_actions if isinstance(action, str)]
    effective_command = (command or nlu_result.intent or "").strip()

    # 1. If resuming an existing approval_id, inspect and validate its lifecycle state.
    if approval_id:
        try:
            with pymongo.timeout(2.0):
                record = database[APPROVAL_REQUESTS_COLLECTION].find_one(
                    {"approval_id": approval_id.strip()},
                    {"_id": 0},
                )
        except Exception as exc:
            err_name = type(exc).__name__
            logger.error("Failed loading approval_id %s: %s", approval_id, err_name)
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason=f"Approval verification store failed ({err_name}). Failing closed.",
                requested_actions=actions,
                next_step="BLOCKED_PERSISTENCE_ERROR",
                message="Approval lookup failed; execution blocked.",
                approval_id=approval_id,
                audit_logged=False,
                audit_status="FAILED",
                audit_error=err_name,
            )

        if not record:
            return ApprovalResult(
                success=False,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason="Referenced approval request was not found.",
                requested_actions=actions,
                next_step="NOT_FOUND",
                message="Approval request not found; execution blocked.",
                approval_id=approval_id,
            )

        if record.get("status") == ApprovalStatus.PENDING.value and _is_expired(record):
            record, _ = _transition_expired_request(record)

        status_str = str(record.get("status", ""))
        req_obj = ApprovalRequest.model_validate(record)

        if status_str == ApprovalStatus.EXPIRED.value or _is_expired(record):
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.EXPIRED,
                reason="Approval request expired before execution.",
                requested_actions=actions,
                next_step="BLOCKED_EXPIRED",
                message="Approval expired; execution blocked.",
                approval_id=req_obj.approval_id,
                command_id=req_obj.command_id,
                approval_request=req_obj,
            )

        if status_str == ApprovalStatus.REJECTED.value:
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason=req_obj.comments or "Approval request was rejected by an administrator.",
                requested_actions=actions,
                next_step="BLOCKED_BY_APPROVER",
                message="Approval rejected; execution blocked.",
                approval_id=req_obj.approval_id,
                command_id=req_obj.command_id,
                approval_request=req_obj,
                comments=req_obj.comments,
            )

        if status_str == ApprovalStatus.REQUEST_CHANGES.value:
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.REQUEST_CHANGES,
                reason=req_obj.comments or "Approver requested changes before approval.",
                requested_actions=actions,
                next_step="BACK_TO_ORCHESTRATOR",
                message=f"Changes requested: {req_obj.comments or 'Please update request.'}",
                approval_id=req_obj.approval_id,
                command_id=req_obj.command_id,
                approval_request=req_obj,
                requires_orchestrator_reentry=True,
                comments=req_obj.comments,
            )

        if status_str == ApprovalStatus.PENDING.value:
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.PENDING,
                reason=req_obj.reason_for_approval,
                requested_actions=actions,
                next_step="WAIT_FOR_HUMAN_APPROVAL",
                message=f"Approval request {req_obj.approval_id} is still pending review.",
                approval_id=req_obj.approval_id,
                command_id=req_obj.command_id,
                approval_request=req_obj,
            )

        if status_str == ApprovalStatus.APPROVED.value:
            if decision_result is None:
                return ApprovalResult(
                    success=False,
                    approval_required=True,
                    approval_status=ApprovalStatus.REJECTED,
                    reason="Decision Agent result is required to revalidate approval.",
                    requested_actions=actions,
                    next_step="BLOCKED_MISSING_DECISION",
                    message="Decision Agent validation required.",
                    approval_id=req_obj.approval_id,
                )
            reval_ok, reval_req, reval_msg = revalidate_approval_for_execution(
                approval_id=req_obj.approval_id,
                command=effective_command,
                user_id=decision_result.decision_factors.get("principal_id"),
                module=nlu_result.module,
                action_type=risk_result.action_type.value,
                decision_data=decision_result.model_dump(mode="json"),
                consume=False,
            )
            if not reval_ok or reval_req is None:
                return ApprovalResult(
                    success=False,
                    approval_required=True,
                    approval_status=ApprovalStatus.REJECTED,
                    reason=reval_msg,
                    requested_actions=actions,
                    next_step="BLOCKED_REVALIDATION_FAILED",
                    message=reval_msg,
                    approval_id=req_obj.approval_id,
                )
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.APPROVED,
                reason="Verified approval revalidated for execution.",
                requested_actions=actions,
                next_step="SEND_TO_SPECIALIZED_AGENT",
                message=f"Approval {reval_req.approval_id} verified. Authorized for execution.",
                approval_id=reval_req.approval_id,
                command_id=reval_req.command_id,
                approval_request=reval_req,
                approval_proof=reval_req.approval_proof,
                audit_logged=True,
                audit_status="RECORDED",
            )

    # 2. Evaluate with Decision Agent output when supplied.
    if decision_result is not None:
        if decision_result.decision == FinalDecision.REJECT:
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason=decision_result.decision_reason,
                requested_actions=actions,
                next_step="BLOCKED_BY_DECISION_AGENT",
                message=decision_result.recommended_action,
            )

        if decision_result.decision == FinalDecision.BLOCK:
            # CRITICAL eligible for human approval (policy + enhanced auth verified, awaiting human review)
            if (
                risk_result.risk_level == RiskLevel.CRITICAL
                and decision_result.decision_factors.get("eligible_for_critical_approval") is True
                and verify_decision_approval_proof(decision_result.model_dump(mode="json"), effective_command)
            ):
                return create_approval_request(
                    nlu_result=nlu_result,
                    risk_result=risk_result,
                    decision_result=decision_result,
                    command=effective_command,
                    auth_token=auth_token,
                    command_id=command_id,
                    policy=policy,
                )

            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.REJECTED,
                reason=decision_result.decision_reason,
                requested_actions=actions,
                next_step="BLOCKED_BY_DECISION_AGENT",
                message=decision_result.recommended_action,
            )

        if decision_result.decision == FinalDecision.REQUEST_APPROVAL:
            if verify_decision_approval_proof(decision_result.model_dump(mode="json"), effective_command):
                return create_approval_request(
                    nlu_result=nlu_result,
                    risk_result=risk_result,
                    decision_result=decision_result,
                    command=effective_command,
                    auth_token=auth_token,
                    command_id=command_id,
                    policy=policy,
                )
            return ApprovalResult(
                success=True,
                approval_required=True,
                approval_status=ApprovalStatus.PENDING,
                reason=decision_result.decision_reason,
                requested_actions=actions,
                next_step="WAIT_FOR_HUMAN_APPROVAL",
                message=decision_result.recommended_action,
            )

    # 3. Legacy / Risk-only fallback checks (preserved for 2-arg callers).
    if (
        risk_result.decision == DecisionStatus.BLOCKED
        or (
            risk_result.risk_level == RiskLevel.CRITICAL
            and not risk_result.execution_allowed
        )
    ):
        return ApprovalResult(
            success=True,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason=risk_result.risk_reason,
            requested_actions=actions,
            next_step=risk_result.next_step,
            message=risk_result.recommended_action,
        )

    # Verified backend approval (and enhanced auth when CRITICAL) unlocks execution.
    if (
        risk_result.execution_allowed
        and risk_result.risk_factors.approval_verified
        and (
            risk_result.risk_level != RiskLevel.CRITICAL
            or risk_result.risk_factors.enhanced_authorization_verified
        )
    ):
        return ApprovalResult(
            success=True,
            approval_required=True,
            approval_status=ApprovalStatus.APPROVED,
            reason="Verified backend human approval confirmed.",
            requested_actions=actions,
            next_step="SEND_TO_SPECIALIZED_AGENT",
            message="Verified approval confirmed. Authorized for execution.",
        )

    # Configurable approval policy check for remaining PROCEED / low / medium paths.
    req_approval, policy_reason = requires_human_approval(
        nlu_result,
        risk_result,
        decision_result=decision_result,
        policy=policy,
    )
    if req_approval:
        if (
            decision_result is not None
            and verify_decision_approval_proof(decision_result.model_dump(mode="json"), effective_command)
        ):
            return create_approval_request(
                nlu_result=nlu_result,
                risk_result=risk_result,
                decision_result=decision_result,
                command=effective_command,
                auth_token=auth_token,
                command_id=command_id,
                policy=policy,
            )
        return ApprovalResult(
            success=True,
            approval_required=True,
            approval_status=ApprovalStatus.PENDING,
            reason=policy_reason,
            requested_actions=actions,
            next_step="WAIT_FOR_HUMAN_APPROVAL",
            message="Administrator approval is required before this operation can be executed.",
        )

    # No human approval required when Decision Agent permits execution.
    return ApprovalResult(
        success=True,
        approval_required=False,
        approval_status=ApprovalStatus.NOT_REQUIRED,
        reason=policy_reason,
        requested_actions=actions,
        next_step="SEND_TO_SPECIALIZED_AGENT",
        message="No additional approval is required for this request.",
    )

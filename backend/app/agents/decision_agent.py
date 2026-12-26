from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import pymongo
from pydantic import BaseModel, Field

from app.agents.capability_agent import CapabilityResult, CapabilityStatus
from app.agents.nlu_agent import MessageType, NLUResult
from app.agents.planning_agent import PlanningResult
from app.agents.risk_decision_agent import (
    ActionType,
    DecisionStatus,
    RiskDecisionResult,
    RiskLevel,
    SensitivityLevel,
    SUPPORTED_MODULES,
    UNTRUSTED_AUTH_KEYS,
    compute_command_digest,
    verify_approval_token,
    verify_backend_auth_token,
    verify_decision_proof,
    verify_enhanced_auth_token,
    _required_permissions,
)
from app.database import database

logger = logging.getLogger(__name__)
if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO)

DECISION_AUDIT_COLLECTION = "decision_logs"

DECISION_UNTRUSTED_KEYS = UNTRUSTED_AUTH_KEYS | frozenset({
    "allow_critical_execution",
    "policy_config",
    "critical_policy",
    "skip_audit",
    "audit_logged",
    "bypass_policy",
    "decision_proof",
})

# Ephemeral fallback signing key when NEXORA_DECISION_SECRET / NEXORA_AUTH_SECRET
# are not configured. Never logged or exposed.
_DECISION_EPHEMERAL_KEY: bytes = secrets.token_bytes(32)


class CriticalSecurityPolicy(BaseModel):
    """Trusted server-side security policy controlling CRITICAL operation execution."""

    allow_critical_execution: bool = False
    allowed_modules: frozenset[str] = frozenset()
    allowed_actions: frozenset[str] = frozenset()
    require_distinct_approver: bool = True
    deny_critical_data_sensitivity: bool = True


def get_configured_critical_policy(
    policy_override: Optional[CriticalSecurityPolicy] = None,
) -> CriticalSecurityPolicy:
    """Resolve trusted server-side CRITICAL execution policy (never from client input)."""
    if policy_override is not None:
        return policy_override

    enabled = os.getenv("NEXORA_CRITICAL_EXECUTION_ENABLED", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    raw_modules = os.getenv("NEXORA_CRITICAL_ALLOWED_MODULES", "")
    raw_actions = os.getenv("NEXORA_CRITICAL_ALLOWED_ACTIONS", "")
    allowed_modules = frozenset(
        item.strip() for item in raw_modules.split(",") if item.strip()
    )
    allowed_actions = frozenset(
        item.strip().upper() for item in raw_actions.split(",") if item.strip()
    )
    return CriticalSecurityPolicy(
        allow_critical_execution=enabled,
        allowed_modules=allowed_modules,
        allowed_actions=allowed_actions,
    )


class FinalDecision(str, Enum):
    PROCEED = "PROCEED"
    REQUEST_APPROVAL = "REQUEST_APPROVAL"
    REJECT = "REJECT"
    BLOCK = "BLOCK"


class AuthorizationStatus(str, Enum):
    AUTHORIZED = "AUTHORIZED"
    UNAUTHORIZED = "UNAUTHORIZED"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    ENHANCED_AUTH_REQUIRED = "ENHANCED_AUTH_REQUIRED"
    UNVERIFIED = "UNVERIFIED"


class DecisionAgentResult(BaseModel):
    # Required structured output fields
    decision: FinalDecision
    decision_reason: str
    risk_level: str
    action_type: str
    authorization_status: AuthorizationStatus
    approval_required: bool
    approval_status: str
    execution_allowed: bool
    recommended_action: str
    policy_violations: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    decision_timestamp: str

    # Governance, integrity, and audit fields
    success: bool = True
    decision_id: str
    module: Optional[str] = None
    conflicts_detected: list[str] = Field(default_factory=list)
    decision_factors: dict[str, Any] = Field(default_factory=dict)
    decision_proof: Optional[str] = None
    approval_request_proof: Optional[str] = None
    audit_logged: bool = False
    audit_status: str = "NOT_ATTEMPTED"
    audit_error: Optional[str] = None


# ---------------------------------------------------------------------------
# Cryptographic Decision Integrity Helpers
# ---------------------------------------------------------------------------

def _get_decision_signing_key() -> bytes:
    configured = (
        os.getenv("NEXORA_DECISION_SECRET", "").strip()
        or os.getenv("NEXORA_AUTH_SECRET", "").strip()
    )
    if configured:
        return hashlib.sha256(f"decision:{configured}".encode("utf-8")).digest()
    return _DECISION_EPHEMERAL_KEY


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode((encoded + padding).encode("ascii"))


def _sign_decision_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    body = _b64url_encode(raw)
    sig = hmac.new(
        _get_decision_signing_key(), body.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{body}.{_b64url_encode(sig)}"


def _verify_signed_decision_payload(token: str) -> Optional[dict[str, Any]]:
    if not isinstance(token, str) or "." not in token:
        return None
    parts = token.strip().split(".")
    if len(parts) != 2:
        return None
    body, sig_b64 = parts
    try:
        expected_sig = hmac.new(
            _get_decision_signing_key(), body.encode("ascii"), hashlib.sha256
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


def _sign_decision_result(
    *,
    decision_id: str,
    command: str,
    decision: FinalDecision,
    risk_level: str,
    action_type: str,
    authorization_status: AuthorizationStatus,
    approval_required: bool,
    approval_status: str,
    execution_allowed: bool,
    principal_id: Optional[str],
    risk_assessment_id: Optional[str],
    audit_logged: bool,
    sensitive_operation: bool,
) -> str:
    return _sign_decision_payload(
        {
            "typ": "final_decision",
            "decision_id": decision_id,
            "cmd_digest": compute_command_digest(command),
            "decision": decision.value,
            "risk_level": risk_level,
            "action_type": action_type,
            "authorization_status": authorization_status.value,
            "approval_required": bool(approval_required),
            "approval_status": approval_status,
            "execution_allowed": bool(execution_allowed),
            "principal_id": principal_id,
            "risk_assessment_id": risk_assessment_id,
            "audit_logged": bool(audit_logged),
            "sensitive_operation": bool(sensitive_operation),
            "exp": int(datetime.now(timezone.utc).timestamp()) + 1800,
        }
    )


def verify_decision_result_proof(decision_data: dict[str, Any], command: str) -> bool:
    """Verify cryptographic integrity and policy invariants of a DecisionAgentResult."""
    if not isinstance(decision_data, dict):
        return False

    proof = decision_data.get("decision_proof")
    payload = _verify_signed_decision_payload(proof) if isinstance(proof, str) else None
    if not payload or payload.get("typ") != "final_decision":
        return False

    fields_match = (
        payload.get("decision_id") == decision_data.get("decision_id")
        and hmac.compare_digest(
            str(payload.get("cmd_digest", "")),
            compute_command_digest(command),
        )
        and payload.get("decision") == decision_data.get("decision")
        and payload.get("risk_level") == decision_data.get("risk_level")
        and payload.get("action_type") == decision_data.get("action_type")
        and payload.get("authorization_status") == decision_data.get("authorization_status")
        and payload.get("approval_required") is decision_data.get("approval_required")
        and payload.get("approval_status") == decision_data.get("approval_status")
        and payload.get("execution_allowed") is decision_data.get("execution_allowed")
        and payload.get("audit_logged") is decision_data.get("audit_logged")
    )
    if not fields_match:
        return False

    # Enforce strict execution invariants even against valid signatures.
    if (
        decision_data.get("decision") != FinalDecision.PROCEED.value
        or decision_data.get("execution_allowed") is not True
        or decision_data.get("authorization_status") != AuthorizationStatus.AUTHORIZED.value
    ):
        return False

    factors = decision_data.get("decision_factors") or {}
    sensitive = _is_sensitive_operation(
        risk_level=str(decision_data.get("risk_level", "")),
        action_type=str(decision_data.get("action_type", "")),
        data_sensitivity=factors.get("data_sensitivity"),
        approval_required=bool(decision_data.get("approval_required")),
    )
    if sensitive or payload.get("sensitive_operation") is True:
        if decision_data.get("audit_logged") is not True or payload.get("audit_logged") is not True:
            return False

    risk_level = decision_data.get("risk_level")
    if risk_level == RiskLevel.HIGH.value:
        if (
            decision_data.get("approval_required") is not True
            or decision_data.get("approval_status") != "APPROVED"
        ):
            return False

    if risk_level == RiskLevel.CRITICAL.value:
        if (
            decision_data.get("approval_required") is not True
            or decision_data.get("approval_status") != "APPROVED"
            or factors.get("enhanced_authorization_verified") is not True
            or factors.get("critical_policy_permitted") is not True
        ):
            return False

    return True


def _sign_approval_eligibility_proof(
    *,
    decision_id: str,
    command: str,
    decision: FinalDecision,
    risk_level: str,
    action_type: str,
    authorization_status: AuthorizationStatus,
    principal_id: Optional[str],
    risk_assessment_id: Optional[str],
    module: Optional[str],
    audit_logged: bool,
    eligible_for_critical_approval: bool,
) -> str:
    return _sign_decision_payload(
        {
            "typ": "approval_eligibility",
            "decision_id": decision_id,
            "cmd_digest": compute_command_digest(command),
            "decision": decision.value,
            "risk_level": risk_level,
            "action_type": action_type,
            "authorization_status": authorization_status.value,
            "principal_id": principal_id,
            "risk_assessment_id": risk_assessment_id,
            "module": module,
            "audit_logged": bool(audit_logged),
            "eligible_for_critical_approval": bool(eligible_for_critical_approval),
            "exp": int(datetime.now(timezone.utc).timestamp()) + 1800,
        }
    )


def verify_decision_approval_proof(decision_data: dict[str, Any], command: str) -> bool:
    """
    Verify that a DecisionAgentResult genuinely originated from the backend Decision Agent
    and is eligible for Human Approval Agent processing (PROCEED, REQUEST_APPROVAL, or
    policy+enhanced-auth-eligible CRITICAL awaiting human approval).
    """
    if not isinstance(decision_data, dict):
        return False

    # Already-valid PROCEED proof is also valid approval context.
    if verify_decision_result_proof(decision_data, command):
        return True

    proof = decision_data.get("approval_request_proof")
    payload = _verify_signed_decision_payload(proof) if isinstance(proof, str) else None
    if not payload or payload.get("typ") != "approval_eligibility":
        return False

    factors = decision_data.get("decision_factors") or {}
    fields_match = (
        payload.get("decision_id") == decision_data.get("decision_id")
        and hmac.compare_digest(
            str(payload.get("cmd_digest", "")),
            compute_command_digest(command),
        )
        and payload.get("decision") == decision_data.get("decision")
        and payload.get("risk_level") == decision_data.get("risk_level")
        and payload.get("action_type") == decision_data.get("action_type")
        and payload.get("authorization_status") == decision_data.get("authorization_status")
        and payload.get("module") == decision_data.get("module")
        and payload.get("principal_id") == factors.get("principal_id")
        and payload.get("risk_assessment_id") == factors.get("risk_assessment_id")
        and payload.get("audit_logged") is decision_data.get("audit_logged")
    )
    if not fields_match:
        return False

    if decision_data.get("authorization_status") != AuthorizationStatus.AUTHORIZED.value:
        return False

    sensitive = _is_sensitive_operation(
        risk_level=str(decision_data.get("risk_level", "")),
        action_type=str(decision_data.get("action_type", "")),
        data_sensitivity=factors.get("data_sensitivity"),
        approval_required=bool(decision_data.get("approval_required")),
    )
    if sensitive and decision_data.get("audit_logged") is not True:
        return False

    dec_val = decision_data.get("decision")
    if dec_val == FinalDecision.REQUEST_APPROVAL.value:
        return True

    if dec_val == FinalDecision.BLOCK.value and decision_data.get("risk_level") == RiskLevel.CRITICAL.value:
        return (
            payload.get("eligible_for_critical_approval") is True
            and factors.get("eligible_for_critical_approval") is True
            and factors.get("critical_policy_permitted") is True
            and factors.get("enhanced_authorization_verified") is True
        )

    return False


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------

def _is_sensitive_operation(
    *,
    risk_level: str,
    action_type: str,
    data_sensitivity: Optional[str],
    approval_required: bool,
) -> bool:
    """Return True whenever mandatory audit persistence is required before execution."""
    return (
        risk_level in {RiskLevel.MEDIUM.value, RiskLevel.HIGH.value, RiskLevel.CRITICAL.value}
        or action_type in {ActionType.CREATE.value, ActionType.UPDATE.value, ActionType.DELETE.value}
        or (data_sensitivity in {SensitivityLevel.MEDIUM.value, SensitivityLevel.HIGH.value, SensitivityLevel.CRITICAL.value})
        or approval_required
    )


def _is_critical_operation_permitted_by_policy(
    *,
    policy: CriticalSecurityPolicy,
    nlu_result: NLUResult,
    capability_result: CapabilityResult,
    risk_result: RiskDecisionResult,
) -> tuple[bool, str]:
    """Check whether the trusted server-side policy explicitly permits this CRITICAL action."""
    if (
        policy.deny_critical_data_sensitivity
        and risk_result.risk_factors.data_sensitivity == SensitivityLevel.CRITICAL
    ):
        return (
            False,
            "Configured security policy prohibits operations on CRITICAL-sensitivity security or system data.",
        )

    if (
        not capability_result.supported
        or nlu_result.domain != "EDUCATION"
        or nlu_result.module not in SUPPORTED_MODULES
    ):
        return (
            False,
            "Configured security policy prohibits CRITICAL operations outside supported educational modules.",
        )

    if not policy.allow_critical_execution:
        return (
            False,
            "Configured security policy disables CRITICAL operation execution by default.",
        )

    if nlu_result.module not in policy.allowed_modules:
        return (
            False,
            f"Configured security policy does not permit CRITICAL execution for module '{nlu_result.module}'.",
        )

    if risk_result.action_type.value not in policy.allowed_actions:
        return (
            False,
            f"Configured security policy does not permit CRITICAL {risk_result.action_type.value} operations.",
        )

    return True, "Explicitly permitted by configured CRITICAL security policy."


def _detect_untrusted_claims(untrusted_context: Optional[dict[str, Any]]) -> bool:
    if not isinstance(untrusted_context, dict) or not untrusted_context:
        return False
    return any(
        key in untrusted_context and untrusted_context[key] is not None
        for key in DECISION_UNTRUSTED_KEYS
    )


def _persist_decision_audit(audit_doc: dict[str, Any]) -> tuple[bool, str, Optional[str]]:
    """Record decision audit trail in MongoDB without blocking processing."""
    try:
        with pymongo.timeout(2.0):
            database[DECISION_AUDIT_COLLECTION].insert_one(audit_doc)
        return True, "RECORDED", None
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error(
            "Decision audit persistence failed for %s: %s",
            audit_doc.get("decision_id"),
            err_name,
        )
        return False, "FAILED", f"Decision audit logging failed ({err_name})"


def _collect_missing_information(
    nlu_result: Optional[NLUResult],
    capability_result: Optional[CapabilityResult],
    planning_result: Optional[PlanningResult],
    risk_result: Optional[RiskDecisionResult],
) -> list[str]:
    missing: list[str] = []
    if nlu_result is None:
        missing.append("nlu_result")
    else:
        for item in nlu_result.missing_information:
            if item not in missing:
                missing.append(item)

    if capability_result is None:
        missing.append("capability_result")
    elif capability_result.supported and planning_result is None:
        missing.append("planning_result")

    if risk_result is None:
        missing.append("risk_result")

    return missing


def _detect_conflicts(
    *,
    effective_command: str,
    nlu_result: NLUResult,
    capability_result: CapabilityResult,
    planning_result: Optional[PlanningResult],
    risk_result: RiskDecisionResult,
    principal_authenticated: bool,
    principal_id: Optional[str],
    missing_perms: list[str],
    approval_ok: bool,
    approver_id: Optional[str],
    require_distinct_approver: bool,
    enhanced_ok: bool,
    approval_result: Optional[Any],
    untrusted_claims_present: bool,
) -> list[str]:
    conflicts: list[str] = []
    risk_dict = risk_result.model_dump(mode="json")

    if capability_result.supported:
        if nlu_result.domain != "EDUCATION":
            conflicts.append("Capability marked supported despite non-education domain.")
        if nlu_result.module not in SUPPORTED_MODULES:
            conflicts.append("Capability marked supported for an unsupported module.")
        if not nlu_result.requires_workflow:
            conflicts.append("Capability marked supported while NLU requires_workflow is false.")
    elif risk_result.execution_allowed:
        conflicts.append("Risk assessment allowed execution for an unsupported capability.")

    if planning_result is not None and nlu_result.module != planning_result.module:
        conflicts.append(
            f"Module mismatch between NLU ({nlu_result.module}) and Planning ({planning_result.module})."
        )

    if risk_result.execution_allowed and not verify_decision_proof(risk_dict, effective_command):
        conflicts.append(
            "Risk Assessment execution_allowed=True failed backend cryptographic proof verification."
        )

    if risk_result.decision == DecisionStatus.BLOCKED and risk_result.execution_allowed:
        conflicts.append("Conflicting Risk Assessment state: decision=BLOCKED with execution_allowed=True.")

    if risk_result.decision == DecisionStatus.REVIEW_REQUIRED and risk_result.execution_allowed:
        conflicts.append(
            "Conflicting Risk Assessment state: decision=REVIEW_REQUIRED with execution_allowed=True."
        )

    if risk_result.requires_approval and risk_result.execution_allowed and not approval_ok:
        conflicts.append(
            "Conflicting approval state: Risk Assessment requires approval but no valid backend approval token verified."
        )

    if risk_result.risk_level == RiskLevel.HIGH and risk_result.execution_allowed and not approval_ok:
        conflicts.append("HIGH risk operation allowed execution without verified backend approval.")

    if risk_result.risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL} and not risk_result.requires_approval:
        conflicts.append(
            f"Conflicting Risk Assessment state: {risk_result.risk_level.value} risk must require approval."
        )

    if risk_result.action_type == ActionType.DELETE and risk_result.risk_level in {RiskLevel.LOW, RiskLevel.MEDIUM}:
        conflicts.append(
            f"Conflicting Risk Assessment state: DELETE operation downgraded to {risk_result.risk_level.value}."
        )

    if risk_result.risk_level == RiskLevel.CRITICAL and risk_result.execution_allowed:
        if not enhanced_ok or not approval_ok:
            conflicts.append(
                "CRITICAL risk operation allowed execution without verified enhanced authorization and approval."
            )

    if risk_result.risk_factors.user_authorized:
        if not principal_authenticated:
            conflicts.append(
                "Conflicting authorization: Risk Assessment claims user_authorized=True but backend auth token is missing or invalid."
            )
        elif principal_id != risk_result.risk_factors.principal_id:
            conflicts.append(
                "Conflicting principal identity between Risk Assessment and verified backend auth token."
            )
        elif missing_perms:
            conflicts.append(
                "Conflicting permissions: Risk Assessment claims authorized but principal lacks required permissions."
            )

    if risk_result.risk_factors.approval_verified and not approval_ok:
        conflicts.append(
            "Conflicting approval state: Risk Assessment claims approval_verified=True without valid backend approval."
        )

    if (
        require_distinct_approver
        and approval_ok
        and approver_id
        and principal_id
        and approver_id == principal_id
        and risk_result.risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL}
    ):
        conflicts.append(
            "Separation-of-duties violation: requester and approver cannot be the same user."
        )

    if risk_result.risk_factors.enhanced_authorization_verified and not enhanced_ok:
        conflicts.append(
            "Conflicting enhanced authorization state: Risk Assessment claims verified without valid backend token."
        )

    if approval_result is not None:
        app_status = getattr(approval_result, "approval_status", None)
        app_status_val = app_status.value if hasattr(app_status, "value") else app_status
        if app_status_val == "REJECTED" and risk_result.execution_allowed:
            conflicts.append("Approval Agent rejected operation while Risk Assessment allowed execution.")
        if app_status_val == "APPROVED" and not approval_ok:
            conflicts.append("Approval Agent status is APPROVED without valid backend approval verification.")

    if untrusted_claims_present or risk_result.risk_factors.untrusted_claims_ignored:
        conflicts.append("Untrusted user-supplied role or approval claims were detected and ignored.")

    return conflicts


def _build_and_audit_result(
    *,
    decision_id: str,
    decision_timestamp: str,
    effective_command: str,
    decision: FinalDecision,
    decision_reason: str,
    risk_level: str,
    action_type: str,
    authorization_status: AuthorizationStatus,
    approval_required: bool,
    approval_status: str,
    execution_allowed: bool,
    recommended_action: str,
    policy_violations: list[str],
    missing_information: list[str],
    conflicts_detected: list[str],
    module: Optional[str],
    principal_id: Optional[str],
    principal_role: Optional[str],
    risk_assessment_id: Optional[str],
    decision_factors: dict[str, Any],
    success: bool = True,
) -> DecisionAgentResult:
    sensitive_operation = _is_sensitive_operation(
        risk_level=risk_level,
        action_type=action_type,
        data_sensitivity=decision_factors.get("data_sensitivity"),
        approval_required=approval_required,
    )
    decision_factors = {**decision_factors, "sensitive_operation": sensitive_operation}

    audit_doc = {
        "decision_id": decision_id,
        "decision_timestamp": decision_timestamp,
        "command_digest": compute_command_digest(effective_command),
        "module": module,
        "decision": decision.value,
        "decision_reason": decision_reason,
        "risk_level": risk_level,
        "action_type": action_type,
        "authorization_status": authorization_status.value,
        "approval_required": approval_required,
        "approval_status": approval_status,
        "execution_allowed": execution_allowed,
        "recommended_action": recommended_action,
        "policy_violations": policy_violations,
        "missing_information": missing_information,
        "conflicts_detected": conflicts_detected,
        "principal_id": principal_id,
        "principal_role": principal_role,
        "risk_assessment_id": risk_assessment_id,
        "sensitive_operation": sensitive_operation,
        "audit_status": "RECORDED",
    }

    audit_logged, audit_status, audit_error = _persist_decision_audit(audit_doc)

    # Mandatory audit enforcement: sensitive operations fail closed if audit persistence fails.
    if (
        decision == FinalDecision.PROCEED
        and execution_allowed
        and sensitive_operation
        and not audit_logged
    ):
        logger.error(
            "Decision %s blocked: mandatory audit logging failed for sensitive %s %s operation.",
            decision_id,
            risk_level,
            action_type,
        )
        decision = FinalDecision.BLOCK
        execution_allowed = False
        decision_reason = (
            "Execution blocked under fail-closed policy: mandatory audit persistence failed "
            "for this sensitive operation."
        )
        recommended_action = (
            "Restore MongoDB audit logging availability and resubmit before attempting execution."
        )
        policy_violations = [
            *policy_violations,
            "Mandatory decision audit persistence failed for sensitive operation.",
        ]
        conflicts_detected = [
            *conflicts_detected,
            "Sensitive operation blocked because audit trail persistence failed.",
        ]

    proof = (
        _sign_decision_result(
            decision_id=decision_id,
            command=effective_command,
            decision=decision,
            risk_level=risk_level,
            action_type=action_type,
            authorization_status=authorization_status,
            approval_required=approval_required,
            approval_status=approval_status,
            execution_allowed=execution_allowed,
            principal_id=principal_id,
            risk_assessment_id=risk_assessment_id,
            audit_logged=audit_logged,
            sensitive_operation=sensitive_operation,
        )
        if execution_allowed and decision == FinalDecision.PROCEED
        else None
    )

    eligible_for_approval_proof = (
        (not sensitive_operation or audit_logged)
        and authorization_status == AuthorizationStatus.AUTHORIZED
        and (
            (decision == FinalDecision.PROCEED and execution_allowed)
            or decision == FinalDecision.REQUEST_APPROVAL
            or (
                decision == FinalDecision.BLOCK
                and risk_level == RiskLevel.CRITICAL.value
                and decision_factors.get("eligible_for_critical_approval") is True
            )
        )
    )
    approval_request_proof = (
        _sign_approval_eligibility_proof(
            decision_id=decision_id,
            command=effective_command,
            decision=decision,
            risk_level=risk_level,
            action_type=action_type,
            authorization_status=authorization_status,
            principal_id=principal_id,
            risk_assessment_id=risk_assessment_id,
            module=module,
            audit_logged=audit_logged,
            eligible_for_critical_approval=bool(
                decision_factors.get("eligible_for_critical_approval")
            ),
        )
        if eligible_for_approval_proof
        else None
    )

    logger.info(
        "Decision %s completed: decision=%s risk=%s action=%s auth=%s allowed=%s audit=%s",
        decision_id,
        decision.value,
        risk_level,
        action_type,
        authorization_status.value,
        execution_allowed,
        audit_status,
    )

    return DecisionAgentResult(
        decision=decision,
        decision_reason=decision_reason,
        risk_level=risk_level,
        action_type=action_type,
        authorization_status=authorization_status,
        approval_required=approval_required,
        approval_status=approval_status,
        execution_allowed=execution_allowed,
        recommended_action=recommended_action,
        policy_violations=policy_violations,
        missing_information=missing_information,
        decision_timestamp=decision_timestamp,
        success=success,
        decision_id=decision_id,
        module=module,
        conflicts_detected=conflicts_detected,
        decision_factors=decision_factors,
        decision_proof=proof,
        approval_request_proof=approval_request_proof,
        audit_logged=audit_logged,
        audit_status=audit_status,
        audit_error=audit_error,
    )


# ---------------------------------------------------------------------------
# Primary Decision Agent Entrypoint
# ---------------------------------------------------------------------------

def evaluate_decision(
    nlu_result: Optional[NLUResult],
    capability_result: Optional[CapabilityResult],
    planning_result: Optional[PlanningResult],
    risk_result: Optional[RiskDecisionResult],
    *,
    command: Optional[str] = None,
    auth_token: Optional[str] = None,
    approval_token: Optional[str] = None,
    enhanced_auth_token: Optional[str] = None,
    approval_result: Optional[Any] = None,
    untrusted_context: Optional[dict[str, Any]] = None,
    critical_policy: Optional[CriticalSecurityPolicy] = None,
) -> DecisionAgentResult:
    """
    Evaluate outputs from NLU, Capability Validation, Planning, and Risk Assessment
    Agents together with trusted backend authorization checks to produce a final,
    auditable, cryptographically signed workflow decision before execution.
    """
    decision_id = f"DEC-{uuid4().hex[:10].upper()}"
    decision_timestamp = datetime.now(timezone.utc).isoformat()
    effective_command = (
        command
        or (nlu_result.intent if isinstance(nlu_result, NLUResult) else "")
        or ""
    ).strip()

    try:
        missing_info = _collect_missing_information(
            nlu_result, capability_result, planning_result, risk_result
        )

        # 1. Fail safely if Risk Assessment Agent failed or is missing.
        if (
            not isinstance(risk_result, RiskDecisionResult)
            or risk_result.success is not True
        ):
            risk_level_str = (
                risk_result.risk_level.value
                if isinstance(risk_result, RiskDecisionResult)
                else RiskLevel.CRITICAL.value
            )
            action_str = (
                risk_result.action_type.value
                if isinstance(risk_result, RiskDecisionResult)
                else ActionType.READ.value
            )
            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.BLOCK,
                decision_reason=(
                    "Risk Assessment Agent failed or produced no valid assessment. "
                    "Blocking execution under fail-safe security policy."
                ),
                risk_level=risk_level_str,
                action_type=action_str,
                authorization_status=AuthorizationStatus.UNVERIFIED,
                approval_required=True,
                approval_status="REJECTED",
                execution_allowed=False,
                recommended_action=(
                    "Do not execute. Re-run Risk Assessment and verify system health."
                ),
                policy_violations=["Risk Assessment Agent unavailable or failed."],
                missing_information=missing_info,
                conflicts_detected=[],
                module=nlu_result.module if isinstance(nlu_result, NLUResult) else None,
                principal_id=None,
                principal_role=None,
                risk_assessment_id=(
                    risk_result.assessment_id
                    if isinstance(risk_result, RiskDecisionResult)
                    else None
                ),
                decision_factors={"fail_safe": True},
                success=False,
            )

        # 2. Fail safely if NLU or Capability Validation is missing.
        if not isinstance(nlu_result, NLUResult) or not isinstance(
            capability_result, CapabilityResult
        ):
            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.BLOCK,
                decision_reason=(
                    "Missing NLU or Capability Validation output. "
                    "Cannot verify operation context safely."
                ),
                risk_level=risk_result.risk_level.value,
                action_type=risk_result.action_type.value,
                authorization_status=AuthorizationStatus.UNVERIFIED,
                approval_required=True,
                approval_status="REJECTED",
                execution_allowed=False,
                recommended_action="Run complete NLU and Capability Validation before decision.",
                policy_violations=["Upstream validation outputs are incomplete."],
                missing_information=missing_info,
                conflicts_detected=[],
                module=nlu_result.module if isinstance(nlu_result, NLUResult) else None,
                principal_id=None,
                principal_role=None,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors={"upstream_incomplete": True},
                success=False,
            )

        resolved_critical_policy = get_configured_critical_policy(critical_policy)

        # 3. Independently verify trusted backend auth, approval, and enhanced auth.
        untrusted_claims_present = _detect_untrusted_claims(untrusted_context)
        principal = verify_backend_auth_token(auth_token)
        req_perms = _required_permissions(
            nlu_result.module,
            risk_result.action_type,
            risk_result.risk_factors.operation_scope,
        )
        if (
            risk_result.risk_level == RiskLevel.CRITICAL
            and "enhanced:authorization" not in req_perms
        ):
            req_perms.append("enhanced:authorization")

        principal_perms = set(principal.permissions)
        missing_perms = [p for p in req_perms if p not in principal_perms]
        user_authorized = principal.authenticated and not missing_perms

        approval_ok, approval_id, approver_id, approval_err = verify_approval_token(
            approval_token,
            effective_command,
            module=nlu_result.module,
            action_type=risk_result.action_type,
        )
        enhanced_ok, enhanced_auth_id, enhanced_err = verify_enhanced_auth_token(
            enhanced_auth_token,
            effective_command,
        )

        # Determine authorization status from trusted backend verification.
        if not principal.authenticated:
            auth_status = AuthorizationStatus.UNAUTHENTICATED
        elif missing_perms:
            if (
                risk_result.risk_level == RiskLevel.CRITICAL
                and missing_perms == ["enhanced:authorization"]
                and not enhanced_ok
            ):
                auth_status = AuthorizationStatus.ENHANCED_AUTH_REQUIRED
            else:
                auth_status = AuthorizationStatus.UNAUTHORIZED
        elif risk_result.risk_level == RiskLevel.CRITICAL and not enhanced_ok:
            auth_status = AuthorizationStatus.ENHANCED_AUTH_REQUIRED
        else:
            auth_status = AuthorizationStatus.AUTHORIZED

        # Collect policy violations and conflicts.
        policy_violations = list(risk_result.risk_factors.policy_violations)
        if approval_err and approval_err not in policy_violations:
            policy_violations.append(approval_err)
        if enhanced_err and enhanced_err not in policy_violations:
            policy_violations.append(enhanced_err)
        if missing_perms:
            perm_msg = "Missing required backend permissions: " + ", ".join(missing_perms)
            if perm_msg not in policy_violations:
                policy_violations.append(perm_msg)
        if untrusted_claims_present or risk_result.risk_factors.untrusted_claims_ignored:
            claim_msg = "Untrusted user-supplied role or approval claims were ignored."
            if claim_msg not in policy_violations:
                policy_violations.append(claim_msg)

        conflicts = _detect_conflicts(
            effective_command=effective_command,
            nlu_result=nlu_result,
            capability_result=capability_result,
            planning_result=planning_result,
            risk_result=risk_result,
            principal_authenticated=principal.authenticated,
            principal_id=principal.user_id,
            missing_perms=missing_perms,
            approval_ok=approval_ok,
            approver_id=approver_id,
            require_distinct_approver=resolved_critical_policy.require_distinct_approver,
            enhanced_ok=enhanced_ok,
            approval_result=approval_result,
            untrusted_claims_present=untrusted_claims_present,
        )

        factors_summary: dict[str, Any] = {
            "risk_assessment_id": risk_result.assessment_id,
            "data_sensitivity": risk_result.risk_factors.data_sensitivity.value,
            "operation_scope": risk_result.risk_factors.operation_scope.value,
            "impact": risk_result.impact.value,
            "reversibility": risk_result.reversibility.value,
            "principal_id": principal.user_id,
            "principal_role": principal.role,
            "auth_source": principal.auth_source,
            "required_permissions": req_perms,
            "missing_permissions": missing_perms,
            "approval_verified": approval_ok,
            "approval_id": approval_id,
            "approver_id": approver_id,
            "enhanced_authorization_verified": enhanced_ok,
            "enhanced_auth_id": enhanced_auth_id,
            "risk_recommended_action": risk_result.recommended_action,
            "capability_status": capability_result.status.value,
            "planning_steps": planning_result.total_steps if planning_result else 0,
        }

        risk_level_val = risk_result.risk_level.value
        action_val = risk_result.action_type.value

        # Separate non-security conflicts from untrusted-claims notice when evaluating block conditions.
        security_conflicts = [
            c
            for c in conflicts
            if c != "Untrusted user-supplied role or approval claims were detected and ignored."
        ]

        # 4. Security / Forged / Conflicting Info Gate -> BLOCK.
        if security_conflicts or approval_err or enhanced_err:
            details = "; ".join(security_conflicts or ([approval_err] if approval_err else []) + ([enhanced_err] if enhanced_err else []))
            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.BLOCK,
                decision_reason=(
                    f"Blocked due to conflicting or invalid security verification: {details}"
                ),
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=auth_status,
                approval_required=True,
                approval_status="REJECTED",
                execution_allowed=False,
                recommended_action=(
                    "Block execution and require fresh backend authentication and verification."
                ),
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        # 5. CRITICAL Risk Policy (never override CRITICAL restriction).
        if risk_result.risk_level == RiskLevel.CRITICAL:
            critical_policy_permitted, critical_policy_reason = (
                _is_critical_operation_permitted_by_policy(
                    policy=resolved_critical_policy,
                    nlu_result=nlu_result,
                    capability_result=capability_result,
                    risk_result=risk_result,
                )
            )
            factors_summary["critical_policy_permitted"] = critical_policy_permitted
            factors_summary["critical_policy_reason"] = critical_policy_reason

            if not critical_policy_permitted and critical_policy_reason not in policy_violations:
                policy_violations.append(critical_policy_reason)

            can_proceed_critical = (
                critical_policy_permitted
                and capability_result.supported
                and planning_result is not None
                and user_authorized
                and enhanced_ok
                and approval_ok
                and not missing_info
                and not risk_result.risk_factors.policy_violations
                and risk_result.execution_allowed
                and risk_result.decision == DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
                and not (untrusted_claims_present or risk_result.risk_factors.untrusted_claims_ignored)
            )
            if can_proceed_critical:
                return _build_and_audit_result(
                    decision_id=decision_id,
                    decision_timestamp=decision_timestamp,
                    effective_command=effective_command,
                    decision=FinalDecision.PROCEED,
                    decision_reason=(
                        "CRITICAL operation authorized: explicitly permitted by configured policy, "
                        "and backend role permissions, command-bound enhanced authorization, and "
                        "distinct verified human approval all succeeded."
                    ),
                    risk_level=risk_level_val,
                    action_type=action_val,
                    authorization_status=AuthorizationStatus.AUTHORIZED,
                    approval_required=True,
                    approval_status="APPROVED",
                    execution_allowed=True,
                    recommended_action="Proceed with strictly audited execution via authorized agent.",
                    policy_violations=policy_violations,
                    missing_information=missing_info,
                    conflicts_detected=conflicts,
                    module=nlu_result.module,
                    principal_id=principal.user_id,
                    principal_role=principal.role,
                    risk_assessment_id=risk_result.assessment_id,
                    decision_factors=factors_summary,
                )

            factors_summary["eligible_for_critical_approval"] = bool(
                critical_policy_permitted
                and capability_result.supported
                and planning_result is not None
                and user_authorized
                and enhanced_ok
                and not approval_ok
                and not missing_info
                and not risk_result.risk_factors.policy_violations
                and not (untrusted_claims_present or risk_result.risk_factors.untrusted_claims_ignored)
            )
            block_reason = (
                f"CRITICAL {action_val} operation blocked: {critical_policy_reason}"
                if not critical_policy_permitted
                else (
                    "CRITICAL risk operation blocked by default. Automatic execution is prohibited; "
                    "verified backend permissions, enhanced authorization, and explicit verified "
                    "human approval are all required."
                )
            )
            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.BLOCK,
                decision_reason=block_reason,
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=auth_status,
                approval_required=True,
                approval_status="APPROVED" if approval_ok else "PENDING",
                execution_allowed=False,
                recommended_action=(
                    "Hold operation as BLOCKED. Ensure configured policy permits the action and "
                    "obtain enhanced authorization plus explicit verified approval."
                ),
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        # 6. Untrusted spoofed approval claims on HIGH-risk operations -> BLOCK.
        if (
            risk_result.risk_level == RiskLevel.HIGH
            and (untrusted_claims_present or risk_result.risk_factors.untrusted_claims_ignored)
            and not approval_ok
        ):
            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.BLOCK,
                decision_reason=(
                    "Blocked HIGH-risk operation because untrusted client role or approval flags "
                    "were submitted instead of verified backend authorization/approval."
                ),
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=auth_status,
                approval_required=True,
                approval_status="REJECTED",
                execution_allowed=False,
                recommended_action="Reject spoofed claims and initiate genuine backend approval workflow.",
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        # 7. Capability Unsupported / Clarification Checks.
        if not capability_result.supported:
            if capability_result.status == CapabilityStatus.NEEDS_CLARIFICATION or missing_info:
                return _build_and_audit_result(
                    decision_id=decision_id,
                    decision_timestamp=decision_timestamp,
                    effective_command=effective_command,
                    decision=FinalDecision.REQUEST_APPROVAL,
                    decision_reason=(
                        "Operation cannot proceed because required details are missing: "
                        + (", ".join(missing_info) if missing_info else capability_result.reason)
                    ),
                    risk_level=risk_level_val,
                    action_type=action_val,
                    authorization_status=auth_status,
                    approval_required=True,
                    approval_status="PENDING",
                    execution_allowed=False,
                    recommended_action=(
                        nlu_result.clarification_question
                        or "Provide missing parameters and confirm the request before proceeding."
                    ),
                    policy_violations=policy_violations,
                    missing_information=missing_info,
                    conflicts_detected=conflicts,
                    module=nlu_result.module,
                    principal_id=principal.user_id,
                    principal_role=principal.role,
                    risk_assessment_id=risk_result.assessment_id,
                    decision_factors=factors_summary,
                )

            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.REJECT,
                decision_reason=f"Operation rejected: {capability_result.reason}",
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=auth_status,
                approval_required=False,
                approval_status="REJECTED",
                execution_allowed=False,
                recommended_action=capability_result.assistant_reply,
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        # 8. Unauthorized / Unauthenticated Operations -> REJECT.
        if not user_authorized:
            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.REJECT,
                decision_reason=(
                    "Operation rejected: backend authentication is missing or invalid."
                    if not principal.authenticated
                    else "Operation rejected: verified backend role lacks required permissions ("
                    + ", ".join(missing_perms)
                    + ")."
                ),
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=auth_status,
                approval_required=risk_result.requires_approval,
                approval_status="REJECTED",
                execution_allowed=False,
                recommended_action=(
                    "Authenticate with a valid backend token carrying permissions: "
                    + ", ".join(req_perms)
                ),
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        # 9. HIGH Risk Policy -> Require verified human approval.
        if risk_result.risk_level == RiskLevel.HIGH:
            if (
                approval_ok
                and not missing_info
                and not risk_result.risk_factors.policy_violations
                and risk_result.execution_allowed
                and risk_result.decision == DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
            ):
                return _build_and_audit_result(
                    decision_id=decision_id,
                    decision_timestamp=decision_timestamp,
                    effective_command=effective_command,
                    decision=FinalDecision.PROCEED,
                    decision_reason=(
                        "HIGH-risk operation authorized: backend permissions, policy checks, "
                        "and command-bound human approval verified."
                    ),
                    risk_level=risk_level_val,
                    action_type=action_val,
                    authorization_status=AuthorizationStatus.AUTHORIZED,
                    approval_required=True,
                    approval_status="APPROVED",
                    execution_allowed=True,
                    recommended_action="Proceed with monitored execution via the Human Approval and Execution agents.",
                    policy_violations=policy_violations,
                    missing_information=missing_info,
                    conflicts_detected=conflicts,
                    module=nlu_result.module,
                    principal_id=principal.user_id,
                    principal_role=principal.role,
                    risk_assessment_id=risk_result.assessment_id,
                    decision_factors=factors_summary,
                )

            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.REQUEST_APPROVAL,
                decision_reason=(
                    f"HIGH-risk {action_val} operation ({risk_result.impact.value} impact, "
                    f"{risk_result.reversibility.value}) requires verified human approval before execution."
                ),
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=AuthorizationStatus.AUTHORIZED,
                approval_required=True,
                approval_status="PENDING",
                execution_allowed=False,
                recommended_action="Route to Human Approval Agent and wait for verified administrator approval.",
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        # 10. MEDIUM Risk Policy -> Proceed only when permissions & policy checks pass.
        if risk_result.risk_level == RiskLevel.MEDIUM:
            if (
                not missing_info
                and not risk_result.risk_factors.policy_violations
                and risk_result.execution_allowed
                and risk_result.decision == DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
            ):
                return _build_and_audit_result(
                    decision_id=decision_id,
                    decision_timestamp=decision_timestamp,
                    effective_command=effective_command,
                    decision=FinalDecision.PROCEED,
                    decision_reason=(
                        "MEDIUM-risk operation approved: required backend permissions and "
                        "institutional policy checks passed."
                    ),
                    risk_level=risk_level_val,
                    action_type=action_val,
                    authorization_status=AuthorizationStatus.AUTHORIZED,
                    approval_required=risk_result.requires_approval,
                    approval_status="NOT_REQUIRED",
                    execution_allowed=True,
                    recommended_action="Proceed to execution workflow.",
                    policy_violations=policy_violations,
                    missing_information=missing_info,
                    conflicts_detected=conflicts,
                    module=nlu_result.module,
                    principal_id=principal.user_id,
                    principal_role=principal.role,
                    risk_assessment_id=risk_result.assessment_id,
                    decision_factors=factors_summary,
                )

            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.REQUEST_APPROVAL,
                decision_reason=(
                    "MEDIUM-risk operation requires review because policy or completeness checks did not pass."
                ),
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=AuthorizationStatus.AUTHORIZED,
                approval_required=True,
                approval_status="PENDING",
                execution_allowed=False,
                recommended_action=(
                    "Validate institutional policies, confirm intent/parameters, or obtain administrator approval."
                ),
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        # 11. LOW Risk Policy -> Proceed only when authorization and policy checks pass.
        if (
            not missing_info
            and not risk_result.risk_factors.policy_violations
            and risk_result.execution_allowed
            and risk_result.decision == DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT
        ):
            return _build_and_audit_result(
                decision_id=decision_id,
                decision_timestamp=decision_timestamp,
                effective_command=effective_command,
                decision=FinalDecision.PROCEED,
                decision_reason=(
                    "LOW-risk read operation approved: backend authorization and policy checks passed."
                ),
                risk_level=risk_level_val,
                action_type=action_val,
                authorization_status=AuthorizationStatus.AUTHORIZED,
                approval_required=False,
                approval_status="NOT_REQUIRED",
                execution_allowed=True,
                recommended_action="Proceed to authorized specialized agent execution.",
                policy_violations=policy_violations,
                missing_information=missing_info,
                conflicts_detected=conflicts,
                module=nlu_result.module,
                principal_id=principal.user_id,
                principal_role=principal.role,
                risk_assessment_id=risk_result.assessment_id,
                decision_factors=factors_summary,
            )

        return _build_and_audit_result(
            decision_id=decision_id,
            decision_timestamp=decision_timestamp,
            effective_command=effective_command,
            decision=FinalDecision.REQUEST_APPROVAL,
            decision_reason="Operation paused for review due to pending policy or missing information.",
            risk_level=risk_level_val,
            action_type=action_val,
            authorization_status=auth_status,
            approval_required=True,
            approval_status="PENDING",
            execution_allowed=False,
            recommended_action="Resolve policy violations or missing parameters before proceeding.",
            policy_violations=policy_violations,
            missing_information=missing_info,
            conflicts_detected=conflicts,
            module=nlu_result.module,
            principal_id=principal.user_id,
            principal_role=principal.role,
            risk_assessment_id=risk_result.assessment_id,
            decision_factors=factors_summary,
        )

    except Exception as exc:
        logger.exception("Decision Agent %s failed unexpectedly.", decision_id)
        return _build_and_audit_result(
            decision_id=decision_id,
            decision_timestamp=decision_timestamp,
            effective_command=effective_command,
            decision=FinalDecision.BLOCK,
            decision_reason=f"Decision Agent failed closed due to internal error ({type(exc).__name__}).",
            risk_level=RiskLevel.CRITICAL.value,
            action_type=ActionType.READ.value,
            authorization_status=AuthorizationStatus.UNVERIFIED,
            approval_required=True,
            approval_status="REJECTED",
            execution_allowed=False,
            recommended_action="Execution blocked due to internal decision failure. Escalate to administrator.",
            policy_violations=["Decision Agent internal error triggered fail-closed block."],
            missing_information=[],
            conflicts_detected=[],
            module=nlu_result.module if isinstance(nlu_result, NLUResult) else None,
            principal_id=None,
            principal_role=None,
            risk_assessment_id=(
                risk_result.assessment_id
                if isinstance(risk_result, RiskDecisionResult)
                else None
            ),
            decision_factors={"error": type(exc).__name__},
            success=False,
        )


def make_decision(
    nlu_result: Optional[NLUResult],
    capability_result: Optional[CapabilityResult],
    planning_result: Optional[PlanningResult],
    risk_result: Optional[RiskDecisionResult],
    *,
    command: Optional[str] = None,
    auth_token: Optional[str] = None,
    approval_token: Optional[str] = None,
    enhanced_auth_token: Optional[str] = None,
    approval_result: Optional[Any] = None,
    untrusted_context: Optional[dict[str, Any]] = None,
    critical_policy: Optional[CriticalSecurityPolicy] = None,
) -> DecisionAgentResult:
    """Alias for evaluate_decision."""
    return evaluate_decision(
        nlu_result,
        capability_result,
        planning_result,
        risk_result,
        command=command,
        auth_token=auth_token,
        approval_token=approval_token,
        enhanced_auth_token=enhanced_auth_token,
        approval_result=approval_result,
        untrusted_context=untrusted_context,
        critical_policy=critical_policy,
    )

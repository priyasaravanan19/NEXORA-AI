
import logging
from typing import TypedDict, Optional

from langgraph.graph import StateGraph, END

# Import specialized agents
from app.agents.attendance_agent import search_attendance
from app.agents.admission_agent import search_admissions
from app.agents.examination_agent import search_examinations
from app.agents.student_agent import search_students
from app.agents.scholarship_agent import search_scholarships
from app.agents.faculty_agent import search_faculty, get_faculty

# Import core agents
from app.agents.nlu_agent import analyze_user_command, NLUResult
from app.agents.capability_agent import validate_capability, CapabilityResult, CapabilityStatus
from app.agents.planning_agent import create_execution_plan, PlanningResult
from app.agents.risk_decision_agent import (
    ActionType,
    assess_workflow_risk,
    DecisionStatus,
    RiskDecisionResult,
    RiskLevel,
    verify_approval_token,
    verify_backend_auth_token,
    verify_decision_proof,
    verify_enhanced_auth_token,
)
from app.agents.decision_agent import (
    DecisionAgentResult,
    FinalDecision,
    evaluate_decision,
    verify_decision_result_proof,
)
from app.agents.approval_agent import (
    ApprovalStatus,
    create_approval_request,
    evaluate_approval_requirement,
    resolve_verified_approval_token,
    revalidate_approval_for_execution,
)
from app.agents.document_agent import (
    audit_document_access_denial,
    authorize_document_access,
    get_document,
    process_document,
)
from app.agents.execution_agent import ExecutionStatus, execute_authorized_workflow
from app.agents.verification_agent import VerificationStatus, verify_execution_result

logger = logging.getLogger(__name__)


# ==================================================
# 1. DEFINE WORKFLOW STATE
# ==================================================

class NexoraState(TypedDict, total=False):
    user_command: str
    command_id: Optional[str]
    idempotency_key: Optional[str]
    execution_payload: Optional[dict]
    auth_token: Optional[str]
    approval_id: Optional[str]
    approval_token: Optional[str]
    enhanced_auth_token: Optional[str]
    user_context: Optional[dict]
    document_id: Optional[str]
    document_intelligence_result: Optional[dict]
    pre_snapshot: Optional[dict]
    nlu_result: dict
    capability_result: dict
    planning_result: dict
    risk_result: dict
    decision_result: dict
    approval_result: dict
    execution_result: dict
    verification_result: Optional[dict]
    workflow_status: Optional[str]
    requires_orchestrator_reentry: Optional[bool]
    response: str
    error: Optional[str]


def _resolve_effective_approval_token(state: NexoraState, module: Optional[str] = None) -> Optional[str]:
    if state.get("approval_token"):
        return state.get("approval_token")
    approval_id = state.get("approval_id")
    if not approval_id:
        return None
    principal = verify_backend_auth_token(state.get("auth_token"))
    user_id = principal.user_id if principal.authenticated else None
    return resolve_verified_approval_token(
        approval_id=approval_id,
        command=state.get("user_command", ""),
        user_id=user_id,
        module=module,
    )


# ==================================================
# 2. NLU AGENT NODE
# ==================================================

def nlu_node(state: NexoraState):

    command = state.get("user_command", "").strip()

    if not command:
        return {
            "error": "User command cannot be empty.",
            "response": "Please enter a command."
        }

    try:
        result = analyze_user_command(command)

        return {
            "nlu_result": result.model_dump(mode="json"),
            "response": result.assistant_reply,
            "error": None
        }

    except Exception as e:
        return {
            "workflow_status": "FAILED",
            "error": str(e),
            "response": "Unable to understand the command. Please try again."
        }


# ==================================================
# 3. CAPABILITY VALIDATION NODE
# ==================================================

def capability_node(state: NexoraState):

    nlu_data = state.get("nlu_result")

    if not nlu_data:
        return {
            "workflow_status": "FAILED",
            "error": "NLU result is missing.",
            "response": "Unable to validate the request."
        }

    try:
        nlu_result = NLUResult.model_validate(nlu_data)

        result = validate_capability(nlu_result)

        updates = {
            "capability_result": result.model_dump(mode="json"),
            "response": result.assistant_reply,
        }
        if not result.supported:
            if result.status == CapabilityStatus.NEEDS_CLARIFICATION:
                updates["workflow_status"] = "NEEDS_CLARIFICATION"
            elif result.status == CapabilityStatus.UNSUPPORTED:
                updates["workflow_status"] = "UNSUPPORTED"
            else:
                updates["workflow_status"] = "COMPLETED"

        return updates

    except Exception as e:
        return {
            "workflow_status": "FAILED",
            "error": str(e),
            "response": "Capability validation failed."
        }


def route_after_capability(state: NexoraState):

    result = state.get("capability_result", {})

    if result.get("supported") is True:
        return "planning"

    return END


# ==================================================
# 4. PLANNING AGENT NODE
# ==================================================

def planning_node(state: NexoraState):

    nlu_data = state.get("nlu_result")

    if not nlu_data:
        return {
            "workflow_status": "FAILED",
            "error": "NLU result is missing.",
            "response": "Unable to create execution plan."
        }

    try:
        nlu_result = NLUResult.model_validate(nlu_data)

        result = create_execution_plan(nlu_result)

        return {
            "planning_result": result.model_dump(mode="json"),
            "response": "Execution plan created successfully."
        }

    except Exception as e:
        return {
            "workflow_status": "FAILED",
            "error": str(e),
            "response": "Planning Agent failed to create the execution plan."
        }


# ==================================================
# 4B. DOCUMENT INTELLIGENCE AGENT NODE
# ==================================================

_DOC_INTEL_ACTIONS = frozenset({
    "process_document",
    "analyze_document",
    "analyse_document",
    "upload_and_analyze",
    "extract_document",
    "extract_student_information",
    "validate_document",
    "classify_document",
    "verify_document",
    "check_missing_details",
    "check_missing_fields",
    "inspect_document",
    "process",
    "analyze",
    "analyse",
    "extract",
    "validate",
    "classify",
})


def _resolve_orchestrator_document_id(state: NexoraState) -> Optional[str]:
    explicit_id = state.get("document_id")
    if isinstance(explicit_id, str) and explicit_id.strip():
        return explicit_id.strip()

    nlu_data = state.get("nlu_result")
    if not isinstance(nlu_data, dict):
        return None
    if nlu_data.get("module") != "Document Management":
        return None

    actions = {
        str(a).strip().lower().replace(" ", "_")
        for a in (nlu_data.get("requested_actions") or [])
        if isinstance(a, str) and a.strip()
    }
    if not (actions & _DOC_INTEL_ACTIONS):
        return None

    payload = state.get("execution_payload")
    if isinstance(payload, dict):
        p_id = payload.get("document_id")
        if isinstance(p_id, str) and p_id.strip():
            return p_id.strip()

    for ent in nlu_data.get("entities") or []:
        if isinstance(ent, dict) and str(ent.get("name") or "").strip().lower() == "document_id":
            val = str(ent.get("value") or "").strip()
            if val:
                return val
    return None


def route_after_planning(state: NexoraState):
    if _resolve_orchestrator_document_id(state):
        return "document_intelligence"
    return "risk"


def document_intelligence_node(state: NexoraState):
    doc_id = _resolve_orchestrator_document_id(state)
    if not doc_id:
        return {
            "document_intelligence_result": {
                "success": False,
                "status_code": 400,
                "message": "document_id is required for Document Intelligence processing.",
            },
            "error": "document_id is required.",
            "response": "Document ID is missing for document processing.",
        }

    principal = verify_backend_auth_token(state.get("auth_token"))
    if not principal.authenticated or not principal.user_id:
        return {
            "document_intelligence_result": {
                "success": False,
                "status_code": 401,
                "document_id": doc_id,
                "message": "Backend authentication is required for Document Intelligence processing.",
            },
            "workflow_status": "BLOCKED",
            "error": "Backend authentication required.",
            "response": "Authentication is required before accessing or processing documents.",
        }

    doc_lookup = get_document(doc_id)
    if not doc_lookup.get("success") or not isinstance(doc_lookup.get("document"), dict):
        msg = doc_lookup.get("message") or "Document not found."
        return {
            "document_intelligence_result": {
                "success": False,
                "status_code": 404,
                "document_id": doc_id,
                "message": msg,
            },
            "error": msg,
            "response": msg,
        }

    allowed, deny_reason = authorize_document_access(
        doc_lookup["document"],
        actor_id=principal.user_id,
        actor_role=principal.role,
        actor_permissions=principal.permissions,
        operation="process",
    )
    if not allowed:
        audit_document_access_denial(
            document_id=doc_id,
            actor_id=principal.user_id,
            actor_role=principal.role,
            operation="process",
            reason=deny_reason or "Unauthorized document processing attempt.",
        )
        return {
            "document_intelligence_result": {
                "success": False,
                "status_code": 403,
                "document_id": doc_id,
                "message": deny_reason or "Access denied for document processing.",
            },
            "workflow_status": "BLOCKED",
            "error": deny_reason or "Access denied for document processing.",
            "response": deny_reason or "Access denied for document processing.",
        }

    result = process_document(
        doc_id,
        actor_id=principal.user_id,
        actor_role=principal.role,
        use_ai=True,
    )
    return {
        "document_intelligence_result": result,
        "response": result.get("message") or "Document intelligence processing completed.",
    }


# ==================================================
# 5. RISK AND DECISION AGENT NODE
# ==================================================

def risk_node(state: NexoraState):

    nlu_data = state.get("nlu_result")
    planning_data = state.get("planning_result")

    if not nlu_data:
        return {
            "workflow_status": "BLOCKED",
            "error": "NLU result is missing.",
            "response": "Unable to perform risk assessment."
        }

    try:
        nlu_result = NLUResult.model_validate(nlu_data)
        planning_result = (
            PlanningResult.model_validate(planning_data)
            if planning_data
            else None
        )

        effective_approval_token = _resolve_effective_approval_token(
            state, module=nlu_result.module
        )

        result = assess_workflow_risk(
            nlu_result,
            planning_result,
            command=state.get("user_command"),
            auth_token=state.get("auth_token"),
            approval_token=effective_approval_token,
            enhanced_auth_token=state.get("enhanced_auth_token"),
            untrusted_context=state.get("user_context"),
        )

        return {
            "risk_result": result.model_dump(mode="json"),
            "response": result.risk_reason
        }

    except Exception as e:
        logger.exception("Risk assessment node failed.")
        return {
            "workflow_status": "BLOCKED",
            "error": type(e).__name__,
            "response": "Risk assessment failed."
        }


def route_after_risk(state: NexoraState):

    risk_data = state.get("risk_result")
    if not isinstance(risk_data, dict):
        return END

    if risk_data.get("decision") == DecisionStatus.BLOCKED.value:
        return END

    if (
        risk_data.get("risk_level") == RiskLevel.CRITICAL.value
        and risk_data.get("execution_allowed") is not True
    ):
        return END

    return "approval"


# ==================================================
# 5B. DECISION AGENT NODE
# ==================================================

def decision_node(state: NexoraState):

    nlu_data = state.get("nlu_result")
    capability_data = state.get("capability_result")
    planning_data = state.get("planning_result")
    risk_data = state.get("risk_result")

    def _safe_validate(model_cls, raw):
        if not raw:
            return None
        try:
            return model_cls.model_validate(raw)
        except Exception:
            return None

    nlu_result = _safe_validate(NLUResult, nlu_data)
    capability_result = _safe_validate(CapabilityResult, capability_data)
    planning_result = _safe_validate(PlanningResult, planning_data)
    risk_result = _safe_validate(RiskDecisionResult, risk_data)

    try:
        effective_approval_token = _resolve_effective_approval_token(
            state,
            module=nlu_result.module if nlu_result else None,
        )
        result = evaluate_decision(
            nlu_result,
            capability_result,
            planning_result,
            risk_result,
            command=state.get("user_command"),
            auth_token=state.get("auth_token"),
            approval_token=effective_approval_token,
            enhanced_auth_token=state.get("enhanced_auth_token"),
            untrusted_context=state.get("user_context"),
        )

        node_out: dict[str, Any] = {
            "decision_result": result.model_dump(mode="json"),
            "response": result.decision_reason,
        }
        if result.decision == FinalDecision.BLOCK:
            node_out["workflow_status"] = "BLOCKED"
        elif result.decision == FinalDecision.REJECT:
            node_out["workflow_status"] = "REJECTED"
        return node_out

    except Exception as e:
        logger.exception("Decision node failed unexpectedly.")
        return {
            "workflow_status": "BLOCKED",
            "error": type(e).__name__,
            "response": "Decision evaluation failed safely; execution blocked.",
        }


def route_after_decision(state: NexoraState):

    decision_data = state.get("decision_result")
    if not isinstance(decision_data, dict):
        return END

    if decision_data.get("decision") in {
        FinalDecision.PROCEED.value,
        FinalDecision.REQUEST_APPROVAL.value,
    }:
        return "approval"

    factors = decision_data.get("decision_factors") or {}
    if decision_data.get("decision") == FinalDecision.BLOCK.value and (
        factors.get("eligible_for_critical_approval") is True
        or bool(state.get("approval_id"))
    ):
        return "approval"

    return END


# ==================================================
# 6. HUMAN APPROVAL AGENT NODE
# ==================================================

def approval_node(state: NexoraState):

    nlu_data = state.get("nlu_result")
    risk_data = state.get("risk_result")
    decision_data = state.get("decision_result")

    if not nlu_data or not risk_data:
        return {
            "workflow_status": "BLOCKED",
            "error": "NLU or Risk result is missing.",
            "response": "Unable to evaluate approval requirements."
        }

    try:
        nlu_result = NLUResult.model_validate(nlu_data)
        risk_result = RiskDecisionResult.model_validate(risk_data)
        decision_result = (
            DecisionAgentResult.model_validate(decision_data)
            if decision_data
            else None
        )

        result = evaluate_approval_requirement(
            nlu_result,
            risk_result,
            decision_result=decision_result,
            command=state.get("user_command"),
            auth_token=state.get("auth_token"),
            approval_id=state.get("approval_id"),
            command_id=state.get("command_id"),
        )

        # Enforce Human Review before any administrative mutation backed by Document Intelligence
        doc_intel = state.get("document_intelligence_result")
        if isinstance(doc_intel, dict):
            val_info = doc_intel.get("validation") if isinstance(doc_intel.get("validation"), dict) else {}
            if not doc_intel.get("success") and (
                doc_intel.get("status_code") in {401, 403, 500}
                or risk_result.action_type != ActionType.READ
            ):
                blocked_msg = doc_intel.get("message") or "Document intelligence processing failed; blocking workflow."
                return {
                    "approval_result": {
                        "success": False,
                        "approval_required": True,
                        "approval_status": ApprovalStatus.REJECTED.value,
                        "message": blocked_msg,
                        "reason": blocked_msg,
                        "requires_orchestrator_reentry": False,
                    },
                    "workflow_status": "BLOCKED",
                    "error": blocked_msg,
                    "response": blocked_msg,
                }

            needs_doc_review = bool(
                val_info.get("human_review_required") is True
                or val_info.get("validation_status") in {"NEEDS_REVIEW", "INVALID"}
                or doc_intel.get("processing_status") in {"OCR_UNAVAILABLE", "UNREADABLE"}
            )
            if (
                needs_doc_review
                and risk_result.action_type != ActionType.READ
                and result.approval_status == ApprovalStatus.NOT_REQUIRED
                and not state.get("approval_id")
            ):
                result = create_approval_request(
                    nlu_result=nlu_result,
                    risk_result=risk_result,
                    decision_result=decision_result,
                    command=state.get("user_command"),
                    auth_token=state.get("auth_token"),
                    command_id=state.get("command_id"),
                    comments=(
                        f"Human review required: Document {doc_intel.get('document_id')} "
                        f"validation status is {val_info.get('validation_status', 'NEEDS_REVIEW')}."
                    ),
                )

        update_payload: dict = {
            "approval_result": result.model_dump(mode="json"),
            "workflow_status": result.approval_status.value,
            "requires_orchestrator_reentry": result.requires_orchestrator_reentry,
            "response": result.message,
        }
        if result.approval_id:
            update_payload["approval_id"] = result.approval_id
        if result.command_id:
            update_payload["command_id"] = result.command_id
        return update_payload

    except Exception as e:
        logger.exception("Approval evaluation node failed.")
        return {
            "workflow_status": "BLOCKED",
            "error": type(e).__name__,
            "response": "Approval evaluation failed."
        }


def orchestrator_reentry_node(state: NexoraState):
    approval_data = state.get("approval_result", {})
    comments = approval_data.get("comments") or approval_data.get("reason") or "Changes requested."
    return {
        "workflow_status": "BACK_TO_ORCHESTRATOR",
        "requires_orchestrator_reentry": True,
        "response": f"Workflow returned to orchestrator for changes: {comments}",
        "error": None,
    }


def route_after_approval(state: NexoraState):

    approval = state.get("approval_result", {})
    risk_data = state.get("risk_result", {})
    decision_data = state.get("decision_result", {})

    if approval.get("approval_status") == ApprovalStatus.REQUEST_CHANGES.value:
        return "back_to_orchestrator"

    if (
        approval.get("approval_status") in {
            ApprovalStatus.NOT_REQUIRED.value,
            ApprovalStatus.APPROVED.value,
        }
        and approval.get("success") is True
        and risk_data.get("execution_allowed") is True
        and risk_data.get("decision") == DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT.value
        and decision_data.get("decision") == FinalDecision.PROCEED.value
        and decision_data.get("execution_allowed") is True
    ):
        return "execution"

    # Pending, rejected, expired, blocked, or invalid approval must not execute.
    return END


# ==================================================
# 7. SPECIALIZED AGENT HANDLERS
# ==================================================

def admission_search_handler(payload: dict):

    return search_admissions(
        applicant_name=payload.get("applicant_name"),
        program=payload.get("program"),
        status=payload.get("status")
    )


def examination_search_handler(payload: dict):

    return search_examinations(
        exam_name=payload.get("exam_name"),
        subject=payload.get("subject"),
        department=payload.get("department"),
        status=payload.get("status")
    )


def student_search_handler(payload: dict):

    return search_students(
        name=payload.get("name"),
        department=payload.get("department")
    )


def scholarship_search_handler(payload: dict):

    return search_scholarships(
        name=payload.get("name"),
        active=payload.get("active", True)
    )


def faculty_search_handler(payload: dict):

    return search_faculty(
        name=payload.get("name"),
        department=payload.get("department"),
        designation=payload.get("designation")
    )


# ==================================================
# 8. EXECUTION AGENT NODE
# ==================================================

def _format_execution_response(
    module: Optional[str],
    exec_dict: dict,
    nlu_data: dict,
) -> str:
    payload = exec_dict.get("result")
    if not isinstance(payload, dict):
        return exec_dict.get("message") or "Operation executed successfully."

    action_type = exec_dict.get("action_type")
    if action_type != "READ":
        return str(payload.get("message") or exec_dict.get("message") or "Operation completed successfully.")

    if module == "Attendance Management" and "matching_students" in payload:
        entity_map = {
            item.get("name"): item.get("value")
            for item in nlu_data.get("entities", [])
            if isinstance(item, dict)
        }
        dept = payload.get("department") or entity_map.get("department", "")
        cond = payload.get("condition", "")
        thresh = payload.get("threshold", "")
        return (
            "Attendance search completed successfully. "
            f"Found {payload.get('matching_students', 0)} students in {dept} "
            f"with attendance {cond} {thresh}%."
        )
    if module == "Admission Management" and "total" in payload:
        return (
            "Admission application search completed successfully. "
            f"Found {payload.get('total', 0)} applications."
        )
    if module == "Scholarship Management" and "total" in payload:
        return (
            "Scholarship search completed successfully. "
            f"Found {payload.get('total', 0)} scholarships."
        )
    if module == "Student Management" and ("total" in payload or "count" in payload):
        cnt = payload.get("total", payload.get("count", 0))
        return f"Student search completed successfully. Found {cnt} records."
    if module == "Examination Management" and "count" in payload:
        return f"Examination search completed successfully. Found {payload.get('count', 0)} examinations."
    if module == "Faculty Management":
        if "faculty" in payload and isinstance(payload["faculty"], dict):
            return "Faculty details retrieved successfully."
        if "count" in payload:
            return f"Faculty search completed successfully. Found {payload.get('count', 0)} faculty members."
    if module == "Document Management":
        if "classification" in payload and "validation" in payload:
            cls_info = payload.get("classification") if isinstance(payload.get("classification"), dict) else {}
            val_info = payload.get("validation") if isinstance(payload.get("validation"), dict) else {}
            cat = cls_info.get("category", "UNKNOWN")
            val_status = val_info.get("validation_status", "PENDING")
            review_note = " (Human review required)" if val_info.get("human_review_required") else ""
            return (
                f"Document intelligence completed: category={cat}, "
                f"validation={val_status}{review_note}."
            )
        if "documents" in payload:
            return f"Document search completed successfully. Found {payload.get('count', len(payload['documents']))} documents."
        if "document" in payload:
            return "Document metadata retrieved successfully."

    return str(payload.get("message") or exec_dict.get("message") or "Operation completed successfully.")


def execution_node(state: NexoraState):

    approval_data = state.get("approval_result", {})
    capability_data = state.get("capability_result", {})
    risk_data = state.get("risk_result", {})
    decision_data = state.get("decision_result", {})
    nlu_data = state.get("nlu_result", {})

    effective_command = (
        state.get("user_command")
        or (nlu_data.get("intent") if isinstance(nlu_data, dict) else "")
        or ""
    ).strip()

    effective_approval_id = (
        state.get("approval_id")
        or (approval_data.get("approval_id") if isinstance(approval_data, dict) else None)
    )
    effective_approval_token = _resolve_effective_approval_token(
        state,
        module=nlu_data.get("module") if isinstance(nlu_data, dict) else None,
    )

    doc_intel = state.get("document_intelligence_result")
    handler_overrides = {
        "search_attendance": search_attendance,
        "search_admissions": search_admissions,
        "search_examinations": search_examinations,
        "search_students": search_students,
        "search_scholarships": search_scholarships,
        "search_faculty": search_faculty,
        "get_faculty": get_faculty,
    }
    if isinstance(doc_intel, dict) and doc_intel.get("success") is True:
        processed_doc_id = doc_intel.get("document_id")

        def _reuse_processed_document(document_id: str, **_kwargs):
            if document_id == processed_doc_id:
                return doc_intel
            return process_document(document_id, **_kwargs)

        handler_overrides["process_document"] = _reuse_processed_document

    effective_module = nlu_data.get("module") if isinstance(nlu_data, dict) else None
    effective_payload = dict(state.get("execution_payload") or {})
    if (
        effective_module == "Document Management"
        and state.get("document_id")
        and not effective_payload.get("document_id")
    ):
        effective_payload["document_id"] = state["document_id"]

    exec_result = execute_authorized_workflow(
        command=effective_command,
        nlu_result=nlu_data,
        capability_result=capability_data,
        risk_result=risk_data,
        decision_result=decision_data,
        approval_result=approval_data,
        auth_token=state.get("auth_token"),
        approval_id=effective_approval_id,
        approval_token=effective_approval_token,
        enhanced_auth_token=state.get("enhanced_auth_token"),
        command_id=state.get("command_id"),
        idempotency_key=state.get("idempotency_key"),
        payload=effective_payload or None,
        untrusted_context=state.get("user_context"),
        handler_overrides=handler_overrides,
    )

    exec_dump = exec_result.model_dump(mode="json")
    if exec_result.success:
        response_text = _format_execution_response(
            exec_result.module,
            exec_dump,
            nlu_data if isinstance(nlu_data, dict) else {},
        )
        return {
            "execution_result": exec_dump,
            "workflow_status": exec_result.status.value,
            "response": response_text,
            "error": None,
        }

    # Pre-execution security/approval/allowlist blocks must not attach an execution_result.
    if exec_result.status in {
        ExecutionStatus.BLOCKED,
        ExecutionStatus.PENDING_APPROVAL,
        ExecutionStatus.REJECTED,
    }:
        return {
            "workflow_status": exec_result.status.value,
            "error": exec_result.error or exec_result.message,
            "response": exec_result.message,
        }

    return {
        "execution_result": exec_dump,
        "workflow_status": exec_result.status.value,
        "error": exec_result.error or exec_result.message,
        "response": exec_result.message,
    }


# ==================================================
# 8B. VERIFICATION AGENT NODE
# ==================================================

_VERIFICATION_WORKFLOW_STATUS_MAP: dict[VerificationStatus, str] = {
    VerificationStatus.VERIFIED: "COMPLETED_VERIFIED",
    VerificationStatus.PARTIALLY_VERIFIED: "COMPLETED_UNVERIFIED",
    VerificationStatus.NEEDS_REVIEW: "NEEDS_REVIEW",
    VerificationStatus.FAILED: "FAILED",
}


def verification_node(state: NexoraState):
    exec_data = state.get("execution_result")
    prior_status = state.get("workflow_status")

    # Preserve pre-execution security/approval halts cleanly without emitting spoofed completion.
    if not isinstance(exec_data, dict) and prior_status in {
        ExecutionStatus.BLOCKED.value,
        ExecutionStatus.PENDING_APPROVAL.value,
        ExecutionStatus.REJECTED.value,
    }:
        return {
            "workflow_status": prior_status,
        }

    nlu_data = state.get("nlu_result")
    effective_command = (
        state.get("user_command")
        or (nlu_data.get("intent") if isinstance(nlu_data, dict) else "")
        or ""
    ).strip()

    ver_result = verify_execution_result(
        execution_result=exec_data,
        command=effective_command,
        command_id=state.get("command_id") or (exec_data.get("command_id") if isinstance(exec_data, dict) else None),
        nlu_result=nlu_data,
        risk_result=state.get("risk_result"),
        decision_result=state.get("decision_result"),
        approval_result=state.get("approval_result"),
        document_intelligence_result=state.get("document_intelligence_result"),
        payload=state.get("execution_payload"),
        pre_snapshot=state.get("pre_snapshot"),
        untrusted_context=state.get("user_context"),
        persist=True,
    )
    ver_dump = ver_result.model_dump(mode="json")
    mapped_status = _VERIFICATION_WORKFLOW_STATUS_MAP.get(
        ver_result.verification_status,
        "FAILED",
    )

    if ver_result.verification_status == VerificationStatus.VERIFIED:
        return {
            "verification_result": ver_dump,
            "workflow_status": mapped_status,
            "error": None,
        }

    fail_msg = ver_result.failure_reason or ver_result.recommended_action or "Operation failed post-execution verification."
    return {
        "verification_result": ver_dump,
        "workflow_status": mapped_status,
        "error": fail_msg,
        "response": fail_msg,
    }


# ==================================================
# 9. BUILD LANGGRAPH WORKFLOW
# ==================================================

def build_nexora_workflow():

    workflow = StateGraph(NexoraState)

    # Register nodes
    workflow.add_node("nlu", nlu_node)
    workflow.add_node("capability", capability_node)
    workflow.add_node("planning", planning_node)
    workflow.add_node("document_intelligence", document_intelligence_node)
    workflow.add_node("risk", risk_node)
    workflow.add_node("decision", decision_node)
    workflow.add_node("approval", approval_node)
    workflow.add_node("orchestrator_reentry", orchestrator_reentry_node)
    workflow.add_node("execution", execution_node)
    workflow.add_node("verification", verification_node)

    # Entry point
    workflow.set_entry_point("nlu")

    # NLU -> Capability
    workflow.add_edge("nlu", "capability")

    # Capability -> Planning or END
    workflow.add_conditional_edges(
        "capability",
        route_after_capability,
        {
            "planning": "planning",
            END: END
        }
    )

    # Planning -> Document Intelligence (when applicable) or Risk
    workflow.add_conditional_edges(
        "planning",
        route_after_planning,
        {
            "document_intelligence": "document_intelligence",
            "risk": "risk",
        }
    )

    # Document Intelligence -> Risk (never bypass Risk/Decision/Approval/Execution)
    workflow.add_edge("document_intelligence", "risk")

    # Risk -> Decision (Decision Agent evaluates every assessed workflow)
    workflow.add_edge("risk", "decision")

    # Decision -> Approval or END (blocked/rejected)
    workflow.add_conditional_edges(
        "decision",
        route_after_decision,
        {
            "approval": "approval",
            END: END
        }
    )

    # Approval -> Execution, Orchestrator Reentry (REQUEST_CHANGES), or END
    workflow.add_conditional_edges(
        "approval",
        route_after_approval,
        {
            "execution": "execution",
            "back_to_orchestrator": "orchestrator_reentry",
            END: END
        }
    )

    # Reentry -> END
    workflow.add_edge("orchestrator_reentry", END)

    # Execution -> Verification -> END
    workflow.add_edge("execution", "verification")
    workflow.add_edge("verification", END)

    return workflow.compile()


# ==================================================
# 10. CREATE WORKFLOW INSTANCE
# ==================================================

nexora_workflow = build_nexora_workflow()

import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4
from typing import Any
from fastapi import UploadFile, File, Form

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from app.agents.nlu_agent import analyze_user_command
from app.agents.capability_agent import validate_capability
from app.agents.planning_agent import create_execution_plan
from app.agents.risk_decision_agent import (
    ActionType,
    ROLE_PERMISSIONS,
    RiskLevel,
    assess_workflow_risk,
    verify_approval_token,
    verify_backend_auth_token,
)
from app.agents.decision_agent import (
    FinalDecision,
    evaluate_decision,
    verify_decision_approval_proof,
)
from app.agents.approval_agent import (
    ApprovalResult,
    ApprovalStatus,
    approve_request,
    create_approval_request,
    evaluate_approval_requirement,
    get_approval_history,
    get_approval_request,
    list_pending_approvals,
    reject_request,
    request_changes,
    requires_human_approval,
    resolve_verified_approval_token,
    verify_and_consume_approval_record,
)
from app.agents.execution_agent import (
    ExecutionStatus,
    execute_authorized_workflow,
    get_execution_record,
    list_execution_records,
)
from app.agents.verification_agent import (
    VerificationStatus,
    get_verification_by_execution_id,
    get_verification_record,
    list_verification_records,
    verify_execution_result,
)

from app.agents.attendance_agent import (
    AttendanceRecord,
    add_attendance_record,
    delete_attendance_record,
    generate_attendance_summary,
    get_attendance_record,
    get_attendance_records,
    process_attendance_records,
    search_attendance,
    update_attendance_record,
)
from app.agents.document_agent import (
    MAX_FILE_SIZE,
    audit_document_access_denial,
    authorize_document_access,
    delete_document,
    filter_accessible_documents,
    get_document,
    get_document_extraction,
    get_document_validation,
    process_document,
    request_document_verification,
    search_documents,
    upload_document,
)


from app.agents.student_agent import (
    register_student,
    get_student,
    search_students,
    update_student,
    delete_student,
)
from app.agents.scholarship_agent import (
    create_scholarship,
    get_scholarship,
    search_scholarships,
    check_eligibility,
    check_student_eligible_scholarships,
    apply_for_scholarship,
    get_application,
    search_applications,
    update_application_status,
    delete_scholarship,
)
from app.agents.admission_agent import (
    create_admission,
    get_admission,
    get_admission_progress,
    search_admissions,
    update_admission_status,
    delete_admission,
)
from app.agents.examination_agent import (
    create_examination,
    get_examination,
    search_examinations,
    record_student_marks,
    update_student_marks,
    get_student_exam_results,
    calculate_exam_statistics,
    request_result_publication,
    publish_examination_results,
    delete_examination,
)
from app.agents.faculty_agent import (
    create_faculty,
    get_faculty,
    search_faculty,
    update_faculty,
    delete_faculty,
)
from app.agents.research_agent import (
    create_research_project,
    get_research_project,
    search_research_projects,
    track_research_progress,
    update_research_project,
    request_research_approval,
    update_research_status,
    delete_research_project,
)
from app.auth import LoginRequest, authenticate_user
from app.database import check_database_connection, ensure_database_indexes
from app.orchestrator import nexora_workflow


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class NLURequest(BaseModel):
    command: str


class CommandAssessmentRequest(NLURequest):
    model_config = ConfigDict(extra="allow")

    auth_token: str | None = None
    approval_token: str | None = None
    enhanced_auth_token: str | None = None
    approval_id: str | None = None
    command_id: str | None = None


class CommandExecuteRequest(CommandAssessmentRequest):
    payload: dict[str, Any] | None = None
    idempotency_key: str | None = None


class ApprovalCreateRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    command: str = Field(min_length=5, max_length=1000)
    command_id: str | None = Field(default=None, max_length=100)
    comments: str | None = Field(default=None, max_length=1000)
    assigned_approver: str | None = Field(default=None, max_length=100)
    ttl_seconds: int | None = Field(default=None, gt=0, le=604800)
    auth_token: str | None = None
    enhanced_auth_token: str | None = None


class ApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    comments: str | None = Field(default=None, max_length=1000)
    command: str | None = Field(default=None, max_length=1000)
    auth_token: str | None = None


class ApprovalRequestChangesRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    comments: str = Field(min_length=1, max_length=1000)
    command: str | None = Field(default=None, max_length=1000)
    auth_token: str | None = None


def _extract_bearer_token(authorization: str | None, fallback_token: str | None) -> str | None:
    if authorization and authorization.strip().lower().startswith("bearer "):
        return authorization.strip()[7:].strip() or None
    return fallback_token.strip() if isinstance(fallback_token, str) and fallback_token.strip() else None


def _extract_untrusted_context(request: BaseModel) -> dict | None:
    extra = getattr(request, "model_extra", None)
    if isinstance(extra, dict) and extra:
        return dict(extra)
    return None


def _raise_for_failed_approval_result(result: ApprovalResult) -> None:
    """Translate a failed ApprovalResult into an appropriate HTTPException (fail closed)."""
    if (
        result.audit_status == "FAILED"
        or result.next_step in {"BLOCKED_PERSISTENCE_ERROR", "BLOCKED_AUDIT_FAILURE"}
    ):
        raise HTTPException(status_code=500, detail=result.message or result.reason)

    status_map = {
        "REQUIRE_BACKEND_AUTHORIZATION": 401,
        "NOT_FOUND": 404,
        "ALREADY_DECIDED": 409,
        "DUPLICATE_CONFLICT": 409,
        "BLOCKED_EXPIRED": 410,
        "COMMENTS_REQUIRED": 400,
        "INVALID_INPUT": 400,
    }
    status_code = status_map.get(result.next_step, 403)
    raise HTTPException(status_code=status_code, detail=result.message or result.reason)

class ResearchCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=2000)
    department: str = Field(min_length=2, max_length=50)
    student_id: str = Field(min_length=1, max_length=30)
    guide_id: str = Field(min_length=1, max_length=30)
    research_area: str = Field(default="", max_length=100)


class ResearchUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=2000)
    research_area: str | None = Field(default=None, max_length=100)
    guide_id: str | None = Field(default=None, min_length=1, max_length=30)
    progress_percentage: float | None = Field(default=None, ge=0, le=100)
    progress_notes: str | None = Field(default=None, max_length=1000)


class ResearchStatusUpdateRequest(BaseModel):
    status: str = Field(min_length=1, max_length=30)


class AttendanceProcessRequest(BaseModel):
    records: list[AttendanceRecord]
    department: str
    threshold: float
    condition: str = "below"


class CommandRequest(BaseModel):
    command: str = Field(min_length=5, max_length=1000)


class StudentCreateRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    department: str = Field(min_length=1, max_length=50)
    year: int = Field(ge=1, le=6)
    percentage: float | None = Field(default=None, ge=0, le=100)
    phone: str | None = Field(default=None, max_length=30)


class StudentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, min_length=3, max_length=254)
    department: str | None = Field(default=None, min_length=1, max_length=50)
    year: int | None = Field(default=None, ge=1, le=6)
    percentage: float | None = Field(default=None, ge=0, le=100)
    phone: str | None = Field(default=None, max_length=30)

class ScholarshipCreateRequest(BaseModel):
    scholarship_id: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=1000)
    amount: float = Field(gt=0)
    minimum_percentage: float = Field(ge=0, le=100)
    department: str | None = Field(default=None, max_length=50)
    eligible_years: list[int] = Field(default_factory=list)


class ScholarshipApplicationRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=30)
    scholarship_id: str = Field(min_length=1, max_length=30)


class ScholarshipEligibilityRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=30)
    scholarship_id: str | None = Field(default=None, max_length=30)


class ScholarshipStatusUpdateRequest(BaseModel):
    status: str = Field(min_length=1, max_length=30)



class AdmissionCreateRequest(BaseModel):
    applicant_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    phone: str = Field(min_length=7, max_length=20)
    program: str = Field(min_length=2, max_length=100)
    academic_year: str = Field(min_length=4, max_length=20)


class AdmissionStatusUpdateRequest(BaseModel):
    status: str = Field(min_length=1, max_length=30)
class ExaminationCreateRequest(BaseModel):
    exam_name: str = Field(min_length=2, max_length=100)
    subject: str = Field(min_length=2, max_length=100)
    department: str = Field(min_length=2, max_length=50)
    exam_date: str = Field(min_length=8, max_length=30)
    total_marks: float = Field(gt=0)


class StudentMarksRequest(BaseModel):
    exam_id: str = Field(min_length=1, max_length=30)
    student_id: str = Field(min_length=1, max_length=30)
    marks_obtained: float = Field(ge=0)

class FacultyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    department: str = Field(min_length=2, max_length=50)
    designation: str = Field(min_length=2, max_length=100)
    subjects: list[str] = Field(default_factory=list)


class FacultyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    email: str | None = Field(default=None, min_length=5, max_length=254)
    department: str | None = Field(default=None, min_length=2, max_length=50)
    designation: str | None = Field(default=None, min_length=2, max_length=100)
    subjects: list[str] | None = None


class AttendanceUpdateRequest(BaseModel):
    student_name: str | None = Field(default=None, min_length=1, max_length=100)
    department: str | None = Field(default=None, min_length=1, max_length=50)
    attendance_percentage: float | None = Field(default=None, ge=0, le=100)


class OrchestratorRunRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    command: str = Field(min_length=1, max_length=2000)
    command_id: str | None = Field(default=None, max_length=100)
    idempotency_key: str | None = Field(default=None, max_length=120)
    document_id: str | None = Field(default=None, max_length=100)
    approval_id: str | None = Field(default=None, max_length=100)
    approval_token: str | None = None
    enhanced_auth_token: str | None = None
    auth_token: str | None = None
    payload: dict[str, Any] | None = None
# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        ensure_database_indexes()
    except Exception:
        logging.warning("Startup database index initialization skipped or failed.", exc_info=True)
    yield


app = FastAPI(
    title="NEXORA AI API",
    description="Intelligent Multi-Agent Workflow Automation Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://nexora-ai-nine-zeta.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Temporary in-memory command storage
recent_commands = []


# --------------------------------------------------
# BASIC ROUTES
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "success": True,
        "message": "NEXORA AI Backend is running!",
    }


@app.get("/api/health")
def health_check(check_db: bool = Query(default=False)):
    response: dict[str, Any] = {
        "status": "healthy",
        "service": "NEXORA AI Backend",
    }
    if check_db:
        try:
            db_ok = bool(check_database_connection())
        except Exception:
            logging.exception("Health check database probe failed.")
            db_ok = False
        response["database_connected"] = db_ok
        if not db_ok:
            response["status"] = "degraded"
    return response


@app.get("/api/agents")
def get_agents():
    core_agents = [
        "Orchestrator Agent",
        "NLU Agent",
        "Capability Validation Agent",
        "Planning Agent",
        "Document Intelligence Agent",
        "Risk Assessment Agent",
        "Decision Agent",
        "Human Approval Agent",
        "Execution Agent",
        "Verification Agent",
    ]
    domain_agents = [
        "Student Management Agent",
        "Scholarship Management Agent",
        "Attendance Management Agent",
        "Admission Management Agent",
        "Examination Management Agent",
        "Faculty Management Agent",
        "Research Management Agent",
        "Document Management Agent",
    ]
    all_agents = core_agents + domain_agents

    return {
        "success": True,
        "total_agents": len(all_agents),
        "total_core_agents": len(core_agents),
        "total_domain_agents": len(domain_agents),
        "core_agents": core_agents,
        "domain_agents": domain_agents,
        "agents": all_agents,
    }


# --------------------------------------------------
# COMMAND WORKFLOW
# --------------------------------------------------

def identify_workflow(command: str):
    text = command.lower()

    if any(word in text for word in [
        "scholarship", "student grant", "academic grant"
    ]):
        return "Scholarship Processing", "Academic Grants & Compliance"

    if any(word in text for word in [
        "invoice", "payment", "billing"
    ]):
        return "Invoice Verification", "Financial Audit & Reconciliation"

    if any(word in text for word in [
        "employee", "onboarding", "recruitment"
    ]):
        return "Employee Onboarding", "People Operations & Access"

    return "Document Analysis", "Document Intelligence"


@app.post("/api/commands/analyze")
def analyze_command(
    request: CommandRequest,
    authorization: str | None = Header(default=None),
):
    _require_authenticated_principal(authorization)
    command = request.command.strip()

    if len(command) < 5:
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid command.",
        )

    workflow_type, category = identify_workflow(command)

    tasks = [
        ("Understand the command and identify user intent", "NLU Agent"),
        ("Create an optimized workflow execution plan", "Planning Agent"),
        ("Extract information from submitted documents", "Document Intelligence Agent"),
        ("Verify document details and identify missing information", "Verification Agent"),
        ("Assess risks and detect inconsistencies", "Risk Assessment Agent"),
        ("Evaluate findings and generate recommendations", "Decision Agent"),
        ("Submit the workflow for human approval", "Human Approval Agent"),
        ("Prepare authorized workflow execution", "Execution Agent"),
    ]

    workflow_steps = [
        {
            "step": index + 1,
            "task": task,
            "assigned_agent": agent,
            "status": "Pending",
        }
        for index, (task, agent) in enumerate(tasks)
    ]

    result = {
        "command_id": str(uuid4()),
        "command": command,
        "workflow_type": workflow_type,
        "category": category,
        "intent": f"Process a {workflow_type.lower()} workflow",
        "total_steps": len(workflow_steps),
        "workflow_steps": workflow_steps,
        "requires_human_approval": True,
        "status": "Preview Generated",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    recent_commands.insert(0, result)
    del recent_commands[50:]

    return {
        "success": True,
        "message": "Workflow analysis completed successfully.",
        "analysis": result,
    }


@app.get("/api/commands/recent")
def get_recent_commands(authorization: str | None = Header(default=None)):
    principal = _require_authenticated_principal(authorization)
    if principal.role == "STUDENT":
        raise HTTPException(
            status_code=403,
            detail="Students do not have permission to view administrative command logs.",
        )
    perms = set(principal.permissions)
    is_privileged = bool({"approval:grant", "system:admin"} & perms)
    visible = (
        recent_commands
        if is_privileged
        else [c for c in recent_commands if c.get("user_id") == principal.user_id]
    )
    return {
        "success": True,
        "total": len(visible),
        "commands": visible,
    }


# --------------------------------------------------
# NLU AGENT
# --------------------------------------------------

@app.post("/api/agents/nlu/analyze")
def run_nlu_agent(
    request: NLURequest,
    authorization: str | None = Header(default=None),
):
    _require_authenticated_principal(authorization)
    command = request.command.strip()

    if not command:
        raise HTTPException(
            status_code=400,
            detail="Command cannot be empty.",
        )

    if len(command) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Command is too long.",
        )

    try:
        result = analyze_user_command(command)

        return {
            "success": True,
            "agent": "NLU Agent",
            "analysis": result.model_dump(mode="json"),
        }

    except Exception:
        logging.exception("NLU Agent analysis failed")
        raise HTTPException(
            status_code=502,
            detail="NLU analysis failed. Check the backend terminal.",
        )


# --------------------------------------------------
# CAPABILITY VALIDATION AGENT
# --------------------------------------------------

@app.post("/api/agents/validate-command")
def validate_admin_command(
    request: NLURequest,
    authorization: str | None = Header(default=None),
):
    _require_authenticated_principal(authorization)
    command = request.command.strip()

    if not command:
        raise HTTPException(
            status_code=400,
            detail="Command cannot be empty.",
        )

    if len(command) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Command is too long.",
        )

    try:
        nlu_result = analyze_user_command(command)
        capability_result = validate_capability(nlu_result)

        return {
            "success": True,
            "message": "Command analysis and capability validation completed.",
            "nlu_analysis": nlu_result.model_dump(mode="json"),
            "capability_validation": capability_result.model_dump(mode="json"),
        }

    except Exception:
        logging.exception("Command validation failed.")
        raise HTTPException(
            status_code=502,
            detail="Command validation failed. Check the backend terminal.",
        )


# --------------------------------------------------
# PLANNING AGENT
# --------------------------------------------------

@app.post("/api/agents/plan-command")
def plan_admin_command(
    request: NLURequest,
    authorization: str | None = Header(default=None),
):
    _require_authenticated_principal(authorization)
    command = request.command.strip()

    if not command:
        raise HTTPException(
            status_code=400,
            detail="Command cannot be empty.",
        )

    if len(command) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Command is too long.",
        )

    try:
        nlu_result = analyze_user_command(command)
        capability_result = validate_capability(nlu_result)

        if not capability_result.supported:
            return {
                "success": False,
                "message": capability_result.assistant_reply,
                "nlu_analysis": nlu_result.model_dump(mode="json"),
                "capability_validation": capability_result.model_dump(mode="json"),
                "planning": None,
            }

        planning_result = create_execution_plan(nlu_result)

        return {
            "success": True,
            "message": "Command understood, validated, and planned successfully.",
            "nlu_analysis": nlu_result.model_dump(mode="json"),
            "capability_validation": capability_result.model_dump(mode="json"),
            "planning": planning_result.model_dump(mode="json"),
        }

    except Exception:
        logging.exception("Planning workflow failed.")
        raise HTTPException(
            status_code=502,
            detail="Planning workflow failed. Check the backend terminal.",
        )


# --------------------------------------------------
# RISK & DECISION AGENT
# --------------------------------------------------

@app.post("/api/agents/assess-command")
def assess_admin_command(
    request: CommandAssessmentRequest,
    authorization: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_enhanced_auth_token: str | None = Header(default=None),
):

    command = request.command.strip()

    if not command:
        raise HTTPException(
            status_code=400,
            detail="Command cannot be empty.",
        )

    if len(command) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Command is too long.",
        )

    auth_token = _extract_bearer_token(authorization, request.auth_token)
    approval_token = (x_approval_token or request.approval_token or "").strip() or None
    enhanced_auth_token = (x_enhanced_auth_token or request.enhanced_auth_token or "").strip() or None
    untrusted_context = _extract_untrusted_context(request)

    try:
        nlu_result = analyze_user_command(command)
        capability_result = validate_capability(nlu_result)

        if not capability_result.supported:
            risk_result = assess_workflow_risk(
                nlu_result,
                None,
                command=command,
                auth_token=auth_token,
                approval_token=approval_token,
                enhanced_auth_token=enhanced_auth_token,
                untrusted_context=untrusted_context,
            )
            return {
                "success": False,
                "message": capability_result.assistant_reply,
                "nlu_analysis": nlu_result.model_dump(mode="json"),
                "capability_validation": capability_result.model_dump(mode="json"),
                "planning": None,
                "risk_assessment": risk_result.model_dump(mode="json"),
            }

        planning_result = create_execution_plan(nlu_result)

        risk_result = assess_workflow_risk(
            nlu_result,
            planning_result,
            command=command,
            auth_token=auth_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )

        return {
            "success": True,
            "message": "Four-agent workflow assessment completed.",
            "nlu_analysis": nlu_result.model_dump(mode="json"),
            "capability_validation": capability_result.model_dump(mode="json"),
            "planning": planning_result.model_dump(mode="json"),
            "risk_assessment": risk_result.model_dump(mode="json"),
        }

    except Exception:
        logging.exception("Four-agent workflow assessment failed.")
        raise HTTPException(
            status_code=502,
            detail="Workflow assessment failed. Check the backend terminal.",
        )


# --------------------------------------------------
# DECISION AGENT
# --------------------------------------------------

@app.post("/api/agents/decision-check")
def check_admin_decision(
    request: CommandAssessmentRequest,
    authorization: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_enhanced_auth_token: str | None = Header(default=None),
):

    command = request.command.strip()

    if not command:
        raise HTTPException(
            status_code=400,
            detail="Command cannot be empty.",
        )

    if len(command) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Command is too long.",
        )

    auth_token = _extract_bearer_token(authorization, request.auth_token)
    approval_token = (x_approval_token or request.approval_token or "").strip() or None
    enhanced_auth_token = (x_enhanced_auth_token or request.enhanced_auth_token or "").strip() or None
    untrusted_context = _extract_untrusted_context(request)

    try:
        nlu_result = analyze_user_command(command)
        capability_result = validate_capability(nlu_result)

        planning_result = (
            create_execution_plan(nlu_result)
            if capability_result.supported
            else None
        )

        risk_result = assess_workflow_risk(
            nlu_result,
            planning_result,
            command=command,
            auth_token=auth_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )

        decision_result = evaluate_decision(
            nlu_result,
            capability_result,
            planning_result,
            risk_result,
            command=command,
            auth_token=auth_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )

        return {
            "success": bool(capability_result.supported and decision_result.success),
            "message": decision_result.decision_reason,
            "nlu_analysis": nlu_result.model_dump(mode="json"),
            "capability_validation": capability_result.model_dump(mode="json"),
            "planning": (
                planning_result.model_dump(mode="json")
                if planning_result is not None
                else None
            ),
            "risk_assessment": risk_result.model_dump(mode="json"),
            "decision": decision_result.model_dump(mode="json"),
        }

    except Exception:
        logging.exception("Decision workflow failed.")
        raise HTTPException(
            status_code=502,
            detail="Decision workflow failed. Check the backend terminal.",
        )


# --------------------------------------------------
# HUMAN APPROVAL AGENT
# --------------------------------------------------

@app.post("/api/agents/approval-check")
def check_admin_approval(
    request: CommandAssessmentRequest,
    authorization: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_enhanced_auth_token: str | None = Header(default=None),
):

    command = request.command.strip()

    if not command:
        raise HTTPException(
            status_code=400,
            detail="Command cannot be empty.",
        )

    if len(command) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Command is too long.",
        )

    auth_token = _extract_bearer_token(authorization, request.auth_token)
    approval_token = (x_approval_token or request.approval_token or "").strip() or None
    enhanced_auth_token = (x_enhanced_auth_token or request.enhanced_auth_token or "").strip() or None
    untrusted_context = _extract_untrusted_context(request)

    try:
        nlu_result = analyze_user_command(command)
        capability_result = validate_capability(nlu_result)

        if not capability_result.supported:
            return {
                "success": False,
                "message": capability_result.assistant_reply,
                "approval": None,
            }

        planning_result = create_execution_plan(nlu_result)

        risk_result = assess_workflow_risk(
            nlu_result,
            planning_result,
            command=command,
            auth_token=auth_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )

        decision_result = evaluate_decision(
            nlu_result,
            capability_result,
            planning_result,
            risk_result,
            command=command,
            auth_token=auth_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )

        approval_result = evaluate_approval_requirement(
            nlu_result,
            risk_result,
            decision_result=decision_result,
            command=command,
            auth_token=auth_token,
            approval_id=request.approval_id,
            command_id=request.command_id,
        )
        if approval_result.audit_status == "FAILED":
            raise HTTPException(
                status_code=500,
                detail=approval_result.message or "Approval persistence failed.",
            )

        return {
            "success": True,
            "message": "Six-agent workflow assessment completed.",
            "nlu_analysis": nlu_result.model_dump(mode="json"),
            "capability_validation": capability_result.model_dump(mode="json"),
            "planning": planning_result.model_dump(mode="json"),
            "risk_assessment": risk_result.model_dump(mode="json"),
            "decision": decision_result.model_dump(mode="json"),
            "approval": approval_result.model_dump(mode="json"),
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Approval workflow failed.")
        raise HTTPException(
            status_code=502,
            detail="Approval workflow failed. Check the backend terminal.",
        )


# --------------------------------------------------
# HUMAN APPROVAL WORKFLOW ENDPOINTS
# --------------------------------------------------

@app.post("/api/approvals/create")
async def create_human_approval_endpoint(
    request: ApprovalCreateRequest,
    authorization: str | None = Header(default=None),
    x_enhanced_auth_token: str | None = Header(default=None),
):
    """Evaluate a command via NLU/Capability/Planning/Risk/Decision and create a bound approval request."""
    auth_token = _extract_bearer_token(authorization, request.auth_token)
    principal = verify_backend_auth_token(auth_token)
    if not principal.authenticated:
        raise HTTPException(
            status_code=401,
            detail="Valid backend authentication is required to create an approval request.",
        )

    enhanced_auth_token = x_enhanced_auth_token or request.enhanced_auth_token
    untrusted_context = _extract_untrusted_context(request)
    command = request.command.strip()

    try:
        nlu_result = analyze_user_command(command)
        capability_result = validate_capability(nlu_result)
        if not capability_result.supported:
            raise HTTPException(
                status_code=400,
                detail=capability_result.assistant_reply or "Command failed capability validation.",
            )

        planning_result = create_execution_plan(nlu_result)
        risk_result = assess_workflow_risk(
            nlu_result,
            planning_result,
            command=command,
            auth_token=auth_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )
        decision_result = evaluate_decision(
            nlu_result,
            capability_result,
            planning_result,
            risk_result,
            command=command,
            auth_token=auth_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )
    except HTTPException:
        raise
    except Exception:
        logging.exception("Approval request evaluation failed.")
        raise HTTPException(
            status_code=502,
            detail="Approval request evaluation failed. Check the backend terminal.",
        )

    decision_dump = decision_result.model_dump(mode="json")
    eligible_critical = (
        decision_result.decision == FinalDecision.BLOCK
        and risk_result.risk_level == RiskLevel.CRITICAL
        and decision_result.decision_factors.get("eligible_for_critical_approval") is True
        and verify_decision_approval_proof(decision_dump, command)
    )

    if decision_result.decision in {FinalDecision.REJECT, FinalDecision.BLOCK} and not eligible_critical:
        raise HTTPException(
            status_code=403,
            detail=decision_result.decision_reason,
        )

    req_approval, _ = requires_human_approval(
        nlu_result, risk_result, decision_result=decision_result
    )
    if not req_approval and decision_result.decision == FinalDecision.PROCEED:
        approval_result = evaluate_approval_requirement(
            nlu_result,
            risk_result,
            decision_result=decision_result,
            command=command,
            auth_token=auth_token,
            command_id=request.command_id,
        )
        return {
            "success": True,
            "approval": approval_result.model_dump(mode="json"),
            "decision": decision_dump,
        }

    approval_result = create_approval_request(
        nlu_result=nlu_result,
        risk_result=risk_result,
        decision_result=decision_result,
        command=command,
        auth_token=auth_token,
        command_id=request.command_id,
        comments=request.comments,
        assigned_approver=request.assigned_approver,
        ttl_seconds=request.ttl_seconds,
    )
    if not approval_result.success:
        _raise_for_failed_approval_result(approval_result)

    return {
        "success": True,
        "approval": approval_result.model_dump(mode="json"),
        "decision": decision_dump,
    }


@app.get("/api/approvals/pending")
async def list_pending_approvals_endpoint(
    module: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    """List pending approval requests visible to the authenticated backend caller."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = list_pending_approvals(
        actor_auth_token=auth_token,
        module=module,
        risk_level=risk_level,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving pending approvals.")),
        )
    return result


@app.get("/api/approvals/history")
async def get_approval_history_endpoint(
    approval_id: str | None = Query(default=None),
    user_id: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    """Return immutable approval audit history entries for authorized approvers."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = get_approval_history(
        actor_auth_token=auth_token,
        approval_id=approval_id,
        user_id=user_id,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving approval history.")),
        )
    return result


@app.get("/api/approvals/{approval_id}")
async def get_approval_detail_endpoint(
    approval_id: str,
    authorization: str | None = Header(default=None),
):
    """Retrieve a single approval request by ID (enforcing backend authorization)."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = get_approval_request(approval_id, actor_auth_token=auth_token)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving approval request.")),
        )
    return result


@app.post("/api/approvals/{approval_id}/approve")
async def approve_request_endpoint(
    approval_id: str,
    request: ApprovalDecisionRequest | None = None,
    authorization: str | None = Header(default=None),
):
    """Approve a PENDING approval request after verifying backend approver authority."""
    fallback_token = request.auth_token if request is not None else None
    auth_token = _extract_bearer_token(authorization, fallback_token) or ""
    result = approve_request(
        approval_id,
        approver_auth_token=auth_token,
        comments=request.comments if request is not None else None,
        expected_command=request.command if request is not None else None,
    )
    if not result.success:
        _raise_for_failed_approval_result(result)
    return {"success": True, "approval": result.model_dump(mode="json")}


@app.post("/api/approvals/{approval_id}/reject")
async def reject_request_endpoint(
    approval_id: str,
    request: ApprovalDecisionRequest | None = None,
    authorization: str | None = Header(default=None),
):
    """Reject a PENDING approval request and block workflow execution."""
    fallback_token = request.auth_token if request is not None else None
    auth_token = _extract_bearer_token(authorization, fallback_token) or ""
    result = reject_request(
        approval_id,
        approver_auth_token=auth_token,
        comments=request.comments if request is not None else None,
        expected_command=request.command if request is not None else None,
    )
    if not result.success:
        _raise_for_failed_approval_result(result)
    return {"success": True, "approval": result.model_dump(mode="json")}


@app.post("/api/approvals/{approval_id}/request-changes")
async def request_changes_endpoint(
    approval_id: str,
    request: ApprovalRequestChangesRequest,
    authorization: str | None = Header(default=None),
):
    """Request changes on a PENDING approval request and return to orchestrator reentry."""
    auth_token = _extract_bearer_token(authorization, request.auth_token) or ""
    result = request_changes(
        approval_id,
        approver_auth_token=auth_token,
        comments=request.comments,
        expected_command=request.command,
    )
    if not result.success:
        _raise_for_failed_approval_result(result)
    return {"success": True, "approval": result.model_dump(mode="json")}


# --------------------------------------------------
# EXECUTION AGENT ENDPOINTS
# --------------------------------------------------

@app.post("/api/agents/execute")
def execute_admin_command(
    request: CommandExecuteRequest,
    authorization: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_enhanced_auth_token: str | None = Header(default=None),
):
    """Run the full verified 7-agent pipeline and execute only authorized, approved operations."""
    command = request.command.strip()
    if not command:
        raise HTTPException(status_code=400, detail="Command cannot be empty.")
    if len(command) > 2000:
        raise HTTPException(status_code=400, detail="Command is too long.")

    auth_token = _extract_bearer_token(authorization, request.auth_token)
    principal = verify_backend_auth_token(auth_token)
    if not principal.authenticated:
        raise HTTPException(
            status_code=401,
            detail="Valid backend authentication is required to execute commands.",
        )

    approval_token = (x_approval_token or request.approval_token or "").strip() or None
    enhanced_auth_token = (x_enhanced_auth_token or request.enhanced_auth_token or "").strip() or None
    untrusted_context = _extract_untrusted_context(request)

    try:
        nlu_result = analyze_user_command(command)
        capability_result = validate_capability(nlu_result)
        if not capability_result.supported:
            raise HTTPException(
                status_code=400,
                detail=capability_result.assistant_reply or "Command failed capability validation.",
            )

        planning_result = create_execution_plan(nlu_result)
        effective_approval_token = approval_token
        if not effective_approval_token and request.approval_id:
            effective_approval_token = resolve_verified_approval_token(
                approval_id=request.approval_id,
                command=command,
                user_id=principal.user_id,
                module=nlu_result.module,
            )

        risk_result = assess_workflow_risk(
            nlu_result,
            planning_result,
            command=command,
            auth_token=auth_token,
            approval_token=effective_approval_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )
        decision_result = evaluate_decision(
            nlu_result,
            capability_result,
            planning_result,
            risk_result,
            command=command,
            auth_token=auth_token,
            approval_token=effective_approval_token,
            enhanced_auth_token=enhanced_auth_token,
            untrusted_context=untrusted_context,
        )
        approval_result = evaluate_approval_requirement(
            nlu_result,
            risk_result,
            decision_result=decision_result,
            command=command,
            auth_token=auth_token,
            approval_id=request.approval_id,
            command_id=request.command_id,
        )
    except HTTPException:
        raise
    except Exception:
        logging.exception("Execution workflow verification failed.")
        raise HTTPException(
            status_code=502,
            detail="Execution workflow verification failed. Check the backend terminal.",
        )

    if approval_result.audit_status == "FAILED":
        raise HTTPException(
            status_code=500,
            detail=approval_result.message or "Approval persistence failed.",
        )

    if decision_result.decision in {FinalDecision.REJECT, FinalDecision.BLOCK}:
        if approval_result.approval_status == ApprovalStatus.PENDING:
            return {
                "success": True,
                "executed": False,
                "workflow_status": approval_result.approval_status.value,
                "approval": approval_result.model_dump(mode="json"),
                "decision": decision_result.model_dump(mode="json"),
                "execution": None,
            }
        raise HTTPException(
            status_code=403,
            detail=decision_result.decision_reason,
        )

    if approval_result.approval_status in {
        ApprovalStatus.PENDING,
        ApprovalStatus.REQUEST_CHANGES,
    }:
        return {
            "success": True,
            "executed": False,
            "workflow_status": approval_result.approval_status.value,
            "approval": approval_result.model_dump(mode="json"),
            "decision": decision_result.model_dump(mode="json"),
            "execution": None,
        }

    if approval_result.approval_status in {ApprovalStatus.REJECTED, ApprovalStatus.EXPIRED}:
        raise HTTPException(
            status_code=403,
            detail=approval_result.message or approval_result.reason,
        )

    exec_result = execute_authorized_workflow(
        command=command,
        nlu_result=nlu_result,
        capability_result=capability_result,
        risk_result=risk_result,
        decision_result=decision_result,
        approval_result=approval_result,
        auth_token=auth_token,
        approval_id=request.approval_id or approval_result.approval_id,
        approval_token=effective_approval_token,
        enhanced_auth_token=enhanced_auth_token,
        command_id=request.command_id or approval_result.command_id,
        idempotency_key=request.idempotency_key,
        payload=request.payload,
        untrusted_context=untrusted_context,
    )

    if not exec_result.success:
        if exec_result.audit_status == "FAILED":
            raise HTTPException(status_code=500, detail=exec_result.message)
        if exec_result.error and ("DUPLICATE" in exec_result.error or "replay" in exec_result.error.lower()):
            raise HTTPException(status_code=409, detail=exec_result.message)
        if exec_result.status in {
            ExecutionStatus.BLOCKED,
            ExecutionStatus.REJECTED,
            ExecutionStatus.PENDING_APPROVAL,
        }:
            raise HTTPException(status_code=403, detail=exec_result.message)
        if exec_result.status == ExecutionStatus.FAILED:
            raise HTTPException(status_code=400, detail=exec_result.message)

    ver_result = verify_execution_result(
        execution_result=exec_result,
        command=command,
        command_id=exec_result.command_id,
        nlu_result=nlu_result,
        risk_result=risk_result,
        decision_result=decision_result,
        approval_result=approval_result,
        payload=request.payload,
        untrusted_context=untrusted_context,
        persist=True,
    )
    if ver_result.persistence_status == "FAILED":
        raise HTTPException(
            status_code=500,
            detail=ver_result.failure_reason or "Verification persistence failed; failing closed.",
        )

    status_map = {
        VerificationStatus.VERIFIED: "COMPLETED_VERIFIED",
        VerificationStatus.PARTIALLY_VERIFIED: "COMPLETED_UNVERIFIED",
        VerificationStatus.NEEDS_REVIEW: "NEEDS_REVIEW",
        VerificationStatus.FAILED: "FAILED",
    }
    workflow_status = status_map.get(ver_result.verification_status, "FAILED")

    return {
        "success": ver_result.verification_status == VerificationStatus.VERIFIED,
        "executed": exec_result.success,
        "verified": ver_result.verification_status == VerificationStatus.VERIFIED,
        "workflow_status": workflow_status,
        "approval": approval_result.model_dump(mode="json"),
        "decision": decision_result.model_dump(mode="json"),
        "execution": exec_result.model_dump(mode="json"),
        "verification": ver_result.model_dump(mode="json"),
    }


@app.get("/api/executions")
def list_executions_api(
    module: str | None = Query(default=None),
    status: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    """List execution audit records visible to the authenticated caller."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = list_execution_records(
        actor_auth_token=auth_token,
        module=module,
        status=status,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving execution logs.")),
        )
    return result


@app.get("/api/executions/{execution_id}")
def get_execution_api(
    execution_id: str,
    authorization: str | None = Header(default=None),
):
    """Retrieve a single execution audit record by ID."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = get_execution_record(
        execution_id,
        actor_auth_token=auth_token,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving execution record.")),
        )
    return result


# --------------------------------------------------
# VERIFICATION AGENT ENDPOINTS (AUTHENTICATED)
# --------------------------------------------------

@app.get("/api/verifications")
def list_verifications_api(
    verification_status: str | None = Query(default=None),
    module: str | None = Query(default=None),
    execution_id: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    """List verification audit records visible to the authenticated caller."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = list_verification_records(
        actor_auth_token=auth_token,
        verification_status=verification_status,
        module=module,
        execution_id=execution_id,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving verification records.")),
        )
    return result


@app.get("/api/verifications/execution/{execution_id}")
def get_verification_by_execution_api(
    execution_id: str,
    authorization: str | None = Header(default=None),
):
    """Retrieve verification result(s) for an execution_id."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = get_verification_by_execution_id(
        execution_id,
        actor_auth_token=auth_token,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving verification by execution_id.")),
        )
    return result


@app.post("/api/verifications/execution/{execution_id}/verify")
def trigger_readonly_execution_verification_api(
    execution_id: str,
    authorization: str | None = Header(default=None),
):
    """
    Run read-only post-execution verification for an existing execution_id.
    Never triggers or repeats business mutations (CREATE/UPDATE/DELETE).
    """
    principal = _require_authenticated_principal(authorization)
    perms = set(principal.permissions)
    if not ({"approval:grant", "system:admin", "document:update"} & perms):
        raise HTTPException(
            status_code=403,
            detail="Insufficient backend permissions to trigger verification audits.",
        )

    exec_lookup = get_execution_record(
        execution_id,
        actor_auth_token=_extract_bearer_token(authorization, None) or "",
    )
    if not exec_lookup.get("success"):
        raise HTTPException(
            status_code=int(exec_lookup.get("status_code", 500)),
            detail=str(exec_lookup.get("message", "Execution lookup failed.")),
        )

    ver_result = verify_execution_result(
        execution_id=execution_id.strip(),
        persist=True,
    )
    if ver_result.persistence_status == "FAILED":
        raise HTTPException(
            status_code=500,
            detail=ver_result.failure_reason or "Verification persistence failed; failing closed.",
        )
    return {
        "success": ver_result.verification_status == VerificationStatus.VERIFIED,
        "verification": ver_result.model_dump(mode="json"),
    }


@app.get("/api/verifications/{verification_id}")
def get_verification_api(
    verification_id: str,
    authorization: str | None = Header(default=None),
):
    """Retrieve a single verification record by verification_id."""
    auth_token = _extract_bearer_token(authorization, None) or ""
    result = get_verification_record(
        verification_id,
        actor_auth_token=auth_token,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=str(result.get("message", "Failed retrieving verification record.")),
        )
    return result


# --------------------------------------------------
# ATTENDANCE MANAGEMENT AGENT
# --------------------------------------------------

@app.post("/api/agents/attendance/process")
def process_attendance(
    request: AttendanceProcessRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:read")

    try:
        result = process_attendance_records(
            records=request.records,
            department=request.department,
            threshold=request.threshold,
            condition=request.condition,
        )

        return {
            "success": True,
            "agent": "Attendance Agent",
            "result": result.model_dump(mode="json"),
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logging.exception("Attendance processing failed.")
        raise HTTPException(
            status_code=500,
            detail="Attendance processing failed.",
        )


# --------------------------------------------------
# STUDENT MANAGEMENT AGENT - MONGODB
# --------------------------------------------------

@app.post("/api/agents/students/register")
def register_student_api(
    request: StudentCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:create")

    try:
        result = register_student(request.model_dump())

        if not result.get("success"):
            raise HTTPException(
                status_code=409,
                detail=result.get("message", "Student registration failed."),
            )

        return {
            "success": True,
            "agent": "Student Management Agent",
            "result": result,
        }

    except HTTPException:
        raise

    except Exception:
        logging.exception("Student registration failed.")
        raise HTTPException(
            status_code=500,
            detail="Student registration failed. Check the backend terminal.",
        )


@app.get("/api/agents/students")
def search_students_api(
    name: str | None = None,
    department: str | None = None,
    year: int | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:read")

    try:
        result = search_students(
            name=name,
            department=department,
            year=year,
        )

        return {
            "success": True,
            "agent": "Student Management Agent",
            "result": result,
        }

    except Exception:
        logging.exception("Student search failed.")
        raise HTTPException(
            status_code=500,
            detail="Student search failed.",
        )


@app.get("/api/agents/students/{student_id}")
def get_student_api(
    student_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:read")

    try:
        result = get_student(student_id)

        if not result or not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=(result or {}).get("message", "Student not found."),
            )

        return {
            "success": True,
            "agent": "Student Management Agent",
            "result": result,
        }

    except HTTPException:
        raise

    except Exception:
        logging.exception("Student retrieval failed.")
        raise HTTPException(
            status_code=500,
            detail="Student retrieval failed.",
        )


@app.put("/api/agents/students/{student_id}")
def update_student_api(
    student_id: str,
    request: StudentUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:update")

    updates = request.model_dump(
        exclude_unset=True,
        exclude_none=True,
    )

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update.",
        )

    try:
        result = update_student(student_id, updates)

        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("message", "Student not found or update failed."),
            )

        return {
            "success": True,
            "agent": "Student Management Agent",
            "result": result,
        }

    except HTTPException:
        raise

    except Exception:
        logging.exception("Student update failed.")
        raise HTTPException(
            status_code=500,
            detail="Student update failed. Check the backend terminal.",
        )
# --------------------------------------------------
# SCHOLARSHIP MANAGEMENT AGENT
# --------------------------------------------------

@app.post("/api/agents/scholarships")
def create_scholarship_api(
    request: ScholarshipCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:create")
    try:
        result = create_scholarship(request.model_dump())

        if not result.get("success"):
            raise HTTPException(status_code=409, detail=result.get("message"))

        return {
            "success": True,
            "agent": "Scholarship Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Scholarship creation failed")
        raise HTTPException(status_code=500, detail="Scholarship creation failed")


@app.get("/api/agents/scholarships")
def search_scholarships_api(
    name: str | None = None,
    active: bool | None = None,
    year: int | None = None,
    department: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    try:
        return search_scholarships(name=name, active=active, year=year, department=department)

    except Exception:
        logging.exception("Scholarship search failed")
        raise HTTPException(status_code=500, detail="Scholarship search failed")


@app.post("/api/agents/scholarships/eligibility")
def check_scholarship_eligibility_api(
    request: ScholarshipApplicationRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    try:
        return check_eligibility(
            request.student_id,
            request.scholarship_id
        )

    except Exception:
        logging.exception("Eligibility check failed")
        raise HTTPException(status_code=500, detail="Eligibility check failed")


@app.post("/api/agents/scholarships/applications")
def apply_scholarship_api(
    request: ScholarshipApplicationRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:create")
    try:
        result = apply_for_scholarship(
            request.student_id,
            request.scholarship_id
        )

        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("message"))

        return result

    except HTTPException:
        raise
    except Exception:
        logging.exception("Scholarship application failed")
        raise HTTPException(status_code=500, detail="Scholarship application failed")


@app.get("/api/agents/scholarships/applications")
def search_scholarship_applications_api(
    student_id: str | None = None,
    scholarship_id: str | None = None,
    status: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    if principal.role == "STUDENT":
        if student_id and student_id != principal.user_id:
            raise HTTPException(
                status_code=403,
                detail="Students may only access their own scholarship applications.",
            )
        student_id = principal.user_id
    try:
        return search_applications(
            student_id=student_id,
            scholarship_id=scholarship_id,
            status=status
        )

    except Exception:
        logging.exception("Application search failed")
        raise HTTPException(status_code=500, detail="Application search failed")


@app.patch("/api/agents/scholarships/applications/{application_id}/status")
def update_scholarship_application_status_api(
    application_id: str,
    request: ScholarshipStatusUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:update")
    try:
        if request.status.strip().upper() != "UNDER_REVIEW":
            raise HTTPException(
                status_code=403,
                detail="Approval or rejection requires an authenticated human approval workflow."
            )

        return update_application_status(
            application_id=application_id,
            new_status=request.status,
            approved=False
        )

    except HTTPException:
        raise
    except Exception:
        logging.exception("Application status update failed")
        raise HTTPException(status_code=500, detail="Application status update failed")


@app.get("/api/agents/scholarships/{scholarship_id}")
def get_scholarship_api(
    scholarship_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    try:
        result = get_scholarship(scholarship_id)

        if not result.get("success"):
            raise HTTPException(status_code=404, detail="Scholarship not found")

        return result

    except HTTPException:
        raise
    except Exception:
        logging.exception("Scholarship retrieval failed")
        raise HTTPException(status_code=500, detail="Scholarship retrieval failed")

# --------------------------------------------------
# ADMISSION MANAGEMENT AGENT
# --------------------------------------------------

@app.post("/api/agents/admissions")
def create_admission_api(
    request: AdmissionCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:create")
    try:
        result = create_admission(request.model_dump())

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Admission Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Admission creation failed")
        raise HTTPException(
            status_code=500,
            detail="Admission creation failed"
        )


@app.get("/api/agents/admissions")
def search_admissions_api(
    applicant_name: str | None = None,
    program: str | None = None,
    status: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:read")
    try:
        return search_admissions(
            applicant_name=applicant_name,
            program=program,
            status=status
        )

    except Exception:
        logging.exception("Admission search failed")
        raise HTTPException(
            status_code=500,
            detail="Admission search failed"
        )


@app.get("/api/agents/admissions/{application_id}")
def get_admission_api(
    application_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:read")
    try:
        result = get_admission(application_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail="Admission application not found"
            )

        return result

    except HTTPException:
        raise
    except Exception:
        logging.exception("Admission retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Admission retrieval failed"
        )


@app.patch("/api/agents/admissions/{application_id}/status")
def update_admission_status_api(
    application_id: str,
    request: AdmissionStatusUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:update")
    try:
        if request.status.strip().upper() != "UNDER_REVIEW":
            raise HTTPException(
                status_code=403,
                detail="Approval or rejection requires authenticated human approval."
            )

        return update_admission_status(
            application_id=application_id,
            new_status=request.status
        )

    except HTTPException:
        raise
    except Exception:
        logging.exception("Admission status update failed")
        raise HTTPException(
            status_code=500,
            detail="Admission status update failed"
        )

# --------------------------------------------------
# EXAMINATION MANAGEMENT AGENT
# --------------------------------------------------

@app.post("/api/agents/examinations")
def create_examination_api(
    request: ExaminationCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:create")
    try:
        result = create_examination(request.model_dump())

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Examination Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Examination creation failed")
        raise HTTPException(
            status_code=500,
            detail="Examination creation failed"
        )


@app.get("/api/agents/examinations")
def search_examinations_api(
    exam_name: str | None = None,
    subject: str | None = None,
    department: str | None = None,
    status: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:read")
    try:
        return search_examinations(
            exam_name=exam_name,
            subject=subject,
            department=department,
            status=status
        )

    except Exception:
        logging.exception("Examination search failed")
        raise HTTPException(
            status_code=500,
            detail="Examination search failed"
        )


@app.get("/api/agents/examinations/{exam_id}")
def get_examination_api(
    exam_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:read")
    try:
        result = get_examination(exam_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail="Examination not found"
            )

        return result

    except HTTPException:
        raise
    except Exception:
        logging.exception("Examination retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Examination retrieval failed"
        )


@app.post("/api/agents/examinations/marks")
def record_student_marks_api(
    request: StudentMarksRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:create")
    try:
        result = record_student_marks(
            exam_id=request.exam_id,
            student_id=request.student_id,
            marks_obtained=request.marks_obtained
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Examination Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Student marks recording failed")
        raise HTTPException(
            status_code=500,
            detail="Student marks recording failed"
        )


@app.get("/api/agents/examinations/results/{student_id}")
def get_student_exam_results_api(
    student_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:read")
    if principal.role == "STUDENT" and student_id != principal.user_id:
        raise HTTPException(
            status_code=403,
            detail="Students may only view their own examination results.",
        )
    try:
        return get_student_exam_results(student_id)

    except Exception:
        logging.exception("Student examination results retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Student examination results retrieval failed"
        )


@app.post("/api/agents/examinations/{exam_id}/request-publication")
def request_exam_result_publication_api(
    exam_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:update")
    try:
        result = request_result_publication(exam_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Examination Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Result publication request failed")
        raise HTTPException(
            status_code=500,
            detail="Result publication request failed"
        )

# --------------------------------------------------
# FACULTY MANAGEMENT AGENT
# --------------------------------------------------

@app.post("/api/agents/faculty")
def create_faculty_api(
    request: FacultyCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:create")
    try:
        result = create_faculty(request.model_dump())

        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("message"))

        return {
            "success": True,
            "agent": "Faculty Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Faculty registration failed")
        raise HTTPException(status_code=500, detail="Faculty registration failed")


@app.get("/api/agents/faculty")
def search_faculty_api(
    name: str | None = None,
    department: str | None = None,
    designation: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:read")
    try:
        return search_faculty(
            name=name,
            department=department,
            designation=designation
        )
    except Exception:
        logging.exception("Faculty search failed")
        raise HTTPException(status_code=500, detail="Faculty search failed")


@app.get("/api/agents/faculty/{faculty_id}")
def get_faculty_api(
    faculty_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:read")
    try:
        result = get_faculty(faculty_id)

        if not result.get("success"):
            raise HTTPException(status_code=404, detail=result.get("message"))

        return result

    except HTTPException:
        raise
    except Exception:
        logging.exception("Faculty retrieval failed")
        raise HTTPException(status_code=500, detail="Faculty retrieval failed")


@app.patch("/api/agents/faculty/{faculty_id}")
def update_faculty_api(
    faculty_id: str,
    request: FacultyUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:update")
    try:
        result = update_faculty(
            faculty_id,
            request.model_dump(exclude_unset=True, exclude_none=True)
        )

        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("message"))

        return {
            "success": True,
            "agent": "Faculty Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Faculty update failed")
        raise HTTPException(status_code=500, detail="Faculty update failed")


@app.delete("/api/agents/faculty/{faculty_id}")
def delete_faculty_api(
    faculty_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:delete")
    # Deletion remains disabled until authenticated human approval is implemented.
    result = delete_faculty(faculty_id, approved=False)

    raise HTTPException(
        status_code=403,
        detail=result.get("message")
    )

# --------------------------------------------------
# RESEARCH MANAGEMENT AGENT
# --------------------------------------------------

@app.post("/api/agents/research")
def create_research_project_api(
    request: ResearchCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:create")
    try:
        result = create_research_project(request.model_dump())

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Research Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Research project creation failed")
        raise HTTPException(
            status_code=500,
            detail="Research project creation failed"
        )


@app.get("/api/agents/research")
def search_research_projects_api(
    title: str | None = None,
    department: str | None = None,
    student_id: str | None = None,
    guide_id: str | None = None,
    status: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:read")
    try:
        return search_research_projects(
            title=title,
            department=department,
            student_id=student_id,
            guide_id=guide_id,
            status=status
        )

    except Exception:
        logging.exception("Research project search failed")
        raise HTTPException(
            status_code=500,
            detail="Research project search failed"
        )


@app.get("/api/agents/research/{project_id}")
def get_research_project_api(
    project_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:read")
    try:
        result = get_research_project(project_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=404,
                detail=result.get("message")
            )

        return result

    except HTTPException:
        raise
    except Exception:
        logging.exception("Research project retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Research project retrieval failed"
        )


@app.patch("/api/agents/research/{project_id}")
def update_research_project_api(
    project_id: str,
    request: ResearchUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:update")
    try:
        result = update_research_project(
            project_id,
            request.model_dump(exclude_unset=True, exclude_none=True)
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Research Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Research project update failed")
        raise HTTPException(
            status_code=500,
            detail="Research project update failed"
        )


@app.post("/api/agents/research/{project_id}/request-approval")
def request_research_approval_api(
    project_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:update")
    try:
        result = request_research_approval(project_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Research Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Research approval request failed")
        raise HTTPException(
            status_code=500,
            detail="Research approval request failed"
        )

# --------------------------------------------------
# DOCUMENT MANAGEMENT AGENT
# --------------------------------------------------

@app.post("/api/agents/documents/upload")
async def upload_document_api(
    file: UploadFile = File(...),
    owner_id: str = Form(...),
    owner_type: str = Form(...),
    document_type: str = Form(...),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    upload_stub = {
        "owner_id": owner_id.strip(),
        "owner_type": owner_type.strip().upper(),
        "uploaded_by": principal.user_id,
    }
    allowed, deny_reason = authorize_document_access(
        upload_stub,
        actor_id=principal.user_id,
        actor_role=principal.role,
        actor_permissions=principal.permissions,
        operation="upload",
    )
    if not allowed:
        audit_document_access_denial(
            document_id="UPLOAD_ATTEMPT",
            actor_id=principal.user_id,
            actor_role=principal.role,
            operation="upload",
            reason=deny_reason or "Unauthorized document upload attempt.",
        )
        raise HTTPException(status_code=403, detail=deny_reason or "Access denied.")

    try:
        file_content = await file.read(MAX_FILE_SIZE + 1)
        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"File size exceeds the maximum limit of {MAX_FILE_SIZE // (1024 * 1024)} MB.",
            )

        result = upload_document(
            file_name=file.filename or "",
            file_content=file_content,
            owner_id=owner_id,
            owner_type=owner_type,
            document_type=document_type,
            uploaded_by=principal.user_id,
            uploaded_by_role=principal.role,
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Document Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Document upload failed")
        raise HTTPException(
            status_code=500,
            detail="Document upload failed"
        )


@app.get("/api/agents/documents")
def search_documents_api(
    owner_id: str | None = None,
    owner_type: str | None = None,
    document_type: str | None = None,
    status: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "document:read")
    if principal.role in {"STUDENT", "FACULTY"} and owner_id and owner_id.strip() != principal.user_id:
        raise HTTPException(status_code=403, detail="Access denied: you may only list your own documents.")
    try:
        res = search_documents(
            owner_id=owner_id,
            owner_type=owner_type,
            document_type=document_type,
            status=status,
        )
        if not res.get("success"):
            raise HTTPException(status_code=500, detail=res.get("message") or "Document search failed.")
        accessible = filter_accessible_documents(
            res.get("documents") or [],
            actor_id=principal.user_id,
            actor_role=principal.role,
            actor_permissions=principal.permissions,
            operation="read",
        )
        return {
            "success": True,
            "count": len(accessible),
            "documents": accessible,
        }

    except Exception:
        logging.exception("Document search failed")
        raise HTTPException(
            status_code=500,
            detail="Document search failed"
        )


@app.get("/api/agents/documents/{document_id}")
def get_document_api(
    document_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    try:
        doc = _authorize_and_fetch_document(document_id, principal, operation="read")
        return {"success": True, "document": doc}

    except HTTPException:
        raise
    except Exception:
        logging.exception("Document retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Document retrieval failed"
        )


class DocumentProcessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    use_ai: bool = True


def _require_authenticated_principal(authorization: str | None) -> Any:
    auth_token = _extract_bearer_token(authorization, None)
    principal = verify_backend_auth_token(auth_token)
    if not principal.authenticated or not principal.user_id:
        raise HTTPException(
            status_code=401,
            detail="Valid backend authentication is required.",
        )
    return principal


def _authorize_and_fetch_document(
    document_id: str,
    principal: Any,
    *,
    operation: str,
) -> dict[str, Any]:
    clean_id = (document_id or "").strip()
    if not clean_id:
        raise HTTPException(status_code=400, detail="document_id is required.")

    lookup = get_document(clean_id)
    if not lookup.get("success") or not isinstance(lookup.get("document"), dict):
        msg = lookup.get("message") or "Document not found"
        status_code = 500 if "failed" in str(msg).lower() else 404
        raise HTTPException(status_code=status_code, detail=msg)

    doc_record = lookup["document"]
    allowed, deny_reason = authorize_document_access(
        doc_record,
        actor_id=principal.user_id,
        actor_role=principal.role,
        actor_permissions=principal.permissions,
        operation=operation,
    )
    if not allowed:
        audit_document_access_denial(
            document_id=clean_id,
            actor_id=principal.user_id,
            actor_role=principal.role,
            operation=operation,
            reason=deny_reason or "Unauthorized document access.",
        )
        raise HTTPException(status_code=403, detail=deny_reason or "Access denied.")
    return doc_record


# --------------------------------------------------
# DOCUMENT INTELLIGENCE ENDPOINTS (AUTHENTICATED)
# --------------------------------------------------

@app.post("/api/documents/upload")
async def upload_document_intelligence_api(
    file: UploadFile = File(...),
    owner_id: str = Form(...),
    owner_type: str = Form(...),
    document_type: str = Form(...),
    allow_duplicate: bool = Form(default=False),
    auto_process: bool = Form(default=False),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    upload_stub = {
        "owner_id": owner_id.strip(),
        "owner_type": owner_type.strip().upper(),
        "uploaded_by": principal.user_id,
    }
    allowed, deny_reason = authorize_document_access(
        upload_stub,
        actor_id=principal.user_id,
        actor_role=principal.role,
        actor_permissions=principal.permissions,
        operation="upload",
    )
    if not allowed:
        audit_document_access_denial(
            document_id="UPLOAD_ATTEMPT",
            actor_id=principal.user_id,
            actor_role=principal.role,
            operation="upload",
            reason=deny_reason or "Unauthorized document upload attempt.",
        )
        raise HTTPException(status_code=403, detail=deny_reason or "Access denied.")

    try:
        file_content = await file.read(MAX_FILE_SIZE + 1)
    except Exception:
        logging.exception("Failed reading uploaded document stream")
        raise HTTPException(status_code=400, detail="Unable to read uploaded file.")

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File size exceeds maximum allowed {MAX_FILE_SIZE // (1024 * 1024)} MB limit.",
        )

    result = upload_document(
        file_name=file.filename or "",
        file_content=file_content,
        owner_id=owner_id,
        owner_type=owner_type,
        document_type=document_type,
        mime_type=file.content_type,
        uploaded_by=principal.user_id,
        uploaded_by_role=principal.role,
        allow_duplicate=allow_duplicate,
    )
    if not result.get("success"):
        if result.get("duplicate"):
            raise HTTPException(status_code=409, detail=result.get("message"))
        if result.get("audit_logged") is False:
            raise HTTPException(status_code=500, detail=result.get("message"))
        raise HTTPException(status_code=400, detail=result.get("message"))

    response_payload = dict(result)
    if auto_process and result.get("document_id"):
        proc_ok, proc_deny = authorize_document_access(
            upload_stub,
            actor_id=principal.user_id,
            actor_role=principal.role,
            actor_permissions=principal.permissions,
            operation="process",
        )
        if not proc_ok:
            raise HTTPException(status_code=403, detail=proc_deny or "Access denied.")
        proc_result = process_document(
            result["document_id"],
            actor_id=principal.user_id,
            actor_role=principal.role,
        )
        if not proc_result.get("success") and proc_result.get("status_code") == 500:
            raise HTTPException(status_code=500, detail=proc_result.get("message"))
        response_payload["processing"] = proc_result

    return response_payload


@app.get("/api/documents")
def list_documents_intelligence_api(
    owner_id: str | None = None,
    owner_type: str | None = None,
    document_type: str | None = None,
    status: str | None = None,
    validation_status: str | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    perms = set(principal.permissions)
    if "document:read" not in perms:
        audit_document_access_denial(
            document_id="SEARCH",
            actor_id=principal.user_id,
            actor_role=principal.role,
            operation="read",
            reason="Missing document:read permission.",
        )
        raise HTTPException(status_code=403, detail="Insufficient permissions to read documents.")

    if principal.role in {"STUDENT", "FACULTY"}:
        if owner_id and owner_id.strip() != principal.user_id:
            audit_document_access_denial(
                document_id="SEARCH",
                actor_id=principal.user_id,
                actor_role=principal.role,
                operation="read",
                reason="Cross-user document query rejected.",
            )
            raise HTTPException(
                status_code=403,
                detail="Access denied: you may only list your own documents.",
            )
        if (
            principal.role == "STUDENT"
            and owner_type
            and owner_type.strip().upper() in {"FACULTY", "INSTITUTION"}
        ):
            audit_document_access_denial(
                document_id="SEARCH",
                actor_id=principal.user_id,
                actor_role=principal.role,
                operation="read",
                reason="Student attempted restricted document search.",
            )
            raise HTTPException(
                status_code=403,
                detail="Access denied: students cannot search faculty or institutional documents.",
            )

    res = search_documents(
        owner_id=owner_id,
        owner_type=owner_type,
        document_type=document_type,
        status=status,
        validation_status=validation_status,
    )
    if not res.get("success"):
        raise HTTPException(status_code=500, detail=res.get("message") or "Document search failed.")

    accessible = filter_accessible_documents(
        res.get("documents") or [],
        actor_id=principal.user_id,
        actor_role=principal.role,
        actor_permissions=principal.permissions,
    )
    return {
        "success": True,
        "count": len(accessible),
        "documents": accessible,
    }


@app.get("/api/documents/{document_id}")
def get_document_intelligence_api(
    document_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    doc = _authorize_and_fetch_document(document_id, principal, operation="read")
    return {"success": True, "document": doc}


@app.post("/api/documents/{document_id}/process")
def process_document_intelligence_api(
    document_id: str,
    request: DocumentProcessRequest | None = None,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _authorize_and_fetch_document(document_id, principal, operation="process")
    use_ai = request.use_ai if request is not None else True
    result = process_document(
        document_id,
        actor_id=principal.user_id,
        actor_role=principal.role,
        use_ai=use_ai,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 500)),
            detail=result.get("message") or "Document processing failed.",
        )
    return result


@app.get("/api/documents/{document_id}/extraction")
def get_document_extraction_api(
    document_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _authorize_and_fetch_document(document_id, principal, operation="read")
    result = get_document_extraction(document_id)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 404)),
            detail=result.get("message") or "Document extraction not found.",
        )
    return result


@app.get("/api/documents/{document_id}/validation")
def get_document_validation_api(
    document_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _authorize_and_fetch_document(document_id, principal, operation="read")
    result = get_document_validation(document_id)
    if not result.get("success"):
        raise HTTPException(
            status_code=int(result.get("status_code", 404)),
            detail=result.get("message") or "Document validation not found.",
        )
    return result


@app.post("/api/agents/documents/{document_id}/request-verification")
def request_document_verification_api(
    document_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _authorize_and_fetch_document(document_id, principal, operation="update")
    try:
        result = request_document_verification(document_id)

        if not result.get("success"):
            raise HTTPException(
                status_code=400,
                detail=result.get("message")
            )

        return {
            "success": True,
            "agent": "Document Management Agent",
            "result": result
        }

    except HTTPException:
        raise
    except Exception:
        logging.exception("Document verification request failed")
        raise HTTPException(
            status_code=500,
            detail="Document verification request failed"
        )


# --------------------------------------------------
# SHARED RBAC / APPROVAL / ERROR HELPERS
# --------------------------------------------------

def _require_permission(principal: Any, permission: str) -> None:
    if permission not in set(principal.permissions or []):
        raise HTTPException(
            status_code=403,
            detail=f"Role '{principal.role}' lacks permission '{permission}'.",
        )


def _raise_domain_error(result: dict[str, Any], *, default_status: int = 400) -> None:
    msg = str(result.get("message") or "Operation failed.")
    lowered = msg.lower()
    if result.get("status") == "PENDING_APPROVAL" or "human approval required" in lowered:
        raise HTTPException(status_code=403, detail=msg)
    if "not found" in lowered:
        raise HTTPException(status_code=404, detail=msg)
    if any(k in lowered for k in ("already exists", "duplicate", "already applied", "already recorded")):
        raise HTTPException(status_code=409, detail=msg)
    raise HTTPException(status_code=default_status, detail=msg)


def _require_rest_approval(
    *,
    principal: Any,
    module: str,
    action_type: ActionType,
    target_id: str,
    approval_id: str | None = None,
    approval_token: str | None = None,
    approval_command: str | None = None,
    consume: bool = True,
) -> dict[str, Any]:
    clean_aid = (approval_id or "").strip() or None
    clean_tok = (approval_token or "").strip() or None
    if not clean_aid and not clean_tok:
        raise HTTPException(
            status_code=403,
            detail="Human approval (X-Approval-Id or X-Approval-Token) is required for this operation.",
        )
    cmd = (approval_command or "").strip() or f"{action_type.value} {module} {target_id}"
    target_parts = [part.strip() for part in str(target_id or "").split(":") if part.strip()]
    for part in target_parts:
        if not re.search(
            rf"(?<![A-Za-z0-9_:-]){re.escape(part)}(?![A-Za-z0-9_:-])",
            cmd,
            re.IGNORECASE,
        ):
            raise HTTPException(
                status_code=403,
                detail=f"Approval target mismatch: approved command does not authorize target '{target_id}'.",
            )
    if clean_aid:
        ok, apr_req, reason = verify_and_consume_approval_record(
            approval_id=clean_aid,
            command=cmd,
            user_id=principal.user_id,
            module=module,
            action_type=action_type.value,
            consume=consume,
        )
        if not ok or not apr_req:
            raise HTTPException(status_code=403, detail=reason or "Human approval verification failed.")
        return {
            "approval_id": apr_req.approval_id,
            "approved_by": apr_req.decided_by,
            "consumed": apr_req.consumed,
        }

    ok, aid, approver_id, reason = verify_approval_token(
        clean_tok,
        command=cmd,
        module=module,
        action_type=action_type,
    )
    if not ok:
        raise HTTPException(status_code=403, detail=reason or "Approval token verification failed.")
    if approver_id and approver_id == principal.user_id:
        raise HTTPException(status_code=403, detail="Separation-of-duties violation: requester cannot self-approve.")
    return {"approval_id": aid, "approved_by": approver_id, "consumed": False}


# --------------------------------------------------
# AUTHENTICATION ENDPOINTS (/api/auth/*)
# --------------------------------------------------

@app.post("/api/auth/login")
def login_api(request: LoginRequest):
    auth_result = authenticate_user(request.username, request.password)
    if not auth_result:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    return auth_result


@app.get("/api/auth/me")
def get_current_user_api(authorization: str | None = Header(default=None)):
    principal = _require_authenticated_principal(authorization)
    return {
        "success": True,
        "authenticated": True,
        "user_id": principal.user_id,
        "role": principal.role,
        "permissions": list(principal.permissions or []),
        "auth_source": principal.auth_source,
    }


# --------------------------------------------------
# UNIFIED LANGGRAPH ORCHESTRATOR ENDPOINT
# --------------------------------------------------

@app.post("/api/orchestrator/run")
def run_orchestrator_api(
    request: OrchestratorRunRequest,
    authorization: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_enhanced_auth_token: str | None = Header(default=None),
):
    command = request.command.strip()
    if not command:
        raise HTTPException(status_code=400, detail="Command cannot be empty.")

    auth_token = _extract_bearer_token(authorization, request.auth_token)
    principal = verify_backend_auth_token(auth_token)
    if not principal.authenticated or not principal.user_id:
        raise HTTPException(
            status_code=401,
            detail="Valid backend authentication is required to invoke the orchestrator.",
        )

    approval_token = (x_approval_token or request.approval_token or "").strip() or None
    approval_id = (x_approval_id or request.approval_id or "").strip() or None
    enhanced_token = (x_enhanced_auth_token or request.enhanced_auth_token or "").strip() or None
    untrusted_context = _extract_untrusted_context(request)

    initial_state: dict[str, Any] = {
        "user_command": command,
        "command_id": request.command_id or f"CMD-{uuid4().hex[:10].upper()}",
        "idempotency_key": request.idempotency_key,
        "execution_payload": request.payload,
        "auth_token": auth_token,
        "document_id": request.document_id,
        "approval_id": approval_id,
        "approval_token": approval_token,
        "enhanced_auth_token": enhanced_token,
        "user_context": untrusted_context,
    }

    try:
        final_state = nexora_workflow.invoke(initial_state)
    except Exception:
        logging.exception("Unified orchestrator workflow invocation failed.")
        raise HTTPException(status_code=500, detail="Orchestrator workflow execution failed.")

    workflow_status = str(final_state.get("workflow_status") or "FAILED")
    recent_commands.append(
        {
            "command_id": initial_state["command_id"],
            "command": command,
            "user_id": principal.user_id,
            "role": principal.role,
            "workflow_status": workflow_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

    return {
        "success": workflow_status in {"COMPLETED_VERIFIED", "COMPLETED"},
        "workflow_status": workflow_status,
        "command_id": initial_state["command_id"],
        "response": final_state.get("response"),
        "error": final_state.get("error"),
        "nlu_result": final_state.get("nlu_result"),
        "capability_result": final_state.get("capability_result"),
        "planning_result": final_state.get("planning_result"),
        "document_intelligence_result": final_state.get("document_intelligence_result"),
        "risk_result": final_state.get("risk_result"),
        "decision_result": final_state.get("decision_result"),
        "approval_result": final_state.get("approval_result"),
        "execution_result": final_state.get("execution_result"),
        "verification_result": final_state.get("verification_result"),
    }


# --------------------------------------------------
# DOCUMENT DELETE (AUTHENTICATED + APPROVED)
# --------------------------------------------------

@app.delete("/api/documents/{document_id}")
def delete_document_intelligence_api(
    document_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _authorize_and_fetch_document(document_id, principal, operation="delete")
    _require_rest_approval(
        principal=principal,
        module="Document Management",
        action_type=ActionType.DELETE,
        target_id=document_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_document(document_id, approved=True, delete_file=True)
    if not result.get("success"):
        _raise_domain_error(result)
    return result


# --------------------------------------------------
# AUTHENTICATED DOMAIN REST ENDPOINTS (/api/<module>*)
# --------------------------------------------------

@app.post("/api/students", status_code=201)
def create_student_rest_api(
    request: StudentCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:create")
    result = register_student(request.model_dump())
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/students")
def list_students_rest_api(
    name: str | None = Query(default=None),
    department: str | None = Query(default=None),
    year: int | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:read")
    return search_students(name=name, department=department, year=year)


@app.get("/api/students/{student_id}")
def get_student_rest_api(
    student_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:read")
    result = get_student(student_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.patch("/api/students/{student_id}")
def update_student_rest_api(
    student_id: str,
    request: StudentUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:update")
    updates = request.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")
    result = update_student(student_id, updates)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.delete("/api/students/{student_id}")
def delete_student_rest_api(
    student_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "student:delete")
    _require_rest_approval(
        principal=principal,
        module="Student Management",
        action_type=ActionType.DELETE,
        target_id=student_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_student(student_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/scholarships", status_code=201)
def create_scholarship_rest_api(
    request: ScholarshipCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:create")
    result = create_scholarship(request.model_dump())
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/scholarships")
def list_scholarships_rest_api(
    name: str | None = Query(default=None),
    active: bool | None = Query(default=None),
    year: int | None = Query(default=None),
    department: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    return search_scholarships(name=name, active=active, year=year, department=department)


@app.get("/api/scholarships/applications")
def list_scholarship_applications_rest_api(
    student_id: str | None = Query(default=None),
    scholarship_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    if principal.role == "STUDENT":
        if student_id and student_id != principal.user_id:
            raise HTTPException(status_code=403, detail="Students may only access their own scholarship applications.")
        student_id = principal.user_id
    return search_applications(student_id=student_id, scholarship_id=scholarship_id, status=status)


@app.get("/api/scholarships/applications/{application_id}")
def get_scholarship_application_rest_api(
    application_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    result = get_application(application_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    app_doc = result.get("application") or {}
    if principal.role == "STUDENT" and app_doc.get("student_id") != principal.user_id:
        raise HTTPException(status_code=403, detail="Students may only view their own applications.")
    return result


@app.post("/api/scholarships/eligibility")
def check_scholarship_eligibility_rest_api(
    request: ScholarshipEligibilityRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    if request.scholarship_id:
        result = check_eligibility(request.student_id, request.scholarship_id)
    else:
        result = check_student_eligible_scholarships(request.student_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/scholarships/applications", status_code=201)
def apply_scholarship_rest_api(
    request: ScholarshipApplicationRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:create")
    result = apply_for_scholarship(request.student_id, request.scholarship_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.patch("/api/scholarships/applications/{application_id}/status")
def update_scholarship_application_status_rest_api(
    application_id: str,
    request: ScholarshipStatusUpdateRequest,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:update")
    new_status = request.status.strip().upper()
    needs_approval = new_status in {"APPROVED", "REJECTED"}
    if needs_approval:
        _require_rest_approval(
            principal=principal,
            module="Scholarship Management",
            action_type=ActionType.UPDATE,
            target_id=application_id,
            approval_id=x_approval_id,
            approval_token=x_approval_token,
            approval_command=x_approval_command,
        )
    result = update_application_status(application_id, new_status, approved=needs_approval)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/scholarships/{scholarship_id}")
def get_scholarship_rest_api(
    scholarship_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:read")
    result = get_scholarship(scholarship_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.delete("/api/scholarships/{scholarship_id}")
def delete_scholarship_rest_api(
    scholarship_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "scholarship:delete")
    _require_rest_approval(
        principal=principal,
        module="Scholarship Management",
        action_type=ActionType.DELETE,
        target_id=scholarship_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_scholarship(scholarship_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/attendance", status_code=201)
def add_attendance_rest_api(
    record: AttendanceRecord,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:create")
    result = add_attendance_record(record)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/attendance/process")
def process_attendance_rest_api(
    request: AttendanceProcessRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:read")
    return process_attendance_records(
        records=request.records,
        department=request.department,
        threshold=request.threshold,
        condition=request.condition,
    )


@app.get("/api/attendance")
def search_attendance_rest_api(
    department: str | None = Query(default=None),
    threshold: float = Query(default=75.0, ge=0, le=100),
    condition: str = Query(default="below"),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:read")
    if department:
        return search_attendance(department=department, threshold=threshold, condition=condition)
    return search_attendance(department=None, threshold=threshold, condition=condition)


@app.get("/api/attendance/summary")
def attendance_summary_rest_api(
    department: str | None = Query(default=None),
    low_threshold: float = Query(default=75.0, ge=0, le=100),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:read")
    return generate_attendance_summary(department=department, low_threshold=low_threshold)


@app.get("/api/attendance/{student_id}")
def get_attendance_rest_api(
    student_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:read")
    result = get_attendance_record(student_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.patch("/api/attendance/{student_id}")
def update_attendance_rest_api(
    student_id: str,
    request: AttendanceUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:update")
    updates = request.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")
    result = update_attendance_record(student_id, updates)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.delete("/api/attendance/{student_id}")
def delete_attendance_rest_api(
    student_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "attendance:delete")
    _require_rest_approval(
        principal=principal,
        module="Attendance Management",
        action_type=ActionType.DELETE,
        target_id=student_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_attendance_record(student_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/admissions", status_code=201)
def create_admission_rest_api(
    request: AdmissionCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:create")
    result = create_admission(request.model_dump())
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/admissions")
def list_admissions_rest_api(
    status: str | None = Query(default=None),
    program: str | None = Query(default=None),
    applicant_name: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:read")
    return search_admissions(status=status, program=program, applicant_name=applicant_name)


@app.get("/api/admissions/{application_id}")
def get_admission_rest_api(
    application_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:read")
    result = get_admission(application_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.get("/api/admissions/{application_id}/progress")
def get_admission_progress_rest_api(
    application_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:read")
    result = get_admission_progress(application_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.patch("/api/admissions/{application_id}/status")
def update_admission_status_rest_api(
    application_id: str,
    request: AdmissionStatusUpdateRequest,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:update")
    new_status = request.status.strip().upper()
    needs_approval = new_status in {"APPROVED", "REJECTED"}
    if needs_approval:
        _require_rest_approval(
            principal=principal,
            module="Admission Management",
            action_type=ActionType.UPDATE,
            target_id=application_id,
            approval_id=x_approval_id,
            approval_token=x_approval_token,
            approval_command=x_approval_command,
        )
    result = update_admission_status(application_id, new_status, approved=needs_approval)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.delete("/api/admissions/{application_id}")
def delete_admission_rest_api(
    application_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "admission:delete")
    _require_rest_approval(
        principal=principal,
        module="Admission Management",
        action_type=ActionType.DELETE,
        target_id=application_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_admission(application_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/examinations", status_code=201)
def create_examination_rest_api(
    request: ExaminationCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:create")
    result = create_examination(request.model_dump())
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/examinations")
def list_examinations_rest_api(
    subject: str | None = Query(default=None),
    department: str | None = Query(default=None),
    status: str | None = Query(default=None),
    published: bool | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:read")
    return search_examinations(
        subject=subject,
        department=department,
        status=status,
        published=published,
    )


@app.post("/api/examinations/marks", status_code=201)
def record_marks_rest_api(
    request: StudentMarksRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:create")
    result = record_student_marks(request.exam_id, request.student_id, request.marks_obtained)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.patch("/api/examinations/marks")
def update_marks_rest_api(
    request: StudentMarksRequest,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:update")
    _require_rest_approval(
        principal=principal,
        module="Examination Management",
        action_type=ActionType.UPDATE,
        target_id=f"{request.exam_id}:{request.student_id}",
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = update_student_marks(request.exam_id, request.student_id, request.marks_obtained, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/examinations/results/{student_id}")
def get_student_exam_results_rest_api(
    student_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:read")
    if principal.role == "STUDENT" and student_id != principal.user_id:
        raise HTTPException(status_code=403, detail="Students may only view their own examination results.")
    return get_student_exam_results(student_id)


@app.get("/api/examinations/{exam_id}")
def get_examination_rest_api(
    exam_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:read")
    result = get_examination(exam_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.get("/api/examinations/{exam_id}/statistics")
def get_examination_statistics_rest_api(
    exam_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:read")
    result = calculate_exam_statistics(exam_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.post("/api/examinations/{exam_id}/request-publication")
def request_exam_publication_rest_api(
    exam_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:update")
    result = request_result_publication(exam_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/examinations/{exam_id}/publish")
def publish_exam_results_rest_api(
    exam_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:update")
    _require_rest_approval(
        principal=principal,
        module="Examination Management",
        action_type=ActionType.UPDATE,
        target_id=exam_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = publish_examination_results(exam_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.delete("/api/examinations/{exam_id}")
def delete_examination_rest_api(
    exam_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "examination:delete")
    _require_rest_approval(
        principal=principal,
        module="Examination Management",
        action_type=ActionType.DELETE,
        target_id=exam_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_examination(exam_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/faculty", status_code=201)
def create_faculty_rest_api(
    request: FacultyCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:create")
    result = create_faculty(request.model_dump())
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/faculty")
def list_faculty_rest_api(
    name: str | None = Query(default=None),
    department: str | None = Query(default=None),
    designation: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:read")
    return search_faculty(name=name, department=department, designation=designation)


@app.get("/api/faculty/{faculty_id}")
def get_faculty_rest_api(
    faculty_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:read")
    result = get_faculty(faculty_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.patch("/api/faculty/{faculty_id}")
def update_faculty_rest_api(
    faculty_id: str,
    request: FacultyUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:update")
    updates = request.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")
    result = update_faculty(faculty_id, updates)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.delete("/api/faculty/{faculty_id}")
def delete_faculty_rest_api(
    faculty_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "faculty:delete")
    _require_rest_approval(
        principal=principal,
        module="Faculty Management",
        action_type=ActionType.DELETE,
        target_id=faculty_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_faculty(faculty_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/research", status_code=201)
def create_research_rest_api(
    request: ResearchCreateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:create")
    result = create_research_project(request.model_dump())
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.get("/api/research")
def list_research_rest_api(
    department: str | None = Query(default=None),
    status: str | None = Query(default=None),
    student_id: str | None = Query(default=None),
    guide_id: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:read")
    return search_research_projects(department=department, status=status, student_id=student_id, guide_id=guide_id)


@app.get("/api/research/{project_id}")
def get_research_rest_api(
    project_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:read")
    result = get_research_project(project_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.get("/api/research/{project_id}/progress")
def get_research_progress_rest_api(
    project_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:read")
    result = track_research_progress(project_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=404)
    return result


@app.patch("/api/research/{project_id}")
def update_research_rest_api(
    project_id: str,
    request: ResearchUpdateRequest,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:update")
    updates = request.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")
    result = update_research_project(project_id, updates)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.post("/api/research/{project_id}/request-approval")
def request_research_approval_rest_api(
    project_id: str,
    authorization: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:update")
    result = request_research_approval(project_id)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.patch("/api/research/{project_id}/status")
def update_research_status_rest_api(
    project_id: str,
    request: ResearchStatusUpdateRequest,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:update")
    new_status = request.status.strip().upper()
    needs_approval = new_status in {"APPROVED", "REJECTED"}
    if needs_approval:
        _require_rest_approval(
            principal=principal,
            module="Research Management",
            action_type=ActionType.UPDATE,
            target_id=project_id,
            approval_id=x_approval_id,
            approval_token=x_approval_token,
            approval_command=x_approval_command,
        )
    result = update_research_status(project_id, new_status, approved=needs_approval)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result


@app.delete("/api/research/{project_id}")
def delete_research_rest_api(
    project_id: str,
    authorization: str | None = Header(default=None),
    x_approval_id: str | None = Header(default=None),
    x_approval_token: str | None = Header(default=None),
    x_approval_command: str | None = Header(default=None),
):
    principal = _require_authenticated_principal(authorization)
    _require_permission(principal, "research:delete")
    _require_rest_approval(
        principal=principal,
        module="Research Management",
        action_type=ActionType.DELETE,
        target_id=project_id,
        approval_id=x_approval_id,
        approval_token=x_approval_token,
        approval_command=x_approval_command,
    )
    result = delete_research_project(project_id, approved=True)
    if not result.get("success"):
        _raise_domain_error(result, default_status=400)
    return result
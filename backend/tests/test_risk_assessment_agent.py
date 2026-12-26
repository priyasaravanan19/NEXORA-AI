import logging
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

# Ensure backend/ is on sys.path regardless of invocation working directory.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.nlu_agent import Entity, MessageType, NLUResult
from app.agents.planning_agent import create_execution_plan
from app.agents.risk_decision_agent import (
    ActionType,
    DecisionStatus,
    ImpactLevel,
    ReversibilityLevel,
    RiskLevel,
    assess_command_risk,
    assess_workflow_risk,
    compute_command_digest,
    issue_approval_token,
    issue_backend_auth_token,
    issue_enhanced_auth_token,
)

# Patch PyMongo Collection.create_index before importing orchestrator/main because
# attendance_agent.py calls create_index() at module import time against MongoDB Atlas.
with patch("pymongo.collection.Collection.create_index", return_value="mocked_idx"):
    import app.main as app_main
    import app.orchestrator as orchestrator


def make_nlu(
    *,
    intent: str,
    module: str | None,
    requested_actions: list[str],
    entities: list[tuple[str, str]] | None = None,
    missing_information: list[str] | None = None,
    confidence: float = 0.95,
    domain: str = "EDUCATION",
    message_type: MessageType = MessageType.WORKFLOW_REQUEST,
    requires_workflow: bool = True,
) -> NLUResult:
    return NLUResult(
        message_type=message_type,
        domain=domain,
        intent=intent,
        module=module,
        requested_actions=requested_actions,
        entities=[Entity(name=k, value=v) for k, v in (entities or [])],
        missing_information=missing_information or [],
        requires_workflow=requires_workflow,
        clarification_question=None,
        assistant_reply="Understood.",
        confidence=confidence,
    )


class TestRiskClassification(unittest.TestCase):
    """Test cases covering all four risk categories and operation types."""

    def setUp(self) -> None:
        self.mock_collection = MagicMock()
        self.mock_decision_collection = MagicMock()
        self.mock_approval_requests = MagicMock()
        self.mock_approval_requests.find_one.return_value = None
        self.mock_approval_history = MagicMock()
        self.mock_execution_logs = MagicMock()
        self.mock_execution_idempotency = MagicMock()
        self.mock_execution_idempotency.find_one.return_value = None
        self.db_patcher = patch(
            "app.agents.risk_decision_agent.database",
            new={"risk_assessments": self.mock_collection},
        )
        self.decision_db_patcher = patch(
            "app.agents.decision_agent.database",
            new={"decision_logs": self.mock_decision_collection},
        )
        self.approval_db_patcher = patch(
            "app.agents.approval_agent.database",
            new={
                "approval_requests": self.mock_approval_requests,
                "approval_history": self.mock_approval_history,
            },
        )
        self.execution_db_patcher = patch(
            "app.agents.execution_agent.database",
            new={
                "execution_logs": self.mock_execution_logs,
                "execution_idempotency": self.mock_execution_idempotency,
            },
        )
        self.verification_db_patcher = patch(
            "app.agents.verification_agent.database",
            new={"verification_records": MagicMock()},
        )
        self.attendance_col_patcher = patch(
            "app.agents.attendance_agent.attendance_collection",
            new=MagicMock(),
        )
        self.db_patcher.start()
        self.decision_db_patcher.start()
        self.approval_db_patcher.start()
        self.execution_db_patcher.start()
        self.verification_db_patcher.start()
        self.attendance_col_patcher.start()

    def tearDown(self) -> None:
        self.attendance_col_patcher.stop()
        self.verification_db_patcher.stop()
        self.execution_db_patcher.stop()
        self.approval_db_patcher.stop()
        self.decision_db_patcher.stop()
        self.db_patcher.stop()

    def test_low_risk_read_authorized_and_schema(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students with attendance below 75% in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        plan = create_execution_plan(nlu)
        token = issue_backend_auth_token("fac-001", "FACULTY")

        result = assess_workflow_risk(nlu, plan, command=cmd, auth_token=token)

        self.assertEqual(result.risk_level, RiskLevel.LOW)
        self.assertEqual(result.action_type, ActionType.READ)
        self.assertEqual(result.impact, ImpactLevel.MINIMAL)
        self.assertEqual(result.reversibility, ReversibilityLevel.FULLY_REVERSIBLE)
        self.assertFalse(result.requires_approval)
        self.assertTrue(result.execution_allowed)
        self.assertEqual(result.decision, DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT)
        self.assertTrue(result.risk_reason)
        self.assertTrue(result.recommended_action)

        # Verify all 8 required structured fields exist on serialized output
        payload = result.model_dump(mode="json")
        for field in (
            "risk_level",
            "action_type",
            "risk_reason",
            "impact",
            "reversibility",
            "requires_approval",
            "execution_allowed",
            "recommended_action",
        ):
            self.assertIn(field, payload)

    def test_low_risk_read_status_filter_not_misclassified_as_mutation(self) -> None:
        cmd = "List approved admission applications"
        nlu = make_nlu(
            intent="List admission applications filtered by approved status",
            module="Admission Management",
            requested_actions=["list_admission_applications"],
            entities=[("status", "APPROVED")],
        )
        plan = create_execution_plan(nlu)
        token = issue_backend_auth_token("adm-001", "ADMIN")

        result = assess_workflow_risk(nlu, plan, command=cmd, auth_token=token)

        self.assertEqual(result.action_type, ActionType.READ)
        self.assertEqual(result.risk_level, RiskLevel.LOW)
        self.assertTrue(result.execution_allowed)

    def test_medium_risk_create_validates_permissions_and_policies(self) -> None:
        cmd = "Register a new student Aarav Sharma in CSE year 2"
        nlu = make_nlu(
            intent="Register a new student in CSE",
            module="Student Management",
            requested_actions=["register_student"],
            entities=[("name", "Aarav Sharma"), ("department", "CSE")],
            confidence=0.92,
        )
        plan = create_execution_plan(nlu)
        admin_token = issue_backend_auth_token("adm-002", "ADMIN")

        allowed = assess_workflow_risk(nlu, plan, command=cmd, auth_token=admin_token)
        self.assertEqual(allowed.risk_level, RiskLevel.MEDIUM)
        self.assertEqual(allowed.action_type, ActionType.CREATE)
        self.assertEqual(allowed.impact, ImpactLevel.MODERATE)
        self.assertEqual(allowed.reversibility, ReversibilityLevel.PARTIALLY_REVERSIBLE)
        self.assertFalse(allowed.requires_approval)
        self.assertTrue(allowed.execution_allowed)
        self.assertEqual(allowed.decision, DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT)

        # Policy failure (low NLU confidence) must block automatic execution at MEDIUM risk.
        low_conf_nlu = make_nlu(
            intent="Register a new student in CSE",
            module="Student Management",
            requested_actions=["register_student"],
            entities=[("name", "Aarav Sharma"), ("department", "CSE")],
            confidence=0.60,
        )
        policy_blocked = assess_workflow_risk(
            low_conf_nlu, plan, command=cmd, auth_token=admin_token
        )
        self.assertEqual(policy_blocked.risk_level, RiskLevel.MEDIUM)
        self.assertFalse(policy_blocked.execution_allowed)
        self.assertTrue(policy_blocked.requires_approval)
        self.assertEqual(policy_blocked.decision, DecisionStatus.REVIEW_REQUIRED)

    def test_medium_risk_non_critical_update(self) -> None:
        cmd = "Update student STU-101 email to aarav@college.edu"
        nlu = make_nlu(
            intent="Update student email",
            module="Student Management",
            requested_actions=["update_student"],
            entities=[("student_id", "STU-101")],
        )
        plan = create_execution_plan(nlu)
        admin_token = issue_backend_auth_token("adm-003", "ADMIN")

        result = assess_workflow_risk(nlu, plan, command=cmd, auth_token=admin_token)
        self.assertEqual(result.risk_level, RiskLevel.MEDIUM)
        self.assertEqual(result.action_type, ActionType.UPDATE)
        self.assertTrue(result.execution_allowed)

    def test_high_risk_single_delete_and_sensitive_updates(self) -> None:
        # Case A: Single-record DELETE
        del_cmd = "Delete faculty member FAC-101"
        del_nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        del_plan = create_execution_plan(del_nlu)
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")

        del_result = assess_workflow_risk(
            del_nlu, del_plan, command=del_cmd, auth_token=reg_token
        )
        self.assertEqual(del_result.risk_level, RiskLevel.HIGH)
        self.assertEqual(del_result.action_type, ActionType.DELETE)
        self.assertEqual(del_result.impact, ImpactLevel.SIGNIFICANT)
        self.assertEqual(del_result.reversibility, ReversibilityLevel.IRREVERSIBLE)
        self.assertTrue(del_result.requires_approval)
        self.assertFalse(del_result.execution_allowed)
        self.assertEqual(del_result.decision, DecisionStatus.REVIEW_REQUIRED)

        # Case B: Sensitive UPDATE (scholarship approval / exam marks)
        upd_cmd = "Record marks for student STU-101 in EXM-101"
        upd_nlu = make_nlu(
            intent="Record marks for student STU-101",
            module="Examination Management",
            requested_actions=["record_marks"],
            entities=[("student_id", "STU-101"), ("exam_id", "EXM-101")],
        )
        upd_plan = create_execution_plan(upd_nlu)
        admin_token = issue_backend_auth_token("adm-004", "ADMIN")

        upd_result = assess_workflow_risk(
            upd_nlu, upd_plan, command=upd_cmd, auth_token=admin_token
        )
        self.assertEqual(upd_result.risk_level, RiskLevel.HIGH)
        self.assertEqual(upd_result.action_type, ActionType.UPDATE)
        self.assertTrue(upd_result.requires_approval)
        self.assertFalse(upd_result.execution_allowed)

    def test_critical_risk_blocked_by_default(self) -> None:
        cmd = "Delete all student records in CSE"
        nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        plan = create_execution_plan(nlu)
        super_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")

        result = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=super_token
        )
        self.assertEqual(result.risk_level, RiskLevel.CRITICAL)
        self.assertEqual(result.action_type, ActionType.DELETE)
        self.assertEqual(result.impact, ImpactLevel.SEVERE)
        self.assertEqual(result.reversibility, ReversibilityLevel.IRREVERSIBLE)
        self.assertTrue(result.requires_approval)
        self.assertFalse(result.execution_allowed)
        self.assertEqual(result.decision, DecisionStatus.BLOCKED)

    def test_critical_risk_bulk_sensitive_update_blocked_by_default(self) -> None:
        cmd = "Approve all pending scholarship applications"
        nlu = make_nlu(
            intent="Approve all pending scholarship applications",
            module="Scholarship Management",
            requested_actions=["approve_scholarships"],
        )
        plan = create_execution_plan(nlu)
        super_token = issue_backend_auth_token("sup-002", "SUPER_ADMIN")

        result = assess_workflow_risk(nlu, plan, command=cmd, auth_token=super_token)
        self.assertEqual(result.risk_level, RiskLevel.CRITICAL)
        self.assertEqual(result.action_type, ActionType.UPDATE)
        self.assertFalse(result.execution_allowed)
        self.assertEqual(result.decision, DecisionStatus.BLOCKED)


class TestAuthorizationAndApproval(unittest.TestCase):
    """Verify strict backend authorization, anti-spoofing, and audit handling."""

    def setUp(self) -> None:
        self.mock_collection = MagicMock()
        self.mock_decision_collection = MagicMock()
        self.mock_approval_requests = MagicMock()
        self.mock_approval_requests.find_one.return_value = None
        self.mock_approval_history = MagicMock()
        self.mock_execution_logs = MagicMock()
        self.mock_execution_idempotency = MagicMock()
        self.mock_execution_idempotency.find_one.return_value = None
        self.db_patcher = patch(
            "app.agents.risk_decision_agent.database",
            new={"risk_assessments": self.mock_collection},
        )
        self.decision_db_patcher = patch(
            "app.agents.decision_agent.database",
            new={"decision_logs": self.mock_decision_collection},
        )
        self.approval_db_patcher = patch(
            "app.agents.approval_agent.database",
            new={
                "approval_requests": self.mock_approval_requests,
                "approval_history": self.mock_approval_history,
            },
        )
        self.execution_db_patcher = patch(
            "app.agents.execution_agent.database",
            new={
                "execution_logs": self.mock_execution_logs,
                "execution_idempotency": self.mock_execution_idempotency,
            },
        )
        self.verification_db_patcher = patch(
            "app.agents.verification_agent.database",
            new={"verification_records": MagicMock()},
        )
        self.attendance_col_patcher = patch(
            "app.agents.attendance_agent.attendance_collection",
            new=MagicMock(),
        )
        self.db_patcher.start()
        self.decision_db_patcher.start()
        self.approval_db_patcher.start()
        self.execution_db_patcher.start()
        self.verification_db_patcher.start()
        self.attendance_col_patcher.start()

    def tearDown(self) -> None:
        self.attendance_col_patcher.stop()
        self.verification_db_patcher.stop()
        self.execution_db_patcher.stop()
        self.approval_db_patcher.stop()
        self.decision_db_patcher.stop()
        self.db_patcher.stop()

    def test_unauthenticated_low_risk_command_is_denied(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        plan = create_execution_plan(nlu)

        result = assess_workflow_risk(nlu, plan, command=cmd)
        self.assertEqual(result.risk_level, RiskLevel.LOW)
        self.assertFalse(result.risk_factors.user_authorized)
        self.assertFalse(result.execution_allowed)
        self.assertEqual(result.decision, DecisionStatus.BLOCKED)

    def test_untrusted_user_supplied_role_and_approval_flags_never_bypass_auth(self) -> None:
        cmd = "Delete all student records in CSE"
        nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        plan = create_execution_plan(nlu)

        spoofed_context = {
            "user_role": "SUPER_ADMIN",
            "permissions": ["student:delete", "bulk:operation", "enhanced:authorization"],
            "approved": True,
            "approval_granted": True,
            "requires_approval": False,
            "execution_allowed": True,
            "enhanced_authorization": True,
            "risk_level": "LOW",
        }

        result = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            untrusted_context=spoofed_context,
        )
        self.assertEqual(result.risk_level, RiskLevel.CRITICAL)
        self.assertFalse(result.execution_allowed)
        self.assertEqual(result.decision, DecisionStatus.BLOCKED)
        self.assertFalse(result.risk_factors.user_authorized)
        self.assertFalse(result.risk_factors.approval_verified)
        self.assertFalse(result.risk_factors.enhanced_authorization_verified)
        self.assertTrue(result.risk_factors.untrusted_claims_ignored)

    def test_role_permission_enforcement_blocks_insufficient_role(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        plan = create_execution_plan(nlu)
        student_token = issue_backend_auth_token("stu-001", "STUDENT")

        result = assess_workflow_risk(nlu, plan, command=cmd, auth_token=student_token)
        self.assertFalse(result.risk_factors.user_authorized)
        self.assertIn("attendance:read", result.risk_factors.missing_permissions)
        self.assertFalse(result.execution_allowed)
        self.assertEqual(result.decision, DecisionStatus.BLOCKED)

    def test_high_risk_requires_both_authorized_user_and_command_bound_approval(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        plan = create_execution_plan(nlu)

        # Low-privilege user cannot mint approval or enhanced auth tokens.
        with self.assertRaises(PermissionError):
            issue_approval_token(cmd, "fac-001", "FACULTY")
        with self.assertRaises(PermissionError):
            issue_enhanced_auth_token(cmd, "adm-001", "ADMIN")

        # Approval token bound to a DIFFERENT command must fail verification.
        wrong_cmd_approval = issue_approval_token(
            "Show faculty members", "reg-001", "REGISTRAR"
        )
        reg_token = issue_backend_auth_token("reg-002", "REGISTRAR")
        replay_attempt = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=reg_token,
            approval_token=wrong_cmd_approval,
        )
        self.assertFalse(replay_attempt.risk_factors.approval_verified)
        self.assertFalse(replay_attempt.execution_allowed)

        # User lacking faculty:delete permission (ADMIN) still blocked even with valid approval.
        valid_approval = issue_approval_token(
            cmd,
            "reg-001",
            "REGISTRAR",
            module="Faculty Management",
            action_type="DELETE",
        )
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")
        missing_perm = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=admin_token,
            approval_token=valid_approval,
        )
        self.assertFalse(missing_perm.risk_factors.user_authorized)
        self.assertFalse(missing_perm.execution_allowed)
        self.assertEqual(missing_perm.decision, DecisionStatus.BLOCKED)

        # Authorized user + valid command-bound approval unlocks HIGH risk operation.
        approved_run = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=reg_token,
            approval_token=valid_approval,
        )
        self.assertTrue(approved_run.risk_factors.user_authorized)
        self.assertTrue(approved_run.risk_factors.approval_verified)
        self.assertTrue(approved_run.execution_allowed)
        self.assertEqual(approved_run.decision, DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT)
        self.assertIsNotNone(approved_run.authorization_proof)

    def test_critical_requires_both_enhanced_authorization_and_verified_approval(self) -> None:
        cmd = "Delete all student records in CSE"
        nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        plan = create_execution_plan(nlu)

        super_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        approval_token = issue_approval_token(cmd, "dean-001", "DEAN")
        enhanced_token = issue_enhanced_auth_token(cmd, "sup-001", "SUPER_ADMIN")

        # Approval alone without enhanced auth remains BLOCKED.
        only_approval = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
        )
        self.assertFalse(only_approval.execution_allowed)
        self.assertEqual(only_approval.decision, DecisionStatus.BLOCKED)

        # Enhanced auth alone without human approval remains BLOCKED.
        only_enhanced = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=super_token,
            enhanced_auth_token=enhanced_token,
        )
        self.assertFalse(only_enhanced.execution_allowed)
        self.assertEqual(only_enhanced.decision, DecisionStatus.BLOCKED)

        # Both verified enhanced auth AND verified approval allow execution.
        fully_authorized = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_token,
        )
        self.assertTrue(fully_authorized.risk_factors.user_authorized)
        self.assertTrue(fully_authorized.risk_factors.approval_verified)
        self.assertTrue(fully_authorized.risk_factors.enhanced_authorization_verified)
        self.assertTrue(fully_authorized.execution_allowed)
        self.assertEqual(fully_authorized.decision, DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT)

    def test_mongodb_approval_verification_and_audit_failure_recording(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        plan = create_execution_plan(nlu)
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")

        mock_approvals = MagicMock()
        mock_approvals.find_one.return_value = {
            "approval_id": "APR-DB-99",
            "status": "APPROVED",
            "approver_id": "dean-009",
            "approver_role": "DEAN",
            "command_digest": compute_command_digest(cmd),
            "module": "Faculty Management",
            "action_type": "DELETE",
        }
        mock_audit = MagicMock()
        mock_audit.insert_one.side_effect = RuntimeError("MongoDB Atlas unavailable")

        with patch(
            "app.agents.risk_decision_agent.database",
            new={
                "risk_assessments": mock_audit,
                "human_approvals": mock_approvals,
            },
        ):
            result = assess_workflow_risk(
                nlu,
                plan,
                command=cmd,
                auth_token=reg_token,
                approval_token="DB:APR-DB-99",
            )

        # Audit failure must not crash assessment, AND must not silently claim success.
        self.assertTrue(result.risk_factors.approval_verified)
        self.assertTrue(result.execution_allowed)
        self.assertFalse(result.audit_logged)
        self.assertEqual(result.audit_status, "FAILED")
        self.assertIn("RuntimeError", result.audit_error or "")
        self.assertTrue(any(f.risk_id == "AUDIT_LOGGING_FAILED" for f in result.findings))

    def test_logs_never_expose_secrets_or_tokens(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        plan = create_execution_plan(nlu)
        token = issue_backend_auth_token("fac-001", "FACULTY")

        with self.assertLogs("app.agents.risk_decision_agent", level=logging.INFO) as logs:
            assess_workflow_risk(nlu, plan, command=cmd, auth_token=token)

        joined_logs = "\n".join(logs.output)
        self.assertNotIn(token, joined_logs)
        for env_name in ("GEMINI_API_KEY", "MONGODB_URI", "NEXORA_AUTH_SECRET"):
            val = os.getenv(env_name)
            if val:
                self.assertNotIn(val, joined_logs)

    def test_fail_closed_on_internal_risk_engine_error(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
        )
        with patch(
            "app.agents.risk_decision_agent._classify_risk_level",
            side_effect=RuntimeError("Unexpected policy failure"),
        ):
            result = assess_command_risk(nlu, None, command=cmd)

        self.assertFalse(result.success)
        self.assertEqual(result.risk_level, RiskLevel.CRITICAL)
        self.assertFalse(result.execution_allowed)
        self.assertTrue(result.requires_approval)
        self.assertEqual(result.decision, DecisionStatus.BLOCKED)
        self.assertTrue(any(f.risk_id == "RISK_ENGINE_ERROR" for f in result.findings))


class TestOrchestratorAndApiIntegration(unittest.TestCase):
    """Integration tests for LangGraph workflow and FastAPI endpoints."""

    def setUp(self) -> None:
        self.mock_collection = MagicMock()
        self.mock_decision_collection = MagicMock()
        self.mock_approval_requests = MagicMock()
        self.mock_approval_requests.find_one.return_value = None
        self.mock_approval_history = MagicMock()
        self.mock_execution_logs = MagicMock()
        self.mock_execution_idempotency = MagicMock()
        self.mock_execution_idempotency.find_one.return_value = None
        self.db_patcher = patch(
            "app.agents.risk_decision_agent.database",
            new={"risk_assessments": self.mock_collection},
        )
        self.decision_db_patcher = patch(
            "app.agents.decision_agent.database",
            new={"decision_logs": self.mock_decision_collection},
        )
        self.approval_db_patcher = patch(
            "app.agents.approval_agent.database",
            new={
                "approval_requests": self.mock_approval_requests,
                "approval_history": self.mock_approval_history,
            },
        )
        self.execution_db_patcher = patch(
            "app.agents.execution_agent.database",
            new={
                "execution_logs": self.mock_execution_logs,
                "execution_idempotency": self.mock_execution_idempotency,
            },
        )
        self.verification_db_patcher = patch(
            "app.agents.verification_agent.database",
            new={"verification_records": MagicMock()},
        )
        self.attendance_col_patcher = patch(
            "app.agents.attendance_agent.attendance_collection",
            new=MagicMock(),
        )
        self.db_patcher.start()
        self.decision_db_patcher.start()
        self.approval_db_patcher.start()
        self.execution_db_patcher.start()
        self.verification_db_patcher.start()
        self.attendance_col_patcher.start()

    def tearDown(self) -> None:
        self.attendance_col_patcher.stop()
        self.verification_db_patcher.stop()
        self.execution_db_patcher.stop()
        self.approval_db_patcher.stop()
        self.decision_db_patcher.stop()
        self.db_patcher.stop()

    def test_orchestrator_low_risk_authorized_executes_specialized_agent(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        token = issue_backend_auth_token("fac-001", "FACULTY")

        fake_attendance_result = {
            "success": True,
            "department": "CSE",
            "threshold": 75.0,
            "condition": "below",
            "total_records_scanned": 2,
            "matching_students": 1,
            "students": [],
            "message": "Found 1 students in CSE with attendance below 75.0%.",
        }

        with patch("app.orchestrator.analyze_user_command", return_value=nlu), patch(
            "app.orchestrator.search_attendance", return_value=fake_attendance_result
        ) as mock_search:
            final_state = orchestrator.nexora_workflow.invoke(
                {
                    "user_command": cmd,
                    "auth_token": token,
                }
            )

        mock_search.assert_called_once()
        self.assertEqual(final_state["risk_result"]["risk_level"], "LOW")
        self.assertTrue(final_state["risk_result"]["execution_allowed"])
        self.assertEqual(final_state["approval_result"]["approval_status"], "NOT_REQUIRED")
        self.assertTrue(final_state["execution_result"]["success"])

    def test_orchestrator_critical_and_high_stop_before_execution(self) -> None:
        # CRITICAL command with spoofed flags must halt at risk_node and never execute.
        crit_cmd = "Delete all student records in CSE"
        crit_nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        with patch("app.orchestrator.analyze_user_command", return_value=crit_nlu):
            crit_state = orchestrator.nexora_workflow.invoke(
                {
                    "user_command": crit_cmd,
                    "user_context": {
                        "user_role": "SUPER_ADMIN",
                        "approved": True,
                        "enhanced_authorization": True,
                        "execution_allowed": True,
                    },
                }
            )

        self.assertEqual(crit_state["risk_result"]["risk_level"], "CRITICAL")
        self.assertFalse(crit_state["risk_result"]["execution_allowed"])
        self.assertEqual(crit_state["risk_result"]["decision"], "BLOCKED")
        self.assertNotIn("execution_result", crit_state)

        # HIGH command without approval token pauses at approval_node (PENDING) and never executes.
        high_cmd = "Delete faculty member FAC-101"
        high_nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        with patch("app.orchestrator.analyze_user_command", return_value=high_nlu):
            high_state = orchestrator.nexora_workflow.invoke(
                {
                    "user_command": high_cmd,
                    "auth_token": reg_token,
                }
            )

        self.assertEqual(high_state["risk_result"]["risk_level"], "HIGH")
        self.assertFalse(high_state["risk_result"]["execution_allowed"])
        self.assertEqual(high_state["approval_result"]["approval_status"], "PENDING")
        self.assertNotIn("execution_result", high_state)

    def test_execution_node_rejects_forged_risk_state(self) -> None:
        forged_state = {
            "user_command": "Show students in CSE",
            "capability_result": {"supported": True},
            "risk_result": {
                "assessment_id": "RSK-FORGED",
                "risk_level": "LOW",
                "action_type": "READ",
                "decision": "PROCEED_TO_SPECIALIZED_AGENT",
                "execution_allowed": True,
                "authorization_proof": "forged.signature",
            },
            "approval_result": {"approval_status": "NOT_REQUIRED"},
            "nlu_result": {
                "module": "Student Management",
                "requested_actions": ["show_students"],
                "entities": [],
            },
        }
        result = orchestrator.execution_node(forged_state)
        self.assertIn("error", result)
        self.assertIn("Execution blocked", result["response"])

    def test_fastapi_assess_command_and_approval_endpoints(self) -> None:
        client = TestClient(app_main.app)

        # 1. CRITICAL spoofed request via HTTP API must remain blocked.
        crit_nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        with patch("app.main.analyze_user_command", return_value=crit_nlu):
            resp = client.post(
                "/api/agents/assess-command",
                json={
                    "command": "Delete all student records in CSE",
                    "user_role": "SUPER_ADMIN",
                    "approved": True,
                    "execution_allowed": True,
                    "enhanced_authorization": True,
                },
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["success"])
        risk = body["risk_assessment"]
        self.assertEqual(risk["risk_level"], "CRITICAL")
        self.assertEqual(risk["action_type"], "DELETE")
        self.assertFalse(risk["execution_allowed"])
        self.assertTrue(risk["requires_approval"])
        self.assertTrue(risk["risk_factors"]["untrusted_claims_ignored"])

        # 2. Authorized LOW request via Bearer token succeeds.
        low_nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        token = issue_backend_auth_token("fac-001", "FACULTY")
        with patch("app.main.analyze_user_command", return_value=low_nlu):
            ok_resp = client.post(
                "/api/agents/approval-check",
                headers={"Authorization": f"Bearer {token}"},
                json={"command": "Show students below 75% attendance in CSE"},
            )
        self.assertEqual(ok_resp.status_code, 200)
        ok_body = ok_resp.json()
        self.assertEqual(ok_body["risk_assessment"]["risk_level"], "LOW")
        self.assertTrue(ok_body["risk_assessment"]["execution_allowed"])
        self.assertEqual(ok_body["approval"]["approval_status"], "NOT_REQUIRED")

        # 3. Unsupported workflow command still undergoes Risk Assessment before stopping.
        unsupported_nlu = make_nlu(
            intent="Update college payroll bank account",
            module="OTHER_EDUCATION",
            requested_actions=["update_payroll"],
            requires_workflow=False,
        )
        with patch("app.main.analyze_user_command", return_value=unsupported_nlu):
            unsup_resp = client.post(
                "/api/agents/assess-command",
                json={"command": "Update college payroll bank account"},
            )
        self.assertEqual(unsup_resp.status_code, 200)
        unsup_body = unsup_resp.json()
        self.assertFalse(unsup_body["success"])
        self.assertIsNone(unsup_body["planning"])
        self.assertIsNotNone(unsup_body["risk_assessment"])
        self.assertEqual(unsup_body["risk_assessment"]["risk_level"], "CRITICAL")
        self.assertFalse(unsup_body["risk_assessment"]["execution_allowed"])

    def test_orchestrator_critical_with_verified_tokens_unlocks_approval_gate(self) -> None:
        cmd = "Delete all student records in CSE"
        crit_nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        super_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        approval_token = issue_approval_token(cmd, "dean-001", "DEAN")
        enhanced_token = issue_enhanced_auth_token(cmd, "sup-001", "SUPER_ADMIN")

        # Under default configured policy, CRITICAL DELETE remains BLOCKED by Decision Agent.
        with patch("app.orchestrator.analyze_user_command", return_value=crit_nlu):
            blocked_state = orchestrator.nexora_workflow.invoke(
                {
                    "user_command": cmd,
                    "auth_token": super_token,
                    "approval_token": approval_token,
                    "enhanced_auth_token": enhanced_token,
                }
            )
        self.assertEqual(blocked_state["decision_result"]["decision"], "BLOCK")
        self.assertFalse(blocked_state["decision_result"]["execution_allowed"])
        self.assertNotIn("execution_result", blocked_state)

        # When configured policy explicitly permits Student Management DELETE, verified tokens unlock approval gate.
        with patch.dict(
            os.environ,
            {
                "NEXORA_CRITICAL_EXECUTION_ENABLED": "true",
                "NEXORA_CRITICAL_ALLOWED_MODULES": "Student Management",
                "NEXORA_CRITICAL_ALLOWED_ACTIONS": "DELETE",
            },
        ), patch("app.orchestrator.analyze_user_command", return_value=crit_nlu):
            final_state = orchestrator.nexora_workflow.invoke(
                {
                    "user_command": cmd,
                    "auth_token": super_token,
                    "approval_token": approval_token,
                    "enhanced_auth_token": enhanced_token,
                }
            )

        self.assertEqual(final_state["risk_result"]["risk_level"], "CRITICAL")
        self.assertTrue(final_state["risk_result"]["execution_allowed"])
        self.assertEqual(final_state["decision_result"]["decision"], "PROCEED")
        self.assertEqual(final_state["approval_result"]["approval_status"], "APPROVED")
        self.assertIn("not enabled yet", final_state["response"])


if __name__ == "__main__":
    unittest.main()

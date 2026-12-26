import logging
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.approval_agent import ApprovalResult, ApprovalStatus
from app.agents.capability_agent import CapabilityResult, CapabilityStatus, validate_capability
from app.agents.decision_agent import (
    AuthorizationStatus,
    CriticalSecurityPolicy,
    DecisionAgentResult,
    FinalDecision,
    evaluate_decision,
    make_decision,
    verify_decision_result_proof,
)
from app.agents.nlu_agent import Entity, MessageType, NLUResult
from app.agents.planning_agent import create_execution_plan
from app.agents.risk_decision_agent import (
    ActionType,
    DecisionStatus,
    RiskDecisionResult,
    RiskLevel,
    assess_workflow_risk,
    issue_approval_token,
    issue_backend_auth_token,
    issue_enhanced_auth_token,
)

# Avoid import-time MongoDB Atlas create_index network call in attendance_agent.py.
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


class TestDecisionAgentCore(unittest.TestCase):
    """Comprehensive tests for Decision Agent decision rules, security, conflicts, and auditing."""

    def setUp(self) -> None:
        self.mock_risk_audit = MagicMock()
        self.mock_decision_audit = MagicMock()
        self.mock_approval_requests = MagicMock()
        self.mock_approval_requests.find_one.return_value = None
        self.mock_approval_history = MagicMock()
        self.mock_execution_logs = MagicMock()
        self.mock_execution_idempotency = MagicMock()
        self.mock_execution_idempotency.find_one.return_value = None
        self.risk_db_patch = patch(
            "app.agents.risk_decision_agent.database",
            new={"risk_assessments": self.mock_risk_audit},
        )
        self.decision_db_patch = patch(
            "app.agents.decision_agent.database",
            new={"decision_logs": self.mock_decision_audit},
        )
        self.approval_db_patch = patch(
            "app.agents.approval_agent.database",
            new={
                "approval_requests": self.mock_approval_requests,
                "approval_history": self.mock_approval_history,
            },
        )
        self.execution_db_patch = patch(
            "app.agents.execution_agent.database",
            new={
                "execution_logs": self.mock_execution_logs,
                "execution_idempotency": self.mock_execution_idempotency,
            },
        )
        self.verification_db_patch = patch(
            "app.agents.verification_agent.database",
            new={"verification_records": MagicMock()},
        )
        self.attendance_col_patch = patch(
            "app.agents.attendance_agent.attendance_collection",
            new=MagicMock(),
        )
        self.risk_db_patch.start()
        self.decision_db_patch.start()
        self.approval_db_patch.start()
        self.execution_db_patch.start()
        self.verification_db_patch.start()
        self.attendance_col_patch.start()

    def tearDown(self) -> None:
        self.attendance_col_patch.stop()
        self.verification_db_patch.stop()
        self.execution_db_patch.stop()
        self.approval_db_patch.stop()
        self.decision_db_patch.stop()
        self.risk_db_patch.stop()

    def test_low_risk_authorized_operation_proceeds_with_structured_output(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        token = issue_backend_auth_token("fac-001", "FACULTY")
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=token)

        decision = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=token)

        self.assertEqual(decision.decision, FinalDecision.PROCEED)
        self.assertEqual(decision.risk_level, "LOW")
        self.assertEqual(decision.action_type, "READ")
        self.assertEqual(decision.authorization_status, AuthorizationStatus.AUTHORIZED)
        self.assertFalse(decision.approval_required)
        self.assertEqual(decision.approval_status, "NOT_REQUIRED")
        self.assertTrue(decision.execution_allowed)
        self.assertEqual(decision.policy_violations, [])
        self.assertEqual(decision.missing_information, [])
        self.assertTrue(decision.decision_reason)
        self.assertTrue(decision.recommended_action)
        self.assertTrue(decision.decision_timestamp)
        self.assertTrue(decision.audit_logged)

        # Verify all 12 required structured fields are present in serialized payload.
        payload = decision.model_dump(mode="json")
        for field in (
            "decision",
            "decision_reason",
            "risk_level",
            "action_type",
            "authorization_status",
            "approval_required",
            "approval_status",
            "execution_allowed",
            "recommended_action",
            "policy_violations",
            "missing_information",
            "decision_timestamp",
        ):
            self.assertIn(field, payload)

        self.assertTrue(verify_decision_result_proof(payload, cmd))

    def test_medium_risk_operations_proceed_or_request_review_on_policy_issue(self) -> None:
        cmd = "Register a new student Aarav in CSE year 2"
        nlu_ok = make_nlu(
            intent="Register a new student Aarav in CSE",
            module="Student Management",
            requested_actions=["register_student"],
            entities=[("name", "Aarav"), ("department", "CSE")],
            confidence=0.92,
        )
        cap_ok = validate_capability(nlu_ok)
        plan_ok = create_execution_plan(nlu_ok)
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")
        risk_ok = assess_workflow_risk(nlu_ok, plan_ok, command=cmd, auth_token=admin_token)

        dec_ok = evaluate_decision(
            nlu_ok, cap_ok, plan_ok, risk_ok, command=cmd, auth_token=admin_token
        )
        self.assertEqual(dec_ok.risk_level, "MEDIUM")
        self.assertEqual(dec_ok.action_type, "CREATE")
        self.assertEqual(dec_ok.decision, FinalDecision.PROCEED)
        self.assertTrue(dec_ok.execution_allowed)

        # Low confidence policy violation -> REQUEST_APPROVAL and execution blocked.
        nlu_low_conf = make_nlu(
            intent="Register a new student Aarav in CSE",
            module="Student Management",
            requested_actions=["register_student"],
            entities=[("name", "Aarav"), ("department", "CSE")],
            confidence=0.60,
        )
        cap_low = validate_capability(nlu_low_conf)
        plan_low = create_execution_plan(nlu_low_conf)
        risk_low = assess_workflow_risk(
            nlu_low_conf, plan_low, command=cmd, auth_token=admin_token
        )

        dec_low = evaluate_decision(
            nlu_low_conf, cap_low, plan_low, risk_low, command=cmd, auth_token=admin_token
        )
        self.assertEqual(dec_low.risk_level, "MEDIUM")
        self.assertEqual(dec_low.decision, FinalDecision.REQUEST_APPROVAL)
        self.assertTrue(dec_low.approval_required)
        self.assertFalse(dec_low.execution_allowed)
        self.assertTrue(dec_low.policy_violations)

    def test_high_risk_operation_without_approval_requests_approval(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=reg_token)

        decision = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=reg_token)

        self.assertEqual(decision.risk_level, "HIGH")
        self.assertEqual(decision.action_type, "DELETE")
        self.assertEqual(decision.decision, FinalDecision.REQUEST_APPROVAL)
        self.assertEqual(decision.authorization_status, AuthorizationStatus.AUTHORIZED)
        self.assertTrue(decision.approval_required)
        self.assertEqual(decision.approval_status, "PENDING")
        self.assertFalse(decision.execution_allowed)

    def test_high_risk_operation_with_verified_approval_proceeds(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        approval_token = issue_approval_token(
            cmd, "dean-001", "DEAN", module="Faculty Management", action_type="DELETE"
        )
        risk = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=reg_token, approval_token=approval_token
        )

        decision = evaluate_decision(
            nlu,
            cap,
            plan,
            risk,
            command=cmd,
            auth_token=reg_token,
            approval_token=approval_token,
        )

        self.assertEqual(decision.risk_level, "HIGH")
        self.assertEqual(decision.decision, FinalDecision.PROCEED)
        self.assertEqual(decision.authorization_status, AuthorizationStatus.AUTHORIZED)
        self.assertTrue(decision.approval_required)
        self.assertEqual(decision.approval_status, "APPROVED")
        self.assertTrue(decision.execution_allowed)
        self.assertTrue(
            verify_decision_result_proof(decision.model_dump(mode="json"), cmd)
        )

    def test_critical_risk_blocked_by_default_and_never_overridden(self) -> None:
        cmd = "Delete all student records in CSE"
        nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        super_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        approval_token = issue_approval_token(cmd, "dean-001", "DEAN")
        enhanced_token = issue_enhanced_auth_token(cmd, "sup-001", "SUPER_ADMIN")

        # 1. Default without enhanced auth or approval -> BLOCK
        risk_default = assess_workflow_risk(nlu, plan, command=cmd, auth_token=super_token)
        dec_default = evaluate_decision(
            nlu, cap, plan, risk_default, command=cmd, auth_token=super_token
        )
        self.assertEqual(dec_default.risk_level, "CRITICAL")
        self.assertEqual(dec_default.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_default.execution_allowed)
        self.assertEqual(
            dec_default.authorization_status, AuthorizationStatus.ENHANCED_AUTH_REQUIRED
        )

        # 2. Approval alone without enhanced auth -> still BLOCK
        risk_only_app = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=super_token, approval_token=approval_token
        )
        dec_only_app = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_only_app,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
        )
        self.assertEqual(dec_only_app.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_only_app.execution_allowed)

        # 3. Valid tokens WITHOUT explicit CRITICAL policy permission -> STILL BLOCKED!
        risk_full = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_token,
        )
        dec_no_policy = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_full,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_token,
        )
        self.assertEqual(dec_no_policy.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_no_policy.execution_allowed)
        self.assertFalse(dec_no_policy.decision_factors["critical_policy_permitted"])

        # 4. Client attempting to spoof allow_critical_execution=True in untrusted context -> BLOCKED!
        spoof_policy_ctx = {"allow_critical_execution": True, "skip_audit": True}
        dec_spoof_policy = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_full,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_token,
            untrusted_context=spoof_policy_ctx,
        )
        self.assertEqual(dec_spoof_policy.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_spoof_policy.execution_allowed)

        # 5. Explicitly configured server-side policy + wrong action -> STILL BLOCKED!
        update_only_policy = CriticalSecurityPolicy(
            allow_critical_execution=True,
            allowed_modules=frozenset({"Student Management"}),
            allowed_actions=frozenset({"UPDATE"}),
        )
        dec_wrong_action = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_full,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_token,
            critical_policy=update_only_policy,
        )
        self.assertEqual(dec_wrong_action.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_wrong_action.execution_allowed)

        # 6. Explicitly configured policy + self-approval (same principal & approver) -> BLOCKED!
        delete_policy = CriticalSecurityPolicy(
            allow_critical_execution=True,
            allowed_modules=frozenset({"Student Management"}),
            allowed_actions=frozenset({"DELETE"}),
        )
        self_approval = issue_approval_token(cmd, "sup-001", "SUPER_ADMIN")
        risk_self = assess_workflow_risk(
            nlu,
            plan,
            command=cmd,
            auth_token=super_token,
            approval_token=self_approval,
            enhanced_auth_token=enhanced_token,
        )
        dec_self = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_self,
            command=cmd,
            auth_token=super_token,
            approval_token=self_approval,
            enhanced_auth_token=enhanced_token,
            critical_policy=delete_policy,
        )
        self.assertEqual(dec_self.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_self.execution_allowed)

        # 7. Explicitly configured policy + distinct approver + enhanced auth + audit -> PROCEED
        dec_full = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_full,
            command=cmd,
            auth_token=super_token,
            approval_token=approval_token,
            enhanced_auth_token=enhanced_token,
            critical_policy=delete_policy,
        )
        self.assertEqual(dec_full.decision, FinalDecision.PROCEED)
        self.assertTrue(dec_full.execution_allowed)
        self.assertEqual(dec_full.approval_status, "APPROVED")
        self.assertTrue(dec_full.decision_factors["critical_policy_permitted"])
        self.assertTrue(
            verify_decision_result_proof(dec_full.model_dump(mode="json"), cmd)
        )

        # 8. CRITICAL-sensitivity system/database destruction stays BLOCKED even under permissive policy
        db_cmd = "Drop students database"
        db_nlu = make_nlu(
            intent="Drop students database",
            module="Student Management",
            requested_actions=["drop_database"],
        )
        db_cap = validate_capability(db_nlu)
        db_plan = create_execution_plan(db_nlu)
        db_app = issue_approval_token(db_cmd, "dean-001", "DEAN")
        db_enh = issue_enhanced_auth_token(db_cmd, "sup-001", "SUPER_ADMIN")
        db_risk = assess_workflow_risk(
            db_nlu,
            db_plan,
            command=db_cmd,
            auth_token=super_token,
            approval_token=db_app,
            enhanced_auth_token=db_enh,
        )
        dec_db = evaluate_decision(
            db_nlu,
            db_cap,
            db_plan,
            db_risk,
            command=db_cmd,
            auth_token=super_token,
            approval_token=db_app,
            enhanced_auth_token=db_enh,
            critical_policy=delete_policy,
        )
        self.assertEqual(dec_db.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_db.execution_allowed)

    def test_unauthorized_user_rejected(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        student_token = issue_backend_auth_token("stu-001", "STUDENT")
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=student_token)

        decision = make_decision(nlu, cap, plan, risk, command=cmd, auth_token=student_token)
        self.assertEqual(decision.decision, FinalDecision.REJECT)
        self.assertEqual(decision.authorization_status, AuthorizationStatus.UNAUTHORIZED)
        self.assertFalse(decision.execution_allowed)

    def test_forged_approval_information_blocked(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")

        # Case A: Forged / malformed approval token
        risk_forged = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=reg_token, approval_token="forged.token"
        )
        dec_forged = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_forged,
            command=cmd,
            auth_token=reg_token,
            approval_token="forged.token",
        )
        self.assertEqual(dec_forged.decision, FinalDecision.BLOCK)
        self.assertEqual(dec_forged.approval_status, "REJECTED")
        self.assertFalse(dec_forged.execution_allowed)

        # Case B: Replayed approval token from another command
        wrong_approval = issue_approval_token("Show faculty members", "dean-001", "DEAN")
        risk_replay = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=reg_token, approval_token=wrong_approval
        )
        dec_replay = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_replay,
            command=cmd,
            auth_token=reg_token,
            approval_token=wrong_approval,
        )
        self.assertEqual(dec_replay.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_replay.execution_allowed)

        # Case C: Spoofed user-supplied approval and role flags in untrusted context
        spoofed = {
            "user_role": "SUPER_ADMIN",
            "approved": True,
            "execution_allowed": True,
            "enhanced_authorization": True,
        }
        risk_spoof = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=reg_token, untrusted_context=spoofed
        )
        dec_spoof = evaluate_decision(
            nlu,
            cap,
            plan,
            risk_spoof,
            command=cmd,
            auth_token=reg_token,
            untrusted_context=spoofed,
        )
        self.assertEqual(dec_spoof.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_spoof.execution_allowed)
        self.assertTrue(dec_spoof.conflicts_detected)

    def test_conflicting_risk_and_decision_results_blocked(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        real_risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=reg_token)

        # Tamper risk_result in memory: downgrade HIGH DELETE -> LOW with execution_allowed=True
        tampered_risk = real_risk.model_copy(
            update={
                "risk_level": RiskLevel.LOW,
                "execution_allowed": True,
                "requires_approval": False,
                "decision": DecisionStatus.PROCEED_TO_SPECIALIZED_AGENT,
            }
        )
        dec_tampered = evaluate_decision(
            nlu, cap, plan, tampered_risk, command=cmd, auth_token=reg_token
        )
        self.assertEqual(dec_tampered.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_tampered.execution_allowed)
        self.assertTrue(dec_tampered.conflicts_detected)

        # Conflicting ApprovalResult (REJECTED while Risk says PROCEED)
        low_cmd = "Show students below 75% attendance in CSE"
        low_nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        low_cap = validate_capability(low_nlu)
        low_plan = create_execution_plan(low_nlu)
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        low_risk = assess_workflow_risk(low_nlu, low_plan, command=low_cmd, auth_token=fac_token)
        conflicting_approval = ApprovalResult(
            success=True,
            approval_required=True,
            approval_status=ApprovalStatus.REJECTED,
            reason="Rejected manually",
            requested_actions=["show_attendance"],
            next_step="STOP",
            message="Rejected",
        )
        dec_conflict = evaluate_decision(
            low_nlu,
            low_cap,
            low_plan,
            low_risk,
            command=low_cmd,
            auth_token=fac_token,
            approval_result=conflicting_approval,
        )
        self.assertEqual(dec_conflict.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_conflict.execution_allowed)
        self.assertTrue(dec_conflict.conflicts_detected)

    def test_missing_authorization_information_denied_or_blocked(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)

        # Missing auth token throughout -> REJECT (UNAUTHENTICATED)
        risk_no_auth = assess_workflow_risk(nlu, plan, command=cmd)
        dec_no_auth = evaluate_decision(nlu, cap, plan, risk_no_auth, command=cmd)
        self.assertEqual(dec_no_auth.decision, FinalDecision.REJECT)
        self.assertEqual(
            dec_no_auth.authorization_status, AuthorizationStatus.UNAUTHENTICATED
        )
        self.assertFalse(dec_no_auth.execution_allowed)

        # Risk claims authorized, but auth_token is missing at Decision Agent -> BLOCK conflict
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        risk_with_auth = assess_workflow_risk(nlu, plan, command=cmd, auth_token=fac_token)
        dec_missing_token = evaluate_decision(nlu, cap, plan, risk_with_auth, command=cmd)
        self.assertEqual(dec_missing_token.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_missing_token.execution_allowed)
        self.assertTrue(dec_missing_token.conflicts_detected)

    def test_risk_assessment_agent_failure_fails_safely(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")

        # Case A: risk_result is None
        dec_none = evaluate_decision(nlu, cap, plan, None, command=cmd, auth_token=fac_token)
        self.assertEqual(dec_none.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_none.execution_allowed)
        self.assertFalse(dec_none.success)
        self.assertIn("risk_result", dec_none.missing_information)

        # Case B: Risk Assessment Agent returned failed result (success=False)
        risk_ok = assess_workflow_risk(nlu, plan, command=cmd, auth_token=fac_token)
        failed_risk = risk_ok.model_copy(
            update={"success": False, "execution_allowed": False, "decision": DecisionStatus.BLOCKED}
        )
        dec_fail = evaluate_decision(
            nlu, cap, plan, failed_risk, command=cmd, auth_token=fac_token
        )
        self.assertEqual(dec_fail.decision, FinalDecision.BLOCK)
        self.assertFalse(dec_fail.execution_allowed)
        self.assertFalse(dec_fail.success)

    def test_invalid_or_modified_decision_results_rejected(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=fac_token)
        decision = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=fac_token)

        valid_dict = decision.model_dump(mode="json")
        self.assertTrue(verify_decision_result_proof(valid_dict, cmd))

        # Tamper decision fields
        modified_level = dict(valid_dict, risk_level="CRITICAL")
        self.assertFalse(verify_decision_result_proof(modified_level, cmd))

        modified_cmd = "Delete all students in CSE"
        self.assertFalse(verify_decision_result_proof(valid_dict, modified_cmd))

        stripped_proof = dict(valid_dict, decision_proof=None)
        self.assertFalse(verify_decision_result_proof(stripped_proof, cmd))

    def test_decision_audit_logging_and_secret_hygiene(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        token = issue_backend_auth_token("fac-001", "FACULTY")
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=token)

        with self.assertLogs("app.agents.decision_agent", level=logging.INFO) as logs:
            dec_ok = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=token)

        self.assertTrue(dec_ok.audit_logged)
        self.assertEqual(dec_ok.audit_status, "RECORDED")
        self.mock_decision_audit.insert_one.assert_called_once()
        recorded_doc = self.mock_decision_audit.insert_one.call_args[0][0]
        self.assertNotIn(token, str(recorded_doc))

        joined_logs = "\n".join(logs.output)
        self.assertNotIn(token, joined_logs)
        for env_name in (
            "GEMINI_API_KEY",
            "MONGODB_URI",
            "NEXORA_AUTH_SECRET",
            "NEXORA_DECISION_SECRET",
        ):
            val = os.getenv(env_name)
            if val:
                self.assertNotIn(val, joined_logs)

        # DB failure during audit on non-sensitive LOW READ records failure without blocking.
        self.mock_decision_audit.insert_one.side_effect = RuntimeError("MongoDB Atlas down")
        dec_db_err = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=token)
        self.assertEqual(dec_db_err.decision, FinalDecision.PROCEED)
        self.assertFalse(dec_db_err.audit_logged)
        self.assertEqual(dec_db_err.audit_status, "FAILED")
        self.assertIn("RuntimeError", dec_db_err.audit_error or "")

    def test_sensitive_operation_fails_closed_when_audit_persistence_fails(self) -> None:
        self.mock_decision_audit.insert_one.side_effect = RuntimeError("MongoDB Atlas unavailable")

        # 1. MEDIUM CREATE must fail closed when mandatory audit logging fails.
        med_cmd = "Register a new student Aarav in CSE year 2"
        med_nlu = make_nlu(
            intent="Register a new student Aarav in CSE",
            module="Student Management",
            requested_actions=["register_student"],
            entities=[("name", "Aarav"), ("department", "CSE")],
        )
        med_cap = validate_capability(med_nlu)
        med_plan = create_execution_plan(med_nlu)
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")
        med_risk = assess_workflow_risk(med_nlu, med_plan, command=med_cmd, auth_token=admin_token)

        med_dec = evaluate_decision(
            med_nlu, med_cap, med_plan, med_risk, command=med_cmd, auth_token=admin_token
        )
        self.assertEqual(med_dec.decision, FinalDecision.BLOCK)
        self.assertFalse(med_dec.execution_allowed)
        self.assertIsNone(med_dec.decision_proof)
        self.assertFalse(med_dec.audit_logged)
        self.assertEqual(med_dec.audit_status, "FAILED")
        self.assertTrue(
            any("Mandatory decision audit persistence failed" in v for v in med_dec.policy_violations)
        )

        # 2. HIGH DELETE with valid approval must fail closed when mandatory audit fails.
        high_cmd = "Delete faculty member FAC-101"
        high_nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        high_cap = validate_capability(high_nlu)
        high_plan = create_execution_plan(high_nlu)
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        app_token = issue_approval_token(
            high_cmd, "dean-001", "DEAN", module="Faculty Management", action_type="DELETE"
        )
        high_risk = assess_workflow_risk(
            high_nlu, high_plan, command=high_cmd, auth_token=reg_token, approval_token=app_token
        )
        high_dec = evaluate_decision(
            high_nlu,
            high_cap,
            high_plan,
            high_risk,
            command=high_cmd,
            auth_token=reg_token,
            approval_token=app_token,
        )
        self.assertEqual(high_dec.decision, FinalDecision.BLOCK)
        self.assertFalse(high_dec.execution_allowed)
        self.assertIsNone(high_dec.decision_proof)
        self.assertFalse(high_dec.audit_logged)

        # 3. CRITICAL DELETE even with explicit policy & all valid tokens must fail closed if audit fails.
        crit_cmd = "Delete all student records in CSE"
        crit_nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        crit_cap = validate_capability(crit_nlu)
        crit_plan = create_execution_plan(crit_nlu)
        super_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        crit_app = issue_approval_token(crit_cmd, "dean-001", "DEAN")
        crit_enh = issue_enhanced_auth_token(crit_cmd, "sup-001", "SUPER_ADMIN")
        crit_risk = assess_workflow_risk(
            crit_nlu,
            crit_plan,
            command=crit_cmd,
            auth_token=super_token,
            approval_token=crit_app,
            enhanced_auth_token=crit_enh,
        )
        delete_policy = CriticalSecurityPolicy(
            allow_critical_execution=True,
            allowed_modules=frozenset({"Student Management"}),
            allowed_actions=frozenset({"DELETE"}),
        )
        crit_dec = evaluate_decision(
            crit_nlu,
            crit_cap,
            crit_plan,
            crit_risk,
            command=crit_cmd,
            auth_token=super_token,
            approval_token=crit_app,
            enhanced_auth_token=crit_enh,
            critical_policy=delete_policy,
        )
        self.assertEqual(crit_dec.decision, FinalDecision.BLOCK)
        self.assertFalse(crit_dec.execution_allowed)
        self.assertIsNone(crit_dec.decision_proof)
        self.assertFalse(crit_dec.audit_logged)

        # 4. Orchestrator execution_node blocks sensitive operation whose audit_logged is False.
        exec_res = orchestrator.execution_node(
            {
                "user_command": high_cmd,
                "auth_token": reg_token,
                "approval_token": app_token,
                "nlu_result": high_nlu.model_dump(mode="json"),
                "capability_result": high_cap.model_dump(mode="json"),
                "planning_result": high_plan.model_dump(mode="json"),
                "risk_result": high_risk.model_dump(mode="json"),
                "decision_result": {
                    **high_dec.model_dump(mode="json"),
                    "decision": "PROCEED",
                    "execution_allowed": True,
                },
                "approval_result": {"approval_status": "APPROVED"},
            }
        )
        self.assertIn("error", exec_res)
        self.assertIn("Execution blocked", exec_res["response"])


class TestDecisionOrchestratorAndApiIntegration(unittest.TestCase):
    """End-to-end integration tests across LangGraph orchestrator and FastAPI endpoints."""

    def setUp(self) -> None:
        self.mock_risk_audit = MagicMock()
        self.mock_decision_audit = MagicMock()
        self.mock_approval_requests = MagicMock()
        self.mock_approval_requests.find_one.return_value = None
        self.mock_approval_history = MagicMock()
        self.mock_execution_logs = MagicMock()
        self.mock_execution_idempotency = MagicMock()
        self.mock_execution_idempotency.find_one.return_value = None
        self.risk_db_patch = patch(
            "app.agents.risk_decision_agent.database",
            new={"risk_assessments": self.mock_risk_audit},
        )
        self.decision_db_patch = patch(
            "app.agents.decision_agent.database",
            new={"decision_logs": self.mock_decision_audit},
        )
        self.approval_db_patch = patch(
            "app.agents.approval_agent.database",
            new={
                "approval_requests": self.mock_approval_requests,
                "approval_history": self.mock_approval_history,
            },
        )
        self.execution_db_patch = patch(
            "app.agents.execution_agent.database",
            new={
                "execution_logs": self.mock_execution_logs,
                "execution_idempotency": self.mock_execution_idempotency,
            },
        )
        self.verification_db_patch = patch(
            "app.agents.verification_agent.database",
            new={"verification_records": MagicMock()},
        )
        self.attendance_col_patch = patch(
            "app.agents.attendance_agent.attendance_collection",
            new=MagicMock(),
        )
        self.risk_db_patch.start()
        self.decision_db_patch.start()
        self.approval_db_patch.start()
        self.execution_db_patch.start()
        self.verification_db_patch.start()
        self.attendance_col_patch.start()

    def tearDown(self) -> None:
        self.attendance_col_patch.stop()
        self.verification_db_patch.stop()
        self.execution_db_patch.stop()
        self.approval_db_patch.stop()
        self.decision_db_patch.stop()
        self.risk_db_patch.stop()

    def test_orchestrator_runs_decision_node_across_all_paths(self) -> None:
        # 1. Authorized LOW -> PROCEED -> approval NOT_REQUIRED -> execution
        low_cmd = "Show students below 75% attendance in CSE"
        low_nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        fake_att = {
            "success": True,
            "department": "CSE",
            "threshold": 75.0,
            "condition": "below",
            "total_records_scanned": 5,
            "matching_students": 2,
            "students": [],
            "message": "Found 2 students.",
        }
        with patch("app.orchestrator.analyze_user_command", return_value=low_nlu), patch(
            "app.orchestrator.search_attendance", return_value=fake_att
        ) as mock_search:
            low_state = orchestrator.nexora_workflow.invoke(
                {"user_command": low_cmd, "auth_token": fac_token}
            )
        mock_search.assert_called_once()
        self.assertEqual(low_state["decision_result"]["decision"], "PROCEED")
        self.assertTrue(low_state["decision_result"]["execution_allowed"])
        self.assertEqual(low_state["approval_result"]["approval_status"], "NOT_REQUIRED")
        self.assertTrue(low_state["execution_result"]["success"])

        # 2. Unauthorized user -> REJECT -> stops before approval & execution
        stu_token = issue_backend_auth_token("stu-001", "STUDENT")
        with patch("app.orchestrator.analyze_user_command", return_value=low_nlu):
            unauth_state = orchestrator.nexora_workflow.invoke(
                {"user_command": low_cmd, "auth_token": stu_token}
            )
        self.assertEqual(unauth_state["decision_result"]["decision"], "REJECT")
        self.assertFalse(unauth_state["decision_result"]["execution_allowed"])
        self.assertNotIn("approval_result", unauth_state)
        self.assertNotIn("execution_result", unauth_state)

        # 3. HIGH without approval -> REQUEST_APPROVAL -> approval PENDING -> stops before execution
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
                {"user_command": high_cmd, "auth_token": reg_token}
            )
        self.assertEqual(high_state["decision_result"]["decision"], "REQUEST_APPROVAL")
        self.assertEqual(high_state["approval_result"]["approval_status"], "PENDING")
        self.assertNotIn("execution_result", high_state)

        # 4. CRITICAL default -> BLOCK -> stops before approval & execution
        crit_cmd = "Delete all student records in CSE"
        crit_nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        super_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        with patch("app.orchestrator.analyze_user_command", return_value=crit_nlu):
            crit_state = orchestrator.nexora_workflow.invoke(
                {"user_command": crit_cmd, "auth_token": super_token}
            )
        self.assertEqual(crit_state["decision_result"]["decision"], "BLOCK")
        self.assertFalse(crit_state["decision_result"]["execution_allowed"])
        self.assertNotIn("approval_result", crit_state)
        self.assertNotIn("execution_result", crit_state)

    def test_execution_node_blocks_modified_decision_result(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=fac_token)
        decision = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=fac_token)

        tampered_decision = decision.model_dump(mode="json")
        tampered_decision["risk_level"] = "CRITICAL"

        exec_res = orchestrator.execution_node(
            {
                "user_command": cmd,
                "auth_token": fac_token,
                "nlu_result": nlu.model_dump(mode="json"),
                "capability_result": cap.model_dump(mode="json"),
                "planning_result": plan.model_dump(mode="json"),
                "risk_result": risk.model_dump(mode="json"),
                "decision_result": tampered_decision,
                "approval_result": {"approval_status": "NOT_REQUIRED"},
            }
        )
        self.assertIn("error", exec_res)
        self.assertIn("Execution blocked", exec_res["response"])

    def test_fastapi_decision_check_and_approval_check_endpoints(self) -> None:
        client = TestClient(app_main.app)

        # 1. Authorized LOW request to /api/agents/decision-check -> PROCEED
        low_nlu = make_nlu(
            intent="Show students below 75% attendance in CSE",
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        with patch("app.main.analyze_user_command", return_value=low_nlu):
            resp = client.post(
                "/api/agents/decision-check",
                headers={"Authorization": f"Bearer {fac_token}"},
                json={"command": "Show students below 75% attendance in CSE"},
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["decision"]["decision"], "PROCEED")
        self.assertTrue(body["decision"]["execution_allowed"])

        # 2. HIGH request with verified approval via /api/agents/approval-check -> PROCEED + APPROVED
        high_cmd = "Delete faculty member FAC-101"
        high_nlu = make_nlu(
            intent="Delete faculty member FAC-101",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        app_token = issue_approval_token(
            high_cmd, "dean-001", "DEAN", module="Faculty Management", action_type="DELETE"
        )
        with patch("app.main.analyze_user_command", return_value=high_nlu):
            app_resp = client.post(
                "/api/agents/approval-check",
                headers={
                    "Authorization": f"Bearer {reg_token}",
                    "X-Approval-Token": app_token,
                },
                json={"command": high_cmd},
            )
        self.assertEqual(app_resp.status_code, 200)
        app_body = app_resp.json()
        self.assertEqual(app_body["decision"]["decision"], "PROCEED")
        self.assertEqual(app_body["approval"]["approval_status"], "APPROVED")

        # 3. Spoofed CRITICAL request via /api/agents/decision-check -> BLOCK
        crit_nlu = make_nlu(
            intent="Delete all student records in CSE",
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        with patch("app.main.analyze_user_command", return_value=crit_nlu):
            crit_resp = client.post(
                "/api/agents/decision-check",
                json={
                    "command": "Delete all student records in CSE",
                    "user_role": "SUPER_ADMIN",
                    "approved": True,
                    "execution_allowed": True,
                    "enhanced_authorization": True,
                },
            )
        self.assertEqual(crit_resp.status_code, 200)
        crit_body = crit_resp.json()
        self.assertEqual(crit_body["decision"]["decision"], "BLOCK")
        self.assertFalse(crit_body["decision"]["execution_allowed"])


if __name__ == "__main__":
    unittest.main()

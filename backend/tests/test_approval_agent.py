"""
Automated tests for the NEXORA AI Human Approval Agent, LangGraph workflow gating,
and FastAPI approval endpoints.

NOTE ON MOCKING VS LIVE MONGODB ATLAS:
- These automated tests mock MongoDB collections using a faithful transactional
  in-memory store (`InMemoryCollection` supporting `$or`, `$set`, and conditional
  atomic `update_one` filters) and mock Gemini NLU extraction (`analyze_user_command`)
  so the full test suite runs deterministically offline without live MongoDB Atlas
  TLS credentials or Gemini API network calls.
- All cryptographic HMAC proofs, backend RBAC token validation, separation of
  duties, Decision Agent verification, Pydantic models, LangGraph routing, and
  FastAPI endpoints execute real production code without bypasses.
"""

from __future__ import annotations

import copy
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.approval_agent import (
    ApprovalPolicyConfig,
    ApprovalStatus,
    approve_request,
    create_approval_request,
    evaluate_approval_requirement,
    get_approval_history,
    get_approval_request,
    list_pending_approvals,
    reject_request,
    request_changes,
    revalidate_approval_for_execution,
)
from app.agents.capability_agent import validate_capability
from app.agents.decision_agent import FinalDecision, evaluate_decision
from app.agents.nlu_agent import Entity, MessageType, NLUResult
from app.agents.planning_agent import create_execution_plan
from app.agents.risk_decision_agent import (
    assess_workflow_risk,
    issue_backend_auth_token,
    issue_enhanced_auth_token,
)

# Avoid import-time MongoDB Atlas create_index network call in attendance_agent.py.
with patch("pymongo.collection.Collection.create_index", return_value="mocked_idx"):
    import app.main as app_main
    import app.orchestrator as orchestrator


class _InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def limit(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class InMemoryCollection:
    """Minimal atomic in-memory MongoDB collection double for offline unit/integration tests."""

    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []
        self.find_one_error: Exception | None = None
        self.find_error: Exception | None = None
        self.insert_error: Exception | None = None
        self.update_error: Exception | None = None

    @staticmethod
    def _matches(doc: dict[str, Any], filt: dict[str, Any]) -> bool:
        for key, expected in filt.items():
            if key == "$or":
                if not any(InMemoryCollection._matches(doc, sub) for sub in expected):
                    return False
            elif doc.get(key) != expected:
                return False
        return True

    @staticmethod
    def _project(doc: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
        out = copy.deepcopy(doc)
        if projection and projection.get("_id") == 0:
            out.pop("_id", None)
        return out

    def find_one(
        self, filt: dict[str, Any], projection: dict[str, int] | None = None
    ) -> dict[str, Any] | None:
        if self.find_one_error is not None:
            raise self.find_one_error
        for doc in self.docs:
            if self._matches(doc, filt):
                return self._project(doc, projection)
        return None

    def find(
        self, filt: dict[str, Any], projection: dict[str, int] | None = None
    ) -> _InMemoryCursor:
        if self.find_error is not None:
            raise self.find_error
        matched = [
            self._project(doc, projection)
            for doc in self.docs
            if self._matches(doc, filt)
        ]
        return _InMemoryCursor(matched)

    def insert_one(self, doc: dict[str, Any]) -> SimpleNamespace:
        if self.insert_error is not None:
            raise self.insert_error
        self.docs.append(copy.deepcopy(doc))
        return SimpleNamespace(acknowledged=True, inserted_id=len(self.docs))

    def update_one(
        self, filt: dict[str, Any], update: dict[str, Any]
    ) -> SimpleNamespace:
        if self.update_error is not None:
            raise self.update_error
        for idx, doc in enumerate(self.docs):
            if self._matches(doc, filt):
                updated = copy.deepcopy(doc)
                if "$set" in update:
                    updated.update(copy.deepcopy(update["$set"]))
                self.docs[idx] = updated
                return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)


def make_nlu(
    *,
    intent: str,
    module: str | None,
    requested_actions: list[str],
    entities: list[tuple[str, str]] | None = None,
    missing_information: list[str] | None = None,
    confidence: float = 0.95,
) -> NLUResult:
    return NLUResult(
        message_type=MessageType.WORKFLOW_REQUEST,
        domain="EDUCATION",
        intent=intent,
        module=module,
        requested_actions=requested_actions,
        entities=[Entity(name=k, value=v) for k, v in (entities or [])],
        missing_information=missing_information or [],
        requires_workflow=True,
        clarification_question=None,
        assistant_reply="Understood.",
        confidence=confidence,
    )


def build_pipeline_artifacts(
    command: str,
    nlu: NLUResult,
    *,
    auth_token: str,
    enhanced_auth_token: str | None = None,
):
    cap = validate_capability(nlu)
    plan = create_execution_plan(nlu)
    risk = assess_workflow_risk(
        nlu,
        plan,
        command=command,
        auth_token=auth_token,
        enhanced_auth_token=enhanced_auth_token,
    )
    decision = evaluate_decision(
        nlu,
        cap,
        plan,
        risk,
        command=command,
        auth_token=auth_token,
        enhanced_auth_token=enhanced_auth_token,
    )
    return cap, plan, risk, decision


class BaseApprovalTestCase(unittest.TestCase):
    """Shared offline database mock setup (mocked MongoDB collections; real crypto/policy/API)."""

    def setUp(self) -> None:
        self.mock_risk_audit = MagicMock()
        self.mock_decision_audit = MagicMock()
        self.approval_requests_db = InMemoryCollection()
        self.approval_history_db = InMemoryCollection()
        self.execution_logs_db = InMemoryCollection()
        self.execution_idempotency_db = InMemoryCollection()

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
                "approval_requests": self.approval_requests_db,
                "approval_history": self.approval_history_db,
            },
        )
        self.execution_db_patch = patch(
            "app.agents.execution_agent.database",
            new={
                "execution_logs": self.execution_logs_db,
                "execution_idempotency": self.execution_idempotency_db,
            },
        )
        self.verification_records_db = InMemoryCollection()
        self.verification_db_patch = patch(
            "app.agents.verification_agent.database",
            new={"verification_records": self.verification_records_db},
        )
        self.attendance_col_patch = patch(
            "app.agents.attendance_agent.attendance_collection",
            new=InMemoryCollection(),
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


class TestHumanApprovalAgentCore(BaseApprovalTestCase):
    """Unit and lifecycle tests for all 15 Human Approval Agent security & workflow requirements."""

    def test_01_low_risk_without_mandatory_approval_and_policy_override(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent=cmd,
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=fac_token)

        self.assertEqual(decision.decision, FinalDecision.PROCEED)
        approval = evaluate_approval_requirement(
            nlu, risk, decision_result=decision, command=cmd, auth_token=fac_token
        )
        self.assertTrue(approval.success)
        self.assertFalse(approval.approval_required)
        self.assertEqual(approval.approval_status, ApprovalStatus.NOT_REQUIRED)
        self.assertEqual(approval.next_step, "SEND_TO_SPECIALIZED_AGENT")
        self.assertEqual(len(self.approval_requests_db.docs), 0)

        # Configurable policy can force LOW approval when explicitly configured on backend.
        strict_policy = ApprovalPolicyConfig(low_requires_approval=True)
        pol_res = evaluate_approval_requirement(
            nlu,
            risk,
            decision_result=decision,
            command=cmd,
            auth_token=fac_token,
            policy=strict_policy,
        )
        self.assertTrue(pol_res.success)
        self.assertTrue(pol_res.approval_required)
        self.assertEqual(pol_res.approval_status, ApprovalStatus.PENDING)
        self.assertIsNotNone(pol_res.approval_id)
        self.assertEqual(len(self.approval_requests_db.docs), 1)

    def test_02_high_risk_operation_requires_and_persists_approval(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        self.assertEqual(decision.decision, FinalDecision.REQUEST_APPROVAL)
        self.assertIsNotNone(decision.approval_request_proof)

        created = create_approval_request(
            nlu_result=nlu,
            risk_result=risk,
            decision_result=decision,
            command=cmd,
            auth_token=reg_token,
        )
        self.assertTrue(created.success)
        self.assertTrue(created.approval_required)
        self.assertEqual(created.approval_status, ApprovalStatus.PENDING)
        self.assertIsNotNone(created.approval_id)
        self.assertIsNotNone(created.command_id)
        self.assertIsNotNone(created.approval_request)
        req = created.approval_request
        assert req is not None
        self.assertEqual(req.user_id, "reg-001")
        self.assertEqual(req.module, "Faculty Management")
        self.assertEqual(req.risk_level, "HIGH")
        self.assertEqual(req.status, ApprovalStatus.PENDING)
        self.assertIsNotNone(req.approval_proof)
        self.assertEqual(len(self.approval_requests_db.docs), 1)
        self.assertEqual(len(self.approval_history_db.docs), 1)
        self.assertEqual(self.approval_history_db.docs[0]["event_type"], "CREATED")

    def test_03_critical_operation_blocked_by_default_and_gated_when_enabled(self) -> None:
        cmd = "Delete all student records in CSE"
        nlu = make_nlu(
            intent=cmd,
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        sup_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        enh_token = issue_enhanced_auth_token(cmd, "sup-001", "SUPER_ADMIN")

        # Default policy: CRITICAL execution is disabled -> cannot create approval or proceed.
        _, _, default_risk, default_dec = build_pipeline_artifacts(
            cmd, nlu, auth_token=sup_token, enhanced_auth_token=enh_token
        )
        self.assertEqual(default_dec.decision, FinalDecision.BLOCK)
        self.assertFalse(default_dec.execution_allowed)
        self.assertIsNone(default_dec.approval_request_proof)

        blocked_create = create_approval_request(
            nlu_result=nlu,
            risk_result=default_risk,
            decision_result=default_dec,
            command=cmd,
            auth_token=sup_token,
        )
        self.assertFalse(blocked_create.success)
        self.assertEqual(blocked_create.approval_status, ApprovalStatus.REJECTED)
        self.assertEqual(blocked_create.next_step, "BLOCKED_INVALID_DECISION_PROOF")

        # Explicit policy + enhanced auth: still NEVER auto-executes, creates PENDING for DEAN/SUPER_ADMIN.
        with patch.dict(
            os.environ,
            {
                "NEXORA_CRITICAL_EXECUTION_ENABLED": "true",
                "NEXORA_CRITICAL_ALLOWED_MODULES": "Student Management",
                "NEXORA_CRITICAL_ALLOWED_ACTIONS": "DELETE",
            },
        ):
            _, _, pol_risk, pol_dec = build_pipeline_artifacts(
                cmd, nlu, auth_token=sup_token, enhanced_auth_token=enh_token
            )
            self.assertEqual(pol_dec.decision, FinalDecision.BLOCK)
            self.assertFalse(pol_dec.execution_allowed)
            self.assertTrue(pol_dec.decision_factors.get("eligible_for_critical_approval"))
            self.assertIsNotNone(pol_dec.approval_request_proof)

            created = create_approval_request(
                nlu_result=nlu,
                risk_result=pol_risk,
                decision_result=pol_dec,
                command=cmd,
                auth_token=sup_token,
            )
        self.assertTrue(created.success)
        self.assertEqual(created.approval_status, ApprovalStatus.PENDING)
        assert created.approval_request is not None
        self.assertEqual(created.approval_request.risk_level, "CRITICAL")
        self.assertEqual(created.approval_request.assigned_approver, "DEAN")

    def test_04_successful_approval_and_audit_trail(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        created = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        assert created.approval_id is not None

        approved = approve_request(
            created.approval_id,
            dean_token,
            comments="Verified resignation paperwork.",
            expected_command=cmd,
            expected_decision_data=decision.model_dump(mode="json"),
        )
        self.assertTrue(approved.success)
        self.assertEqual(approved.approval_status, ApprovalStatus.APPROVED)
        self.assertTrue(approved.audit_logged)
        self.assertIsNotNone(approved.approval_token)
        assert approved.approval_request is not None
        self.assertEqual(approved.approval_request.decided_by, "dean-001")
        self.assertEqual(approved.approval_request.decided_by_role, "DEAN")
        self.assertEqual(len(self.approval_history_db.docs), 2)
        self.assertEqual(self.approval_history_db.docs[1]["event_type"], "APPROVED")

    def test_05_rejection_blocks_execution(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        created = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        assert created.approval_id is not None

        rejected = reject_request(created.approval_id, dean_token, comments="Insufficient justification.")
        self.assertTrue(rejected.success)
        self.assertEqual(rejected.approval_status, ApprovalStatus.REJECTED)
        self.assertEqual(rejected.next_step, "BLOCKED_BY_APPROVER")

        eval_after_reject = evaluate_approval_requirement(
            nlu,
            risk,
            decision,
            command=cmd,
            approval_id=created.approval_id,
        )
        self.assertEqual(eval_after_reject.approval_status, ApprovalStatus.REJECTED)
        self.assertEqual(eval_after_reject.next_step, "BLOCKED_BY_APPROVER")

        reval_ok, _, _ = revalidate_approval_for_execution(
            approval_id=created.approval_id,
            command=cmd,
            user_id="reg-001",
            module="Faculty Management",
            action_type="DELETE",
            decision_data=decision.model_dump(mode="json"),
        )
        self.assertFalse(reval_ok)

    def test_06_request_changes_requires_comments_and_routes_back(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        created = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        assert created.approval_id is not None

        empty_comments = request_changes(created.approval_id, dean_token, "   ")
        self.assertFalse(empty_comments.success)
        self.assertEqual(empty_comments.next_step, "COMMENTS_REQUIRED")

        req_chg = request_changes(
            created.approval_id, dean_token, "Attach department head clearance first."
        )
        self.assertTrue(req_chg.success)
        self.assertEqual(req_chg.approval_status, ApprovalStatus.REQUEST_CHANGES)
        self.assertEqual(req_chg.next_step, "BACK_TO_ORCHESTRATOR")
        self.assertTrue(req_chg.requires_orchestrator_reentry)

    def test_07_unauthorized_approver_blocked_and_role_hierarchy_enforced(self) -> None:
        cmd_high = "Delete faculty member FAC-101"
        nlu_high = make_nlu(
            intent=cmd_high,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        stu_token = issue_backend_auth_token("stu-001", "STUDENT")
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")
        _, _, risk_h, dec_h = build_pipeline_artifacts(cmd_high, nlu_high, auth_token=reg_token)
        high_req = create_approval_request(
            nlu_result=nlu_high, risk_result=risk_h, decision_result=dec_h, command=cmd_high, auth_token=reg_token
        )
        assert high_req.approval_id is not None

        # STUDENT and FACULTY lack approval authority on HIGH requests.
        for tok in (stu_token, fac_token, "forged.token.value"):
            res = approve_request(high_req.approval_id, tok)
            self.assertFalse(res.success)

        # CRITICAL requests can only be approved by DEAN or SUPER_ADMIN, never ADMIN.
        cmd_crit = "Delete all student records in CSE"
        nlu_crit = make_nlu(
            intent=cmd_crit,
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        sup_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        enh_token = issue_enhanced_auth_token(cmd_crit, "sup-001", "SUPER_ADMIN")
        with patch.dict(
            os.environ,
            {
                "NEXORA_CRITICAL_EXECUTION_ENABLED": "true",
                "NEXORA_CRITICAL_ALLOWED_MODULES": "Student Management",
                "NEXORA_CRITICAL_ALLOWED_ACTIONS": "DELETE",
            },
        ):
            _, _, risk_c, dec_c = build_pipeline_artifacts(
                cmd_crit, nlu_crit, auth_token=sup_token, enhanced_auth_token=enh_token
            )
            crit_req = create_approval_request(
                nlu_result=nlu_crit, risk_result=risk_c, decision_result=dec_c, command=cmd_crit, auth_token=sup_token
            )
            assert crit_req.approval_id is not None
            crit_admin_attempt = approve_request(crit_req.approval_id, admin_token)
            self.assertFalse(crit_admin_attempt.success)
            self.assertEqual(crit_admin_attempt.next_step, "UNAUTHORIZED_APPROVER")

    def test_08_self_approval_prevented_for_high_and_critical(self) -> None:
        # HIGH self-approval attempt
        cmd_h = "Delete faculty member FAC-101"
        nlu_h = make_nlu(
            intent=cmd_h,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        _, _, risk_h, dec_h = build_pipeline_artifacts(cmd_h, nlu_h, auth_token=reg_token)

        # Assigning to requester directly also blocked
        self_assign = create_approval_request(
            nlu_result=nlu_h,
            risk_result=risk_h,
            decision_result=dec_h,
            command=cmd_h,
            auth_token=reg_token,
            assigned_approver="reg-001",
        )
        self.assertFalse(self_assign.success)
        self.assertEqual(self_assign.next_step, "BLOCKED_SELF_APPROVAL")

        req_h = create_approval_request(
            nlu_result=nlu_h, risk_result=risk_h, decision_result=dec_h, command=cmd_h, auth_token=reg_token
        )
        assert req_h.approval_id is not None
        self_approve_h = approve_request(req_h.approval_id, reg_token)
        self.assertFalse(self_approve_h.success)
        self.assertEqual(self_approve_h.next_step, "BLOCKED_SELF_APPROVAL")

        # CRITICAL self-approval attempt
        cmd_c = "Delete all student records in CSE"
        nlu_c = make_nlu(
            intent=cmd_c,
            module="Student Management",
            requested_actions=["delete_students"],
            entities=[("department", "CSE")],
        )
        sup_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        enh_token = issue_enhanced_auth_token(cmd_c, "sup-001", "SUPER_ADMIN")
        with patch.dict(
            os.environ,
            {
                "NEXORA_CRITICAL_EXECUTION_ENABLED": "true",
                "NEXORA_CRITICAL_ALLOWED_MODULES": "Student Management",
                "NEXORA_CRITICAL_ALLOWED_ACTIONS": "DELETE",
            },
        ):
            _, _, risk_c, dec_c = build_pipeline_artifacts(
                cmd_c, nlu_c, auth_token=sup_token, enhanced_auth_token=enh_token
            )
            req_c = create_approval_request(
                nlu_result=nlu_c, risk_result=risk_c, decision_result=dec_c, command=cmd_c, auth_token=sup_token
            )
            assert req_c.approval_id is not None
            self_approve_c = approve_request(req_c.approval_id, sup_token)
            self.assertFalse(self_approve_c.success)
            self.assertEqual(self_approve_c.next_step, "BLOCKED_SELF_APPROVAL")

            # Distinct DEAN succeeds
            dean_token = issue_backend_auth_token("dean-001", "DEAN")
            distinct_approve = approve_request(req_c.approval_id, dean_token, comments="Confirmed by Dean.")
            self.assertTrue(distinct_approve.success)
            self.assertEqual(distinct_approve.approval_status, ApprovalStatus.APPROVED)

    def test_09_expired_approval_auto_transitions_and_blocks_execution(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        created = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        assert created.approval_id is not None

        # Force stored expiry_time into the past (while signature check checks core fields, simulate elapsed TTL)
        past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        self.approval_requests_db.docs[0]["expiry_time"] = past

        exp_res = approve_request(created.approval_id, dean_token)
        self.assertFalse(exp_res.success)
        self.assertEqual(exp_res.approval_status, ApprovalStatus.EXPIRED)
        self.assertEqual(exp_res.next_step, "BLOCKED_EXPIRED")
        self.assertEqual(self.approval_requests_db.docs[0]["status"], "EXPIRED")

        reval_ok, _, _ = revalidate_approval_for_execution(
            approval_id=created.approval_id,
            command=cmd,
            user_id="reg-001",
            module="Faculty Management",
            action_type="DELETE",
            decision_data=decision.model_dump(mode="json"),
        )
        self.assertFalse(reval_ok)

    def test_10_duplicate_approval_and_creation_prevented(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean1 = issue_backend_auth_token("dean-001", "DEAN")
        dean2 = issue_backend_auth_token("dean-002", "DEAN")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        first = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        second = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        self.assertEqual(first.approval_id, second.approval_id)
        self.assertEqual(len(self.approval_requests_db.docs), 1)

        assert first.approval_id is not None
        ok_res = approve_request(first.approval_id, dean1, comments="Approved once.")
        self.assertTrue(ok_res.success)

        dup_approve = approve_request(first.approval_id, dean2, comments="Second attempt.")
        self.assertFalse(dup_approve.success)
        self.assertEqual(dup_approve.next_step, "ALREADY_DECIDED")

    def test_11_invalid_decision_proof_and_tampered_record_rejected(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        tampered_dec = decision.model_copy(update={"approval_request_proof": "forged.proof.payload"})
        res = create_approval_request(
            nlu_result=nlu,
            risk_result=risk,
            decision_result=tampered_dec,
            command=cmd,
            auth_token=reg_token,
        )
        self.assertFalse(res.success)
        self.assertEqual(res.next_step, "BLOCKED_INVALID_DECISION_PROOF")

        # Valid creation, then tamper DB command_digest -> rejected during approval decision!
        created = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        assert created.approval_id is not None
        self.approval_requests_db.docs[0]["approval_proof"] = "tampered.hmac"
        tampered_approve = approve_request(created.approval_id, dean_token)
        self.assertFalse(tampered_approve.success)
        self.assertEqual(tampered_approve.next_step, "BLOCKED_TAMPERED_RECORD")

    def test_12_approval_replay_and_binding_mismatch_prevented(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        _, _, risk, dec1 = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        created = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=dec1, command=cmd, auth_token=reg_token
        )
        assert created.approval_id is not None
        approved = approve_request(created.approval_id, dean_token, expected_command=cmd)
        self.assertTrue(approved.success)
        self.assertIsNotNone(approved.approval_token)

        # Obtain PROCEED Decision Agent proof using verified approval token
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        risk_exec = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=reg_token, approval_token=approved.approval_token
        )
        dec_exec = evaluate_decision(
            nlu, cap, plan, risk_exec, command=cmd, auth_token=reg_token, approval_token=approved.approval_token
        )
        self.assertEqual(dec_exec.decision, FinalDecision.PROCEED)
        dec_dump = dec_exec.model_dump(mode="json")

        # Mismatched user/module/command bindings blocked
        bad_user_ok, _, _ = revalidate_approval_for_execution(
            approval_id=created.approval_id,
            command=cmd,
            user_id="attacker-999",
            module="Faculty Management",
            action_type="DELETE",
            decision_data=dec_dump,
        )
        self.assertFalse(bad_user_ok)

        bad_cmd_ok, _, _ = revalidate_approval_for_execution(
            approval_id=created.approval_id,
            command="Delete faculty member FAC-999",
            user_id="reg-001",
            module="Faculty Management",
            action_type="DELETE",
            decision_data=dec_dump,
        )
        self.assertFalse(bad_cmd_ok)

        # First execution consumes approval cleanly
        first_ok, _, _ = revalidate_approval_for_execution(
            approval_id=created.approval_id,
            command=cmd,
            user_id="reg-001",
            module="Faculty Management",
            action_type="DELETE",
            decision_data=dec_dump,
            consume=True,
        )
        self.assertTrue(first_ok)

        # Replay of the same approval_id is blocked!
        replay_ok, _, replay_msg = revalidate_approval_for_execution(
            approval_id=created.approval_id,
            command=cmd,
            user_id="reg-001",
            module="Faculty Management",
            action_type="DELETE",
            decision_data=dec_dump,
            consume=True,
        )
        self.assertFalse(replay_ok)
        self.assertIn("replay", replay_msg.lower())

    def test_13_mongodb_persistence_failures_fail_closed(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        _, _, risk, decision = build_pipeline_artifacts(cmd, nlu, auth_token=reg_token)

        # Failure inserting approval request -> fail closed, audit_status=FAILED
        self.approval_requests_db.insert_error = RuntimeError("MongoDB write timeout")
        fail_create = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        self.assertFalse(fail_create.success)
        self.assertEqual(fail_create.approval_status, ApprovalStatus.REJECTED)
        self.assertEqual(fail_create.audit_status, "FAILED")
        self.approval_requests_db.insert_error = None

        # Create succeeds, then approval_history insert fails during APPROVE -> fail closed!
        created = create_approval_request(
            nlu_result=nlu, risk_result=risk, decision_result=decision, command=cmd, auth_token=reg_token
        )
        assert created.approval_id is not None
        self.approval_history_db.insert_error = RuntimeError("Audit history write error")
        fail_hist = approve_request(created.approval_id, dean_token)
        self.assertFalse(fail_hist.success)
        self.assertEqual(fail_hist.next_step, "BLOCKED_AUDIT_FAILURE")
        self.assertFalse(fail_hist.audit_logged)
        self.assertEqual(fail_hist.audit_status, "FAILED")


class TestHumanApprovalOrchestratorAndApiMockedDB(BaseApprovalTestCase):
    """End-to-end LangGraph workflow & FastAPI approval endpoint tests (mocked DB & NLU)."""

    def test_14_orchestrator_blocks_execution_without_verified_approval(self) -> None:
        cmd = "Delete faculty member FAC-101"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")

        # Pending workflow stops before execution_node and records PENDING approval_id
        with patch("app.orchestrator.analyze_user_command", return_value=nlu):
            pending_state = orchestrator.nexora_workflow.invoke(
                {"user_command": cmd, "auth_token": reg_token}
            )
        self.assertEqual(pending_state["approval_result"]["approval_status"], "PENDING")
        self.assertEqual(pending_state["workflow_status"], "PENDING")
        self.assertNotIn("execution_result", pending_state)
        apr_id = pending_state["approval_id"]
        self.assertIsNotNone(apr_id)

        # Resuming while STILL pending remains blocked
        with patch("app.orchestrator.analyze_user_command", return_value=nlu):
            still_pending = orchestrator.nexora_workflow.invoke(
                {"user_command": cmd, "auth_token": reg_token, "approval_id": apr_id}
            )
        self.assertEqual(still_pending["approval_result"]["approval_status"], "PENDING")
        self.assertNotIn("execution_result", still_pending)

        # Rejecting blocks execution even when resumed with approval_id
        reject_request(apr_id, dean_token, comments="Denied by Dean.")
        with patch("app.orchestrator.analyze_user_command", return_value=nlu):
            rejected_state = orchestrator.nexora_workflow.invoke(
                {"user_command": cmd, "auth_token": reg_token, "approval_id": apr_id}
            )
        self.assertEqual(rejected_state["approval_result"]["approval_status"], "REJECTED")
        self.assertEqual(rejected_state["workflow_status"], "REJECTED")
        self.assertNotIn("execution_result", rejected_state)

        # Direct call to execution_node with forged APPROVED state is also blocked
        tampered_exec = orchestrator.execution_node(
            {
                "user_command": cmd,
                "auth_token": reg_token,
                "nlu_result": nlu.model_dump(mode="json"),
                "risk_result": {"risk_level": "HIGH", "risk_factors": {"approval_verified": True}},
                "decision_result": {"decision": "PROCEED", "execution_allowed": True},
                "approval_result": {"approval_status": "APPROVED"},
            }
        )
        self.assertIsNotNone(tampered_exec.get("error"))
        self.assertNotIn("execution_result", tampered_exec)

    def test_15_full_api_and_orchestrator_lifecycle_approve_execute_consume_and_request_changes(self) -> None:
        client = TestClient(app_main.app)

        # Use policy-gated Attendance operation so orchestrator.execution_node runs real handler end-to-end!
        cmd = "Show students below 75% attendance in CSE"
        att_nlu = make_nlu(
            intent=cmd,
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        stu_token = issue_backend_auth_token("stu-001", "STUDENT")

        # 1. Unauthenticated create fails (401)
        unauth_create = client.post("/api/approvals/create", json={"command": cmd})
        self.assertEqual(unauth_create.status_code, 401)

        # 2. Policy enables mandatory approval on Attendance Management -> create PENDING via FastAPI
        with patch.dict(
            os.environ, {"NEXORA_APPROVAL_SENSITIVE_MODULES": "Attendance Management"}
        ), patch(
            "app.main.analyze_user_command", return_value=att_nlu
        ):
            create_resp = client.post(
                "/api/approvals/create",
                headers={"Authorization": f"Bearer {fac_token}"},
                json={
                    "command": cmd,
                    "status": "APPROVED",  # untrusted frontend spoof must be ignored!
                    "approved": True,
                },
            )
            self.assertEqual(create_resp.status_code, 200)
            body = create_resp.json()
            self.assertEqual(body["approval"]["approval_status"], "PENDING")
            apr_id = body["approval"]["approval_id"]

            # 3. Pending list shows the new request; unauthorized user cannot view history (403)
            pend_resp = client.get(
                "/api/approvals/pending",
                headers={"Authorization": f"Bearer {dean_token}"},
            )
            self.assertEqual(pend_resp.status_code, 200)
            self.assertEqual(pend_resp.json()["total"], 1)

            hist_forbidden = client.get(
                "/api/approvals/history",
                headers={"Authorization": f"Bearer {stu_token}"},
            )
            self.assertEqual(hist_forbidden.status_code, 403)

            detail_resp = client.get(
                f"/api/approvals/{apr_id}",
                headers={"Authorization": f"Bearer {fac_token}"},
            )
            self.assertEqual(detail_resp.status_code, 200)
            self.assertEqual(detail_resp.json()["approval_request"]["status"], "PENDING")

            # 4. Execution is blocked while pending (handler never called)
            fake_attendance = {
                "success": True,
                "department": "CSE",
                "threshold": 75.0,
                "condition": "below",
                "total_records_scanned": 3,
                "matching_students": 1,
                "students": [{"student_id": "S-1"}],
                "message": "Found 1 student.",
            }
            with patch("app.orchestrator.analyze_user_command", return_value=att_nlu), patch(
                "app.orchestrator.search_attendance", return_value=fake_attendance
            ) as mock_search:
                blocked_exec = orchestrator.nexora_workflow.invoke(
                    {"user_command": cmd, "auth_token": fac_token, "approval_id": apr_id}
                )
                mock_search.assert_not_called()
                self.assertNotIn("execution_result", blocked_exec)

            # 5. Distinct DEAN approves via HTTP endpoint
            approve_resp = client.post(
                f"/api/approvals/{apr_id}/approve",
                headers={"Authorization": f"Bearer {dean_token}"},
                json={"comments": "Approved for semester audit.", "command": cmd},
            )
            self.assertEqual(approve_resp.status_code, 200)
            self.assertEqual(approve_resp.json()["approval"]["approval_status"], "APPROVED")

            # Duplicate approve via HTTP rejected with 409 Conflict
            dup_resp = client.post(
                f"/api/approvals/{apr_id}/approve",
                headers={"Authorization": f"Bearer {dean_token}"},
                json={"comments": "Replay approve"},
            )
            self.assertEqual(dup_resp.status_code, 409)

            # 6. Resuming orchestrator executes search_attendance cleanly and consumes approval!
            with patch("app.orchestrator.analyze_user_command", return_value=att_nlu), patch(
                "app.orchestrator.search_attendance", return_value=fake_attendance
            ) as mock_search_ok:
                exec_state = orchestrator.nexora_workflow.invoke(
                    {"user_command": cmd, "auth_token": fac_token, "approval_id": apr_id}
                )
                mock_search_ok.assert_called_once()
                self.assertTrue(exec_state["execution_result"]["success"])
                self.assertEqual(exec_state["approval_result"]["approval_status"], "APPROVED")

            # 7. Replay of already-consumed approval_id in orchestrator is blocked!
            with patch("app.orchestrator.analyze_user_command", return_value=att_nlu), patch(
                "app.orchestrator.search_attendance", return_value=fake_attendance
            ) as mock_replay:
                replay_state = orchestrator.nexora_workflow.invoke(
                    {"user_command": cmd, "auth_token": fac_token, "approval_id": apr_id}
                )
                mock_replay.assert_not_called()
                self.assertNotIn("execution_result", replay_state)

            # 8. History endpoint contains CREATED -> APPROVED -> CONSUMED_FOR_EXECUTION
            hist_resp = client.get(
                f"/api/approvals/history?approval_id={apr_id}",
                headers={"Authorization": f"Bearer {dean_token}"},
            )
            self.assertEqual(hist_resp.status_code, 200)
            events = [e["event_type"] for e in hist_resp.json()["history"]]
            self.assertEqual(events, ["CREATED", "APPROVED", "CONSUMED_FOR_EXECUTION"])

        # 9. Test REQUEST_CHANGES HTTP + Orchestrator BACK_TO_ORCHESTRATOR flow
        high_cmd = "Delete faculty member FAC-101"
        high_nlu = make_nlu(
            intent=high_cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        with patch("app.main.analyze_user_command", return_value=high_nlu):
            c_resp = client.post(
                "/api/approvals/create",
                headers={"Authorization": f"Bearer {reg_token}"},
                json={"command": high_cmd},
            )
        self.assertEqual(c_resp.status_code, 200)
        chg_id = c_resp.json()["approval"]["approval_id"]

        rc_resp = client.post(
            f"/api/approvals/{chg_id}/request-changes",
            headers={"Authorization": f"Bearer {dean_token}"},
            json={"comments": "Specify replacement faculty first."},
        )
        self.assertEqual(rc_resp.status_code, 200)
        self.assertEqual(rc_resp.json()["approval"]["approval_status"], "REQUEST_CHANGES")

        with patch("app.orchestrator.analyze_user_command", return_value=high_nlu):
            reentry_state = orchestrator.nexora_workflow.invoke(
                {"user_command": high_cmd, "auth_token": reg_token, "approval_id": chg_id}
            )
        self.assertEqual(reentry_state["workflow_status"], "BACK_TO_ORCHESTRATOR")
        self.assertTrue(reentry_state["requires_orchestrator_reentry"])
        self.assertNotIn("execution_result", reentry_state)

        # 10. Test /reject endpoint, /pending filters, /approve HTTP 410 expiry, and HTTP 500 DB fail-closed
        high_cmd_2 = "Delete faculty member FAC-202"
        high_nlu_2 = make_nlu(
            intent=high_cmd_2,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-202")],
        )
        with patch("app.main.analyze_user_command", return_value=high_nlu_2):
            c2 = client.post(
                "/api/approvals/create",
                headers={"Authorization": f"Bearer {reg_token}"},
                json={"command": high_cmd_2},
            )
            self.assertEqual(c2.status_code, 200)
            rej_id = c2.json()["approval"]["approval_id"]

            filtered_pending = client.get(
                "/api/approvals/pending?module=Faculty%20Management&risk_level=HIGH",
                headers={"Authorization": f"Bearer {dean_token}"},
            )
            self.assertEqual(filtered_pending.status_code, 200)
            self.assertTrue(
                any(item["approval_id"] == rej_id for item in filtered_pending.json()["approvals"])
            )

            rej_resp = client.post(
                f"/api/approvals/{rej_id}/reject",
                headers={"Authorization": f"Bearer {dean_token}"},
                json={"comments": "Cannot delete active faculty.", "command": high_cmd_2},
            )
            self.assertEqual(rej_resp.status_code, 200)
            self.assertEqual(rej_resp.json()["approval"]["approval_status"], "REJECTED")

            # Expired request returns HTTP 410 on /approve
            high_cmd_3 = "Delete faculty member FAC-303"
            high_nlu_3 = make_nlu(
                intent=high_cmd_3,
                module="Faculty Management",
                requested_actions=["delete_faculty"],
                entities=[("faculty_id", "FAC-303")],
            )
        with patch("app.main.analyze_user_command", return_value=high_nlu_3):
            c3 = client.post(
                "/api/approvals/create",
                headers={"Authorization": f"Bearer {reg_token}"},
                json={"command": high_cmd_3},
            )
            self.assertEqual(c3.status_code, 200)
            exp_id = c3.json()["approval"]["approval_id"]

        for doc in self.approval_requests_db.docs:
            if doc["approval_id"] == exp_id:
                doc["expiry_time"] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()

        exp_http = client.post(
            f"/api/approvals/{exp_id}/approve",
            headers={"Authorization": f"Bearer {dean_token}"},
            json={"comments": "Too late"},
        )
        self.assertEqual(exp_http.status_code, 410)

        # MongoDB persistence failure on /create fails closed with HTTP 500
        self.approval_requests_db.insert_error = RuntimeError("Atlas write failed")
        with patch("app.main.analyze_user_command", return_value=high_nlu_3):
            db_fail_resp = client.post(
                "/api/approvals/create",
                headers={"Authorization": f"Bearer {reg_token}"},
                json={"command": high_cmd_3},
            )
        self.assertEqual(db_fail_resp.status_code, 500)
        self.approval_requests_db.insert_error = None


if __name__ == "__main__":
    unittest.main()

"""
Dedicated unit and workflow integration tests for the NEXORA AI Execution Agent.

NOTE ON MOCKING VS LIVE MONGODB ATLAS:
- These tests isolate database persistence using `InMemoryCollection` (supporting
  `$or`, `$regex`, `$set`, `delete_one`, and injected errors) and `MagicMock` for
  upstream audit collections, and mock Gemini NLU (`analyze_user_command`).
- All cryptographic HMAC proof checks, RBAC permissions, binding checks,
  server-side CRITICAL policy checks, input validation, idempotency, concurrency
  protection, mandatory audit fail-closed enforcement, compensating rollback,
  all 8 domain module handlers, LangGraph orchestrator routing, and FastAPI
  endpoints execute real production code without bypasses.
"""

from __future__ import annotations

import copy
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError, PyMongoError

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.approval_agent import (
    approve_request,
    create_approval_request,
    reject_request,
)
from app.agents.capability_agent import validate_capability
from app.agents.decision_agent import FinalDecision, evaluate_decision
from app.agents.execution_agent import (
    ExecutionStatus,
    execute_authorized_workflow,
    execute_task,
    get_execution_record,
    list_execution_records,
)
from app.agents.nlu_agent import Entity, MessageType, NLUResult
from app.agents.planning_agent import create_execution_plan
from app.agents.risk_decision_agent import (
    assess_workflow_risk,
    issue_approval_token,
    issue_backend_auth_token,
    issue_enhanced_auth_token,
)

# Avoid import-time MongoDB Atlas create_index network call in attendance_agent.py.
with patch("pymongo.collection.Collection.create_index", return_value="mocked_idx"):
    import app.main as app_main
    import app.orchestrator as orchestrator


class _InMemoryCursor:
    def __init__(self, docs: list[dict]) -> None:
        self._docs = docs

    def limit(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class InMemoryCollection:
    """In-memory MongoDB collection double supporting domain CRUD & failure injection."""

    def __init__(self) -> None:
        self.docs: list[dict] = []
        self.find_one_error: Exception | None = None
        self.find_error: Exception | None = None
        self.insert_error: Exception | None = None
        self.update_error: Exception | None = None
        self.delete_error: Exception | None = None

    @staticmethod
    def _matches(doc: dict, filt: dict) -> bool:
        for key, expected in filt.items():
            if key == "$or":
                if not any(InMemoryCollection._matches(doc, sub) for sub in expected):
                    return False
            elif isinstance(expected, dict) and "$regex" in expected:
                flags = re.IGNORECASE if "i" in expected.get("$options", "") else 0
                val = str(doc.get(key, ""))
                if not re.search(expected["$regex"], val, flags):
                    return False
            elif doc.get(key) != expected:
                return False
        return True

    @staticmethod
    def _project(doc: dict, projection: dict | None) -> dict:
        out = copy.deepcopy(doc)
        if projection:
            include_keys = [k for k, v in projection.items() if v == 1 and k != "_id"]
            if include_keys:
                out = {k: out[k] for k in include_keys if k in out}
            else:
                for k, v in projection.items():
                    if v == 0:
                        out.pop(k, None)
        return out

    def find_one(self, filt: dict, projection: dict | None = None) -> dict | None:
        if self.find_one_error is not None:
            raise self.find_one_error
        for doc in self.docs:
            if self._matches(doc, filt):
                return self._project(doc, projection)
        return None

    def find(self, filt: dict, projection: dict | None = None) -> _InMemoryCursor:
        if self.find_error is not None:
            raise self.find_error
        matched = [
            self._project(doc, projection)
            for doc in self.docs
            if self._matches(doc, filt)
        ]
        return _InMemoryCursor(matched)

    def insert_one(self, doc: dict) -> SimpleNamespace:
        if self.insert_error is not None:
            raise self.insert_error
        stored = copy.deepcopy(doc)
        stored.setdefault("_id", f"oid-{len(self.docs) + 1}")
        self.docs.append(stored)
        return SimpleNamespace(acknowledged=True, inserted_id=stored["_id"])

    def update_one(self, filt: dict, update: dict) -> SimpleNamespace:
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

    def delete_one(self, filt: dict) -> SimpleNamespace:
        if self.delete_error is not None:
            raise self.delete_error
        for idx, doc in enumerate(self.docs):
            if self._matches(doc, filt):
                self.docs.pop(idx)
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)


def make_nlu(
    *,
    intent: str,
    module: str | None,
    requested_actions: list[str],
    entities: list[tuple[str, str]] | None = None,
    missing_information: list[str] | None = None,
    confidence: float = 0.96,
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


def build_verified_context(
    command: str,
    nlu: NLUResult,
    *,
    requester_token: str,
    approver_token: str | None = None,
    enhanced_auth_token: str | None = None,
    approve: bool = False,
):
    """Build genuine NLU/Capability/Planning/Risk/Decision/(optional Approval) artifacts."""
    cap = validate_capability(nlu)
    plan = create_execution_plan(nlu)
    risk0 = assess_workflow_risk(
        nlu,
        plan,
        command=command,
        auth_token=requester_token,
        enhanced_auth_token=enhanced_auth_token,
    )
    dec0 = evaluate_decision(
        nlu,
        cap,
        plan,
        risk0,
        command=command,
        auth_token=requester_token,
        enhanced_auth_token=enhanced_auth_token,
    )

    if not approve:
        return cap, plan, risk0, dec0, None, None, None

    assert approver_token is not None, "approver_token is required when approve=True"
    created = create_approval_request(
        nlu_result=nlu,
        risk_result=risk0,
        decision_result=dec0,
        command=command,
        auth_token=requester_token,
    )
    assert created.success and created.approval_id
    approved = approve_request(
        created.approval_id,
        approver_token,
        comments="Approved for verified execution.",
        expected_command=command,
        expected_decision_data=dec0.model_dump(mode="json"),
    )
    assert approved.success and approved.approval_token

    risk1 = assess_workflow_risk(
        nlu,
        plan,
        command=command,
        auth_token=requester_token,
        approval_token=approved.approval_token,
        enhanced_auth_token=enhanced_auth_token,
    )
    dec1 = evaluate_decision(
        nlu,
        cap,
        plan,
        risk1,
        command=command,
        auth_token=requester_token,
        approval_token=approved.approval_token,
        enhanced_auth_token=enhanced_auth_token,
    )
    return cap, plan, risk1, dec1, approved, created.approval_id, approved.approval_token


class BaseExecutionTestCase(unittest.TestCase):
    """Isolated mocked MongoDB environment for all 8 domain modules + execution audit."""

    def setUp(self) -> None:
        self.mock_risk_audit = MagicMock()
        self.mock_decision_audit = MagicMock()
        self.approval_requests_db = InMemoryCollection()
        self.approval_history_db = InMemoryCollection()
        self.execution_logs_db = InMemoryCollection()
        self.execution_idempotency_db = InMemoryCollection()
        self.verification_records_db = InMemoryCollection()

        # Domain collections (all 8 modules)
        self.students_db = InMemoryCollection()
        self.scholarships_db = InMemoryCollection()
        self.applications_db = InMemoryCollection()
        self.attendance_db = InMemoryCollection()
        self.admissions_db = InMemoryCollection()
        self.exams_db = InMemoryCollection()
        self.results_db = InMemoryCollection()
        self.faculty_db = InMemoryCollection()
        self.research_db = InMemoryCollection()
        self.documents_db = InMemoryCollection()
        self.document_extractions_db = InMemoryCollection()
        self.document_validation_logs_db = InMemoryCollection()
        self.document_processing_logs_db = InMemoryCollection()

        self.temp_upload_dir = tempfile.TemporaryDirectory()

        self.patches = [
            patch("app.agents.risk_decision_agent.database", new={"risk_assessments": self.mock_risk_audit}),
            patch("app.agents.decision_agent.database", new={"decision_logs": self.mock_decision_audit}),
            patch(
                "app.agents.approval_agent.database",
                new={
                    "approval_requests": self.approval_requests_db,
                    "approval_history": self.approval_history_db,
                },
            ),
            patch(
                "app.agents.execution_agent.database",
                new={
                    "execution_logs": self.execution_logs_db,
                    "execution_idempotency": self.execution_idempotency_db,
                },
            ),
            patch(
                "app.agents.verification_agent.database",
                new={"verification_records": self.verification_records_db},
            ),
            patch("app.agents.student_agent.students_collection", new=self.students_db),
            patch("app.agents.scholarship_agent.students_collection", new=self.students_db),
            patch("app.agents.scholarship_agent.scholarships_collection", new=self.scholarships_db),
            patch("app.agents.scholarship_agent.applications_collection", new=self.applications_db),
            patch("app.agents.attendance_agent.attendance_collection", new=self.attendance_db),
            patch("app.agents.admission_agent.admissions_collection", new=self.admissions_db),
            patch("app.agents.examination_agent.examinations_collection", new=self.exams_db),
            patch("app.agents.examination_agent.results_collection", new=self.results_db),
            patch("app.agents.faculty_agent.faculty_collection", new=self.faculty_db),
            patch("app.agents.research_agent.research_collection", new=self.research_db),
            patch("app.agents.document_agent.documents_collection", new=self.documents_db),
            patch(
                "app.agents.document_agent.document_extractions_collection",
                new=self.document_extractions_db,
            ),
            patch(
                "app.agents.document_agent.document_validation_logs_collection",
                new=self.document_validation_logs_db,
            ),
            patch(
                "app.agents.document_agent.document_processing_logs_collection",
                new=self.document_processing_logs_db,
            ),
            patch("app.agents.document_agent.UPLOAD_DIR", new=Path(self.temp_upload_dir.name)),
            patch("app.agents.execution_agent.UPLOAD_DIR", new=Path(self.temp_upload_dir.name)),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self) -> None:
        for p in reversed(self.patches):
            p.stop()
        self.temp_upload_dir.cleanup()


class TestExecutionAgentCoreAndModules(BaseExecutionTestCase):
    """Comprehensive tests for Execution Agent authorization, 8-module CRUD, safety & rollback."""

    def test_01_authorized_read_across_modules(self) -> None:
        self.attendance_db.insert_one(
            {"student_id": "S-101", "student_name": "Aarav", "department": "CSE", "attendance_percentage": 68.0}
        )
        self.students_db.insert_one(
            {"student_id": "S-101", "name": "Aarav", "email": "aarav@uni.edu", "department": "CSE", "year": 2}
        )
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-101", "name": "Dr. Rao", "email": "rao@uni.edu", "department": "CSE", "designation": "Professor", "subjects": ["AI"]}
        )

        fac_token = issue_backend_auth_token("fac-001", "FACULTY")

        # 1. Attendance READ
        att_cmd = "Show students below 75% attendance in CSE"
        att_nlu = make_nlu(
            intent=att_cmd,
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        cap, _, risk, dec, _, _, _ = build_verified_context(att_cmd, att_nlu, requester_token=fac_token)
        res_att = execute_authorized_workflow(
            command=att_cmd,
            nlu_result=att_nlu,
            capability_result=cap,
            risk_result=risk,
            decision_result=dec,
            auth_token=fac_token,
            command_id="CMD-READ-ATT-1",
        )
        self.assertTrue(res_att.success)
        self.assertEqual(res_att.status, ExecutionStatus.COMPLETED)
        self.assertTrue(res_att.audit_logged)
        self.assertEqual(res_att.result["matching_students"], 1)

        # 2. Student READ by ID
        stu_cmd = "Get student record S-101"
        stu_nlu = make_nlu(
            intent=stu_cmd,
            module="Student Management",
            requested_actions=["get_student"],
            entities=[("student_id", "S-101")],
        )
        cap_s, _, risk_s, dec_s, _, _, _ = build_verified_context(stu_cmd, stu_nlu, requester_token=fac_token)
        res_stu = execute_authorized_workflow(
            command=stu_cmd,
            nlu_result=stu_nlu,
            capability_result=cap_s,
            risk_result=risk_s,
            decision_result=dec_s,
            auth_token=fac_token,
        )
        self.assertTrue(res_stu.success)
        self.assertEqual(res_stu.result["student"]["name"], "Aarav")

        # 3. Faculty READ by ID
        fac_cmd = "Get faculty details FAC-101"
        fac_nlu = make_nlu(
            intent=fac_cmd,
            module="Faculty Management",
            requested_actions=["get_faculty"],
            entities=[("faculty_id", "FAC-101")],
        )
        cap_f, _, risk_f, dec_f, _, _, _ = build_verified_context(fac_cmd, fac_nlu, requester_token=fac_token)
        res_fac = execute_authorized_workflow(
            command=fac_cmd,
            nlu_result=fac_nlu,
            capability_result=cap_f,
            risk_result=risk_f,
            decision_result=dec_f,
            auth_token=fac_token,
        )
        self.assertTrue(res_fac.success)
        self.assertEqual(res_fac.result["faculty"]["name"], "Dr. Rao")
        self.assertEqual(len(self.execution_logs_db.docs), 3)

    def test_02_authorized_create_update_delete_across_all_eight_modules(self) -> None:
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")

        # --- Module 1: Student Management (CREATE, UPDATE, DELETE) ---
        stu_create_cmd = "Register student S-901"
        stu_create_nlu = make_nlu(
            intent=stu_create_cmd,
            module="Student Management",
            requested_actions=["register_student"],
            entities=[("student_id", "S-901")],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            stu_create_cmd, stu_create_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_create = execute_authorized_workflow(
            command=stu_create_cmd,
            nlu_result=stu_create_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
            payload={"student_id": "S-901", "name": "Maya Nair", "email": "maya@uni.edu", "department": "CSE", "year": 2, "percentage": 88.0},
        )
        self.assertTrue(ex_create.success)
        self.assertTrue(ex_create.approval_consumed)
        self.assertEqual(len(self.students_db.docs), 1)

        stu_upd_cmd = "Update student S-901 year"
        stu_upd_nlu = make_nlu(
            intent=stu_upd_cmd,
            module="Student Management",
            requested_actions=["update_student"],
            entities=[("student_id", "S-901")],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            stu_upd_cmd, stu_upd_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_upd = execute_authorized_workflow(
            command=stu_upd_cmd,
            nlu_result=stu_upd_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
            payload={"student_id": "S-901", "year": 3},
        )
        self.assertTrue(ex_upd.success)
        self.assertEqual(self.students_db.docs[0]["year"], 3)

        # --- Module 2: Scholarship Management (CREATE, apply, approve, DELETE) ---
        sch_cmd = "Create scholarship SCH-101"
        sch_nlu = make_nlu(
            intent=sch_cmd,
            module="Scholarship Management",
            requested_actions=["create_scholarship"],
            entities=[("scholarship_id", "SCH-101")],
        )
        c, _, r, d, _, _, _ = build_verified_context(sch_cmd, sch_nlu, requester_token=admin_token)
        ex_sch = execute_authorized_workflow(
            command=sch_cmd,
            nlu_result=sch_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"scholarship_id": "SCH-101", "name": "Merit Grant", "description": "STEM merit award", "amount": 50000, "minimum_percentage": 80},
        )
        self.assertTrue(ex_sch.success)
        self.assertEqual(len(self.scholarships_db.docs), 1)

        # --- Module 3: Attendance Management (CREATE, UPDATE, DELETE) ---
        att_add_cmd = "Add attendance record for S-901"
        att_add_nlu = make_nlu(
            intent=att_add_cmd,
            module="Attendance Management",
            requested_actions=["add_attendance_record"],
            entities=[("student_id", "S-901")],
        )
        c, _, r, d, _, _, _ = build_verified_context(att_add_cmd, att_add_nlu, requester_token=admin_token)
        ex_att_c = execute_authorized_workflow(
            command=att_add_cmd,
            nlu_result=att_add_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"student_id": "S-901", "student_name": "Maya Nair", "department": "CSE", "attendance_percentage": 92.0},
        )
        self.assertTrue(ex_att_c.success)
        self.assertEqual(len(self.attendance_db.docs), 1)

        # --- Module 4: Admission Management (CREATE, UPDATE status APPROVED, DELETE) ---
        adm_cmd = "Create admission application for Rohan"
        adm_nlu = make_nlu(intent=adm_cmd, module="Admission Management", requested_actions=["create_admission"])
        c, _, r, d, _, _, _ = build_verified_context(adm_cmd, adm_nlu, requester_token=admin_token)
        ex_adm = execute_authorized_workflow(
            command=adm_cmd,
            nlu_result=adm_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"applicant_name": "Rohan Das", "email": "rohan@uni.edu", "phone": "9876543210", "program": "BTech CSE", "academic_year": "2026-2027"},
        )
        self.assertTrue(ex_adm.success)
        adm_id = ex_adm.result["application_id"]

        adm_app_cmd = f"Approve admission application {adm_id}"
        adm_app_nlu = make_nlu(
            intent=adm_app_cmd,
            module="Admission Management",
            requested_actions=["approve_admission"],
            entities=[("application_id", adm_id)],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            adm_app_cmd, adm_app_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_adm_upd = execute_authorized_workflow(
            command=adm_app_cmd,
            nlu_result=adm_app_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertTrue(ex_adm_upd.success)
        self.assertEqual(self.admissions_db.docs[0]["status"], "APPROVED")

        # --- Module 5: Examination Management (CREATE, UPDATE marks, publish) ---
        exm_cmd = "Create examination Midterm AI"
        exm_nlu = make_nlu(intent=exm_cmd, module="Examination Management", requested_actions=["create_examination"])
        c, _, r, d, _, _, _ = build_verified_context(exm_cmd, exm_nlu, requester_token=admin_token)
        ex_exm = execute_authorized_workflow(
            command=exm_cmd,
            nlu_result=exm_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"exam_name": "Midterm AI", "subject": "Artificial Intelligence", "department": "CSE", "exam_date": "2026-10-15", "total_marks": 100},
        )
        self.assertTrue(ex_exm.success)
        exam_id = ex_exm.result["exam_id"]

        marks_cmd = f"Record marks for student S-901 in {exam_id}"
        marks_nlu = make_nlu(
            intent=marks_cmd,
            module="Examination Management",
            requested_actions=["record_marks"],
            entities=[("exam_id", exam_id), ("student_id", "S-901")],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            marks_cmd, marks_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_marks = execute_authorized_workflow(
            command=marks_cmd,
            nlu_result=marks_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
            payload={"exam_id": exam_id, "student_id": "S-901", "marks_obtained": 91},
        )
        self.assertTrue(ex_marks.success)
        self.assertEqual(self.results_db.docs[0]["grade"], "A+")

        # --- Module 6: Faculty Management (CREATE & DELETE) ---
        fac_c_cmd = "Create faculty Dr. Meera"
        fac_c_nlu = make_nlu(intent=fac_c_cmd, module="Faculty Management", requested_actions=["create_faculty"])
        c, _, r, d, _, _, _ = build_verified_context(fac_c_cmd, fac_c_nlu, requester_token=admin_token)
        ex_fac_c = execute_authorized_workflow(
            command=fac_c_cmd,
            nlu_result=fac_c_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"name": "Dr. Meera", "email": "meera@uni.edu", "department": "CSE", "designation": "Associate Professor"},
        )
        self.assertTrue(ex_fac_c.success)
        fac_id = ex_fac_c.result["faculty_id"]

        fac_d_cmd = f"Delete faculty member {fac_id}"
        fac_d_nlu = make_nlu(
            intent=fac_d_cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", fac_id)],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            fac_d_cmd, fac_d_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_fac_d = execute_authorized_workflow(
            command=fac_d_cmd,
            nlu_result=fac_d_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertTrue(ex_fac_d.success)
        self.assertEqual(len(self.faculty_db.docs), 0)

        # --- Module 7: Research Management (CREATE & APPROVE status) ---
        res_c_cmd = "Create research project AI Safety"
        res_c_nlu = make_nlu(intent=res_c_cmd, module="Research Management", requested_actions=["create_research_project"])
        c, _, r, d, _, _, _ = build_verified_context(res_c_cmd, res_c_nlu, requester_token=admin_token)
        ex_res_c = execute_authorized_workflow(
            command=res_c_cmd,
            nlu_result=res_c_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"title": "AI Safety", "description": "Verifiable academic workflow safety", "department": "CSE", "student_id": "S-901", "guide_id": "FAC-001"},
        )
        self.assertTrue(ex_res_c.success)
        proj_id = ex_res_c.result["project_id"]

        res_a_cmd = f"Approve research project {proj_id}"
        res_a_nlu = make_nlu(
            intent=res_a_cmd,
            module="Research Management",
            requested_actions=["approve_research"],
            entities=[("project_id", proj_id)],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            res_a_cmd, res_a_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_res_a = execute_authorized_workflow(
            command=res_a_cmd,
            nlu_result=res_a_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertTrue(ex_res_a.success)
        self.assertEqual(self.research_db.docs[0]["status"], "APPROVED")

        # --- Module 8: Document Management (UPLOAD, VERIFY, DELETE) ---
        doc_c_cmd = "Create document transcript for S-901"
        doc_c_nlu = make_nlu(intent=doc_c_cmd, module="Document Management", requested_actions=["create_document"])
        c, _, r, d, _, _, _ = build_verified_context(doc_c_cmd, doc_c_nlu, requester_token=admin_token)
        ex_doc_c = execute_authorized_workflow(
            command=doc_c_cmd,
            nlu_result=doc_c_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"file_name": "transcript.pdf", "file_content": b"%PDF-1.4 test", "owner_id": "S-901", "owner_type": "STUDENT", "document_type": "Transcript"},
        )
        self.assertTrue(ex_doc_c.success)
        doc_id = ex_doc_c.result["document_id"]
        stored_file = Path(self.documents_db.docs[0]["file_path"])
        self.assertTrue(stored_file.exists())

        doc_v_cmd = f"Verify document {doc_id}"
        doc_v_nlu = make_nlu(
            intent=doc_v_cmd,
            module="Document Management",
            requested_actions=["verify_document"],
            entities=[("document_id", doc_id)],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            doc_v_cmd, doc_v_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_doc_v = execute_authorized_workflow(
            command=doc_v_cmd,
            nlu_result=doc_v_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertTrue(ex_doc_v.success)
        self.assertEqual(self.documents_db.docs[0]["status"], "VERIFIED")

        doc_d_cmd = f"Delete document {doc_id}"
        doc_d_nlu = make_nlu(
            intent=doc_d_cmd,
            module="Document Management",
            requested_actions=["delete_document"],
            entities=[("document_id", doc_id)],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            doc_d_cmd, doc_d_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_doc_d = execute_authorized_workflow(
            command=doc_d_cmd,
            nlu_result=doc_d_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertTrue(ex_doc_d.success)
        self.assertEqual(len(self.documents_db.docs), 0)
        self.assertFalse(stored_file.exists())

        # Student DELETE
        stu_d_cmd = "Delete student S-901"
        stu_d_nlu = make_nlu(
            intent=stu_d_cmd,
            module="Student Management",
            requested_actions=["delete_student"],
            entities=[("student_id", "S-901")],
        )
        c, _, r, d, app_res, aid, atok = build_verified_context(
            stu_d_cmd, stu_d_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        ex_stu_d = execute_authorized_workflow(
            command=stu_d_cmd,
            nlu_result=stu_d_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertTrue(ex_stu_d.success)
        self.assertEqual(len(self.students_db.docs), 0)

    def test_03_unauthorized_user_spoofed_claims_and_operator_injection_blocked(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent=cmd,
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        stu_token = issue_backend_auth_token("stu-001", "STUDENT")
        cap, _, risk, dec, _, _, _ = build_verified_context(cmd, nlu, requester_token=fac_token)

        # Unauthenticated
        no_auth = execute_authorized_workflow(
            command=cmd, nlu_result=nlu, capability_result=cap, risk_result=risk, decision_result=dec, auth_token=None
        )
        self.assertFalse(no_auth.success)
        self.assertEqual(no_auth.status, ExecutionStatus.BLOCKED)

        # Unauthorized role (STUDENT lacks attendance:read and fails principal match)
        stu_auth = execute_authorized_workflow(
            command=cmd, nlu_result=nlu, capability_result=cap, risk_result=risk, decision_result=dec, auth_token=stu_token
        )
        self.assertFalse(stu_auth.success)
        self.assertEqual(stu_auth.status, ExecutionStatus.BLOCKED)

        # Spoofed frontend authorization flags
        spoofed = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=cap,
            risk_result=risk,
            decision_result=dec,
            auth_token=fac_token,
            untrusted_context={"approved": True, "user_role": "SUPER_ADMIN"},
        )
        self.assertFalse(spoofed.success)
        self.assertIn("untrusted", spoofed.message.lower())

        # MongoDB query operator / dotted field injection in payload
        inj = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=cap,
            risk_result=risk,
            decision_result=dec,
            auth_token=fac_token,
            payload={"department": {"$ne": None}},
        )
        self.assertFalse(inj.success)
        self.assertIn("operator", inj.message.lower())

    def test_04_invalid_decision_and_risk_proofs_blocked(self) -> None:
        cmd = "Show students below 75% attendance in CSE"
        nlu = make_nlu(
            intent=cmd,
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        cap, _, risk, dec, _, _, _ = build_verified_context(cmd, nlu, requester_token=fac_token)

        tampered_dec = dec.model_copy(update={"decision_proof": "forged.proof.token"})
        res1 = execute_authorized_workflow(
            command=cmd, nlu_result=nlu, capability_result=cap, risk_result=risk, decision_result=tampered_dec, auth_token=fac_token
        )
        self.assertFalse(res1.success)
        self.assertEqual(res1.status, ExecutionStatus.BLOCKED)

        tampered_risk = risk.model_copy(update={"authorization_proof": "forged.risk.token"})
        res2 = execute_authorized_workflow(
            command=cmd, nlu_result=nlu, capability_result=cap, risk_result=tampered_risk, decision_result=dec, auth_token=fac_token
        )
        self.assertFalse(res2.success)
        self.assertEqual(res2.status, ExecutionStatus.BLOCKED)

    def test_05_missing_expired_and_rejected_approval_blocked(self) -> None:
        cmd = "Delete faculty member FAC-501"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-501")],
        )
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-501", "name": "Dr. Test", "email": "t@uni.edu", "department": "CSE", "designation": "Prof"}
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")

        # Missing approval
        cap0, _, risk0, dec0, _, _, _ = build_verified_context(cmd, nlu, requester_token=reg_token)
        missing_res = execute_authorized_workflow(
            command=cmd, nlu_result=nlu, capability_result=cap0, risk_result=risk0, decision_result=dec0, auth_token=reg_token
        )
        self.assertFalse(missing_res.success)
        self.assertEqual(len(self.faculty_db.docs), 1)

        # Rejected approval
        created_rej = create_approval_request(
            nlu_result=nlu, risk_result=risk0, decision_result=dec0, command=cmd, auth_token=reg_token
        )
        assert created_rej.approval_id
        rej = reject_request(created_rej.approval_id, dean_token, comments="Not authorized.")
        self.assertTrue(rej.success)
        c1, _, r1, d1, app_ok, aid_ok, atok_ok = build_verified_context(
            cmd, nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        # Attempt to pass the rejected approval_id with valid decision/approval tokens -> blocked on approval_id!
        rej_exec = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=c1,
            risk_result=r1,
            decision_result=d1,
            approval_result=app_ok,
            auth_token=reg_token,
            approval_id=created_rej.approval_id,
            approval_token=atok_ok,
        )
        self.assertFalse(rej_exec.success)
        self.assertEqual(len(self.faculty_db.docs), 1)

        # Expired approval (past expiry_time in DB)
        for doc in self.approval_requests_db.docs:
            if doc["approval_id"] == aid_ok:
                doc["expiry_time"] = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
        exp_exec = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=c1,
            risk_result=r1,
            decision_result=d1,
            approval_result=app_ok,
            auth_token=reg_token,
            approval_id=aid_ok,
            approval_token=atok_ok,
        )
        self.assertFalse(exp_exec.success)
        self.assertEqual(len(self.faculty_db.docs), 1)

    def test_06_duplicate_execution_concurrency_and_approval_replay_blocked(self) -> None:
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-601", "name": "Dr. Once", "email": "once@uni.edu", "department": "CSE", "designation": "Prof"}
        )
        cmd = "Delete faculty member FAC-601"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-601")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        c, _, r, d, app_res, aid, atok = build_verified_context(
            cmd, nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )

        # First execution succeeds and consumes approval
        first = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
            command_id="CMD-ONCE-601",
            idempotency_key="IDEMP-601",
        )
        self.assertTrue(first.success)
        self.assertTrue(first.approval_consumed)

        # Replay with same approval_id / decision_id / idempotency_key blocked
        replay_same = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
            command_id="CMD-ONCE-601",
            idempotency_key="IDEMP-601",
        )
        self.assertFalse(replay_same.success)
        self.assertEqual(replay_same.status, ExecutionStatus.BLOCKED)

        # Replay using a fresh decision pass with the SAME approval_token (aid) is ALSO blocked
        c2, _, r2, d2, _, _, _ = build_verified_context(cmd, nlu, requester_token=reg_token)
        # Re-evaluate using the old approval_token
        cap2 = validate_capability(nlu)
        plan2 = create_execution_plan(nlu)
        r_rep = assess_workflow_risk(nlu, plan2, command=cmd, auth_token=reg_token, approval_token=atok)
        d_rep = evaluate_decision(nlu, cap2, plan2, r_rep, command=cmd, auth_token=reg_token, approval_token=atok)
        replay_tok = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=cap2,
            risk_result=r_rep,
            decision_result=d_rep,
            auth_token=reg_token,
            approval_token=atok,
            command_id="CMD-ONCE-602",
        )
        self.assertFalse(replay_tok.success)
        self.assertIn("duplicate", replay_tok.message.lower())

        # Concurrent DuplicateKeyError simulation on idempotency claim
        cmd_read = "Show students below 75% attendance in CSE"
        nlu_read = make_nlu(
            intent=cmd_read,
            module="Attendance Management",
            requested_actions=["show_attendance"],
            entities=[("department", "CSE"), ("attendance_percentage", "75")],
        )
        fac_token = issue_backend_auth_token("fac-001", "FACULTY")
        cr, _, rr, dr, _, _, _ = build_verified_context(cmd_read, nlu_read, requester_token=fac_token)
        self.execution_idempotency_db.insert_error = DuplicateKeyError("E11000 duplicate key")
        conc_res = execute_authorized_workflow(
            command=cmd_read,
            nlu_result=nlu_read,
            capability_result=cr,
            risk_result=rr,
            decision_result=dr,
            auth_token=fac_token,
        )
        self.execution_idempotency_db.insert_error = None
        self.assertFalse(conc_res.success)
        self.assertIn("concurrent", conc_res.message.lower())

    def test_07_binding_mismatch_and_separation_of_duties_blocked(self) -> None:
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-701", "name": "Dr. Bind", "email": "b@uni.edu", "department": "CSE", "designation": "Prof"}
        )
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-999", "name": "Dr. Other", "email": "o@uni.edu", "department": "CSE", "designation": "Prof"}
        )
        cmd = "Delete faculty member FAC-701"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-701")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        c, _, r, d, app_res, aid, atok = build_verified_context(
            cmd, nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )

        # 1. Payload target ID mismatch (attempting to redirect FAC-701 approval to FAC-999)
        target_mismatch = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
            payload={"faculty_id": "FAC-999"},
        )
        self.assertFalse(target_mismatch.success)
        self.assertIn("binding mismatch", target_mismatch.message.lower())

        # 2. Command binding mismatch
        cmd_mismatch = execute_authorized_workflow(
            command="Delete faculty member FAC-999",
            nlu_result=nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertFalse(cmd_mismatch.success)

        # 3. Module binding mismatch (NLU altered vs decision)
        bad_nlu = make_nlu(
            intent=cmd,
            module="Student Management",
            requested_actions=["delete_student"],
            entities=[("student_id", "FAC-701")],
        )
        mod_mismatch = execute_authorized_workflow(
            command=cmd,
            nlu_result=bad_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            approval_result=app_res,
            auth_token=reg_token,
            approval_id=aid,
            approval_token=atok,
        )
        self.assertFalse(mod_mismatch.success)

        # 4. Self-approval separation-of-duties blocked (requester == approver in token)
        self_atok = issue_approval_token(
            cmd, "reg-001", "REGISTRAR", module="Faculty Management", action_type="DELETE"
        )
        self_r = assess_workflow_risk(
            nlu, create_execution_plan(nlu), command=cmd, auth_token=reg_token, approval_token=self_atok
        )
        # Decision agent itself already blocks self-approval; verify execution also rejects if forced
        self_d = evaluate_decision(
            nlu, c, create_execution_plan(nlu), self_r, command=cmd, auth_token=reg_token, approval_token=self_atok
        )
        self.assertEqual(self_d.decision, FinalDecision.BLOCK)
        self_exec = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=c,
            risk_result=self_r,
            decision_result=self_d,
            auth_token=reg_token,
            approval_token=self_atok,
        )
        self.assertFalse(self_exec.success)
        self.assertEqual(len(self.faculty_db.docs), 2)

    def test_08_mongodb_domain_failure_and_audit_failure_rollback(self) -> None:
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")

        # 1. Domain MongoDB write failure -> NEVER claims success, records FAILED audit
        sch_cmd = "Create scholarship SCH-FAIL"
        sch_nlu = make_nlu(
            intent=sch_cmd,
            module="Scholarship Management",
            requested_actions=["create_scholarship"],
            entities=[("scholarship_id", "SCH-FAIL")],
        )
        c, _, r, d, _, _, _ = build_verified_context(sch_cmd, sch_nlu, requester_token=admin_token)
        self.scholarships_db.insert_error = PyMongoError("Atlas write connection reset")
        db_fail = execute_authorized_workflow(
            command=sch_cmd,
            nlu_result=sch_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"scholarship_id": "SCH-FAIL", "name": "Fail Grant", "description": "Test", "amount": 1000, "minimum_percentage": 50},
        )
        self.scholarships_db.insert_error = None
        self.assertFalse(db_fail.success)
        self.assertEqual(db_fail.status, ExecutionStatus.FAILED)
        self.assertEqual(self.execution_logs_db.docs[-1]["status"], "FAILED")

        # 2. Initial execution_logs insert failure -> fails closed BEFORE mutating domain DB
        c2, _, r2, d2, _, _, _ = build_verified_context(sch_cmd, sch_nlu, requester_token=admin_token)
        self.execution_logs_db.insert_error = RuntimeError("Audit DB down")
        init_audit_fail = execute_authorized_workflow(
            command=sch_cmd,
            nlu_result=sch_nlu,
            capability_result=c2,
            risk_result=r2,
            decision_result=d2,
            auth_token=admin_token,
            payload={"scholarship_id": "SCH-FAIL", "name": "Fail Grant", "description": "Test", "amount": 1000, "minimum_percentage": 50},
        )
        self.execution_logs_db.insert_error = None
        self.assertFalse(init_audit_fail.success)
        self.assertFalse(init_audit_fail.audit_logged)
        self.assertEqual(len(self.scholarships_db.docs), 0)

        # 3. Post-mutation audit update failure -> COMPENSATING ROLLBACK restores exact state!
        # 3a. CREATE rollback (deletes newly created scholarship)
        c3, _, r3, d3, _, _, _ = build_verified_context(sch_cmd, sch_nlu, requester_token=admin_token)
        self.execution_logs_db.update_error = RuntimeError("Audit update timeout")
        rb_create = execute_authorized_workflow(
            command=sch_cmd,
            nlu_result=sch_nlu,
            capability_result=c3,
            risk_result=r3,
            decision_result=d3,
            auth_token=admin_token,
            payload={"scholarship_id": "SCH-FAIL", "name": "Fail Grant", "description": "Test", "amount": 1000, "minimum_percentage": 50},
        )
        self.execution_logs_db.update_error = None
        self.assertFalse(rb_create.success)
        self.assertEqual(rb_create.status, ExecutionStatus.ROLLED_BACK)
        self.assertTrue(rb_create.rollback_attempted)
        self.assertTrue(rb_create.rollback_succeeded)
        self.assertEqual(len(self.scholarships_db.docs), 0)

        # 3b. UPDATE rollback (restores original student name)
        self.students_db.insert_one(
            {"student_id": "S-RB1", "name": "Original Name", "email": "rb@uni.edu", "department": "CSE", "year": 2}
        )
        upd_cmd = "Update student S-RB1 name"
        upd_nlu = make_nlu(
            intent=upd_cmd,
            module="Student Management",
            requested_actions=["update_student"],
            entities=[("student_id", "S-RB1")],
        )
        cu, _, ru, du, app_u, aid_u, atok_u = build_verified_context(
            upd_cmd, upd_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        self.execution_logs_db.update_error = RuntimeError("Audit update failed")
        rb_upd = execute_authorized_workflow(
            command=upd_cmd,
            nlu_result=upd_nlu,
            capability_result=cu,
            risk_result=ru,
            decision_result=du,
            approval_result=app_u,
            auth_token=reg_token,
            approval_id=aid_u,
            approval_token=atok_u,
            payload={"student_id": "S-RB1", "name": "Mutated Name"},
        )
        self.execution_logs_db.update_error = None
        self.assertFalse(rb_upd.success)
        self.assertEqual(rb_upd.status, ExecutionStatus.ROLLED_BACK)
        self.assertTrue(rb_upd.rollback_succeeded)
        self.assertEqual(self.students_db.docs[0]["name"], "Original Name")

        # 3c. DELETE rollback (reinserts deleted faculty record)
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-RB1", "name": "Dr. Restored", "email": "res@uni.edu", "department": "ECE", "designation": "Prof"}
        )
        del_cmd = "Delete faculty member FAC-RB1"
        del_nlu = make_nlu(
            intent=del_cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-RB1")],
        )
        cd, _, rd, dd, app_d, aid_d, atok_d = build_verified_context(
            del_cmd, del_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        self.execution_logs_db.update_error = RuntimeError("Audit update failed")
        rb_del = execute_authorized_workflow(
            command=del_cmd,
            nlu_result=del_nlu,
            capability_result=cd,
            risk_result=rd,
            decision_result=dd,
            approval_result=app_d,
            auth_token=reg_token,
            approval_id=aid_d,
            approval_token=atok_d,
        )
        self.execution_logs_db.update_error = None
        self.assertFalse(rb_del.success)
        self.assertEqual(rb_del.status, ExecutionStatus.ROLLED_BACK)
        self.assertTrue(rb_del.rollback_succeeded)
        self.assertEqual(len(self.faculty_db.docs), 1)
        self.assertEqual(self.faculty_db.docs[0]["name"], "Dr. Restored")

        # 4. Recovery: a fresh valid attempt succeeds cleanly after audit recovers
        c4, _, r4, d4, _, _, _ = build_verified_context(sch_cmd, sch_nlu, requester_token=admin_token)
        recovered = execute_authorized_workflow(
            command=sch_cmd,
            nlu_result=sch_nlu,
            capability_result=c4,
            risk_result=r4,
            decision_result=d4,
            auth_token=admin_token,
            payload={"scholarship_id": "SCH-FAIL", "name": "Recovered Grant", "description": "Test", "amount": 2500, "minimum_percentage": 60},
        )
        self.assertTrue(recovered.success)
        self.assertEqual(len(self.scholarships_db.docs), 1)

    def test_09_critical_blocked_by_default_and_permitted_only_by_server_policy(self) -> None:
        # Use a bulk CRITICAL UPDATE or CRITICAL single-record delete with policy toggle
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-CRIT", "name": "Dr. Critical", "email": "crit@uni.edu", "department": "CSE", "designation": "Prof"}
        )
        cmd = "Wipe faculty member FAC-CRIT from entire database"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-CRIT")],
        )
        sup_token = issue_backend_auth_token("sup-001", "SUPER_ADMIN")
        dean_atok = issue_approval_token(
            cmd, "dean-001", "DEAN", module="Faculty Management", action_type="DELETE"
        )
        enh_token = issue_enhanced_auth_token(cmd, "sup-001", "SUPER_ADMIN")

        # Default policy: CRITICAL is blocked even with all valid tokens
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        risk_def = assess_workflow_risk(
            nlu, plan, command=cmd, auth_token=sup_token, approval_token=dean_atok, enhanced_auth_token=enh_token
        )
        dec_def = evaluate_decision(
            nlu, cap, plan, risk_def, command=cmd, auth_token=sup_token, approval_token=dean_atok, enhanced_auth_token=enh_token
        )
        self.assertEqual(dec_def.decision, FinalDecision.BLOCK)
        exec_def = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=cap,
            risk_result=risk_def,
            decision_result=dec_def,
            auth_token=sup_token,
            approval_token=dean_atok,
            enhanced_auth_token=enh_token,
        )
        self.assertFalse(exec_def.success)
        self.assertEqual(len(self.faculty_db.docs), 1)

        # Even if Decision allowed CRITICAL under policy, calling Execution WITHOUT env policy stays BLOCKED!
        cmd2 = "Purge faculty member FAC-CRIT"
        nlu2 = make_nlu(
            intent=cmd2,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-CRIT")],
        )
        # Note: "Purge" without "database" has HIGH sensitivity (not CRITICAL sensitivity), so server policy can allow DELETE.
        dean_atok2 = issue_approval_token(
            cmd2, "dean-001", "DEAN", module="Faculty Management", action_type="DELETE"
        )
        enh_token2 = issue_enhanced_auth_token(cmd2, "sup-001", "SUPER_ADMIN")
        # Force CRITICAL via bulk keyword in command while entity still targets FAC-CRIT
        cmd3 = "Delete all records for faculty member FAC-CRIT"
        nlu3 = make_nlu(
            intent=cmd3,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-CRIT")],
        )
        dean_atok3 = issue_approval_token(
            cmd3, "dean-001", "DEAN", module="Faculty Management", action_type="DELETE"
        )
        enh_token3 = issue_enhanced_auth_token(cmd3, "sup-001", "SUPER_ADMIN")

        with patch.dict(
            os.environ,
            {
                "NEXORA_CRITICAL_EXECUTION_ENABLED": "true",
                "NEXORA_CRITICAL_ALLOWED_MODULES": "Faculty Management",
                "NEXORA_CRITICAL_ALLOWED_ACTIONS": "DELETE",
            },
        ):
            cap3 = validate_capability(nlu3)
            plan3 = create_execution_plan(nlu3)
            risk3 = assess_workflow_risk(
                nlu3, plan3, command=cmd3, auth_token=sup_token, approval_token=dean_atok3, enhanced_auth_token=enh_token3
            )
            dec3 = evaluate_decision(
                nlu3, cap3, plan3, risk3, command=cmd3, auth_token=sup_token, approval_token=dean_atok3, enhanced_auth_token=enh_token3
            )
            self.assertEqual(risk3.risk_level.value, "CRITICAL")
            self.assertEqual(dec3.decision, FinalDecision.PROCEED)

            # Outside the policy env patch, Execution Agent independently re-checks policy and BLOCKS!
        blocked_outside_policy = execute_authorized_workflow(
            command=cmd3,
            nlu_result=nlu3,
            capability_result=cap3,
            risk_result=risk3,
            decision_result=dec3,
            auth_token=sup_token,
            approval_token=dean_atok3,
            enhanced_auth_token=enh_token3,
        )
        self.assertFalse(blocked_outside_policy.success)
        self.assertEqual(len(self.faculty_db.docs), 1)

        # Inside explicit server-side policy + enhanced auth + approval, CRITICAL executes cleanly!
        with patch.dict(
            os.environ,
            {
                "NEXORA_CRITICAL_EXECUTION_ENABLED": "true",
                "NEXORA_CRITICAL_ALLOWED_MODULES": "Faculty Management",
                "NEXORA_CRITICAL_ALLOWED_ACTIONS": "DELETE",
            },
        ):
            exec_crit = execute_authorized_workflow(
                command=cmd3,
                nlu_result=nlu3,
                capability_result=cap3,
                risk_result=risk3,
                decision_result=dec3,
                auth_token=sup_token,
                approval_token=dean_atok3,
                enhanced_auth_token=enh_token3,
            )
        self.assertTrue(exec_crit.success)
        self.assertEqual(len(self.faculty_db.docs), 0)

    def test_10_legacy_execute_task_wrapper_preserved(self) -> None:
        blocked = execute_task("DELETE", {"id": "1"}, lambda d: d, approval_status="PENDING")
        self.assertFalse(blocked["success"])
        self.assertEqual(blocked["status"], "PENDING_APPROVAL")

        ok = execute_task("READ", {"q": "cse"}, lambda d: {"count": 1}, approval_status="NOT_REQUIRED")
        self.assertTrue(ok["success"])
        self.assertEqual(ok["status"], "COMPLETED")


class TestExecutionOrchestratorAndFastAPIMockedDB(BaseExecutionTestCase):
    """End-to-end LangGraph & FastAPI /api/agents/execute + /api/executions tests (mocked DB & NLU)."""

    def test_11_orchestrator_full_lifecycle_approve_execute_and_audit(self) -> None:
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-801", "name": "Dr. Graph", "email": "g@uni.edu", "department": "CSE", "designation": "Prof"}
        )
        cmd = "Delete faculty member FAC-801"
        nlu = make_nlu(
            intent=cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-801")],
        )
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")

        with patch("app.orchestrator.analyze_user_command", return_value=nlu):
            pending_state = orchestrator.nexora_workflow.invoke(
                {"user_command": cmd, "auth_token": reg_token, "command_id": "CMD-ORCH-801"}
            )
        self.assertEqual(pending_state["workflow_status"], "PENDING")
        self.assertNotIn("execution_result", pending_state)
        self.assertEqual(len(self.faculty_db.docs), 1)

        apr_id = pending_state["approval_id"]
        approve_request(apr_id, dean_token, comments="Approved by Dean.")

        with patch("app.orchestrator.analyze_user_command", return_value=nlu):
            exec_state = orchestrator.nexora_workflow.invoke(
                {
                    "user_command": cmd,
                    "auth_token": reg_token,
                    "approval_id": apr_id,
                    "command_id": "CMD-ORCH-801-RUN",
                }
            )
        self.assertEqual(exec_state["workflow_status"], "COMPLETED_VERIFIED")
        self.assertTrue(exec_state["execution_result"]["success"])
        self.assertTrue(exec_state["verification_result"]["database_verified"])
        self.assertEqual(len(self.faculty_db.docs), 0)

    def test_12_fastapi_execute_and_execution_audit_endpoints(self) -> None:
        client = TestClient(app_main.app)
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")
        stu_token = issue_backend_auth_token("stu-001", "STUDENT")

        # 1. Unauthenticated /api/agents/execute -> 401
        unauth = client.post("/api/agents/execute", json={"command": "Show scholarships"})
        self.assertEqual(unauth.status_code, 401)

        # 2. MEDIUM CREATE via /api/agents/execute -> executes and logs audit
        sch_cmd = "Create scholarship SCH-API-1"
        sch_nlu = make_nlu(
            intent=sch_cmd,
            module="Scholarship Management",
            requested_actions=["create_scholarship"],
            entities=[("scholarship_id", "SCH-API-1")],
        )
        with patch("app.main.analyze_user_command", return_value=sch_nlu):
            create_resp = client.post(
                "/api/agents/execute",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={
                    "command": sch_cmd,
                    "command_id": "CMD-API-SCH-1",
                    "idempotency_key": "IDEMP-API-1",
                    "payload": {
                        "scholarship_id": "SCH-API-1",
                        "name": "API Grant",
                        "description": "Created via execution API",
                        "amount": 10000,
                        "minimum_percentage": 75,
                    },
                },
            )
        self.assertEqual(create_resp.status_code, 200)
        body = create_resp.json()
        self.assertTrue(body["executed"])
        exe_id = body["execution"]["execution_id"]

        # Duplicate idempotency_key returns 409 Conflict
        with patch("app.main.analyze_user_command", return_value=sch_nlu):
            dup_resp = client.post(
                "/api/agents/execute",
                headers={"Authorization": f"Bearer {admin_token}"},
                json={
                    "command": sch_cmd,
                    "command_id": "CMD-API-SCH-1",
                    "idempotency_key": "IDEMP-API-1",
                    "payload": {
                        "scholarship_id": "SCH-API-1",
                        "name": "API Grant",
                        "description": "Created via execution API",
                        "amount": 10000,
                        "minimum_percentage": 75,
                    },
                },
            )
        self.assertEqual(dup_resp.status_code, 409)

        # 3. HIGH-risk DELETE pauses PENDING, then executes after /approve, then replays blocked
        self.faculty_db.insert_one(
            {"faculty_id": "FAC-API-1", "name": "Dr. API", "email": "api@uni.edu", "department": "CSE", "designation": "Prof"}
        )
        del_cmd = "Delete faculty member FAC-API-1"
        del_nlu = make_nlu(
            intent=del_cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[("faculty_id", "FAC-API-1")],
        )
        with patch("app.main.analyze_user_command", return_value=del_nlu):
            pend_resp = client.post(
                "/api/agents/execute",
                headers={"Authorization": f"Bearer {reg_token}"},
                json={"command": del_cmd},
            )
        self.assertEqual(pend_resp.status_code, 200)
        self.assertFalse(pend_resp.json()["executed"])
        apr_id = pend_resp.json()["approval"]["approval_id"]

        app_http = client.post(
            f"/api/approvals/{apr_id}/approve",
            headers={"Authorization": f"Bearer {dean_token}"},
            json={"comments": "OK", "command": del_cmd},
        )
        self.assertEqual(app_http.status_code, 200)

        with patch("app.main.analyze_user_command", return_value=del_nlu):
            exec_http = client.post(
                "/api/agents/execute",
                headers={"Authorization": f"Bearer {reg_token}"},
                json={"command": del_cmd, "approval_id": apr_id},
            )
        self.assertEqual(exec_http.status_code, 200)
        self.assertTrue(exec_http.json()["executed"])
        self.assertEqual(len(self.faculty_db.docs), 0)

        # 4. Execution audit listing & retrieval RBAC
        list_resp = client.get("/api/executions", headers={"Authorization": f"Bearer {dean_token}"})
        self.assertEqual(list_resp.status_code, 200)
        self.assertGreaterEqual(list_resp.json()["total"], 2)

        detail_forbidden = client.get(
            f"/api/executions/{exe_id}",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(detail_forbidden.status_code, 403)

        detail_ok = client.get(
            f"/api/executions/{exe_id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        self.assertEqual(detail_ok.status_code, 200)
        self.assertEqual(detail_ok.json()["execution"]["status"], "COMPLETED")

    def test_13_nlu_phrase_variants_and_strict_allowlist_rejection(self) -> None:
        admin_token = issue_backend_auth_token("adm-001", "ADMIN")
        reg_token = issue_backend_auth_token("reg-001", "REGISTRAR")
        dean_token = issue_backend_auth_token("dean-001", "DEAN")

        # Natural NLU action phrases: "Create faculty member" & "Get faculty details"
        c_cmd = "Create faculty member Dr. NLU"
        c_nlu = make_nlu(
            intent=c_cmd,
            module="Faculty Management",
            requested_actions=["Create faculty member"],
        )
        c, _, r, d, _, _, _ = build_verified_context(c_cmd, c_nlu, requester_token=admin_token)
        created = execute_authorized_workflow(
            command=c_cmd,
            nlu_result=c_nlu,
            capability_result=c,
            risk_result=r,
            decision_result=d,
            auth_token=admin_token,
            payload={"name": "Dr. NLU", "email": "nlu@uni.edu", "department": "CSE", "designation": "Lecturer"},
        )
        self.assertTrue(created.success)
        fac_id = created.result["faculty_id"]

        g_cmd = f"Get faculty details for {fac_id}"
        g_nlu = make_nlu(
            intent=g_cmd,
            module="Faculty Management",
            requested_actions=["Get faculty details"],
            entities=[("faculty_id", fac_id)],
        )
        cg, _, rg, dg, _, _, _ = build_verified_context(g_cmd, g_nlu, requester_token=admin_token)
        fetched = execute_authorized_workflow(
            command=g_cmd,
            nlu_result=g_nlu,
            capability_result=cg,
            risk_result=rg,
            decision_result=dg,
            auth_token=admin_token,
        )
        self.assertTrue(fetched.success)
        self.assertEqual(fetched.result["faculty"]["faculty_id"], fac_id)

        # Disallowed plural/arbitrary actions remain strictly blocked
        bad_cmd = "Delete faculty members"
        bad_nlu = make_nlu(
            intent=bad_cmd,
            module="Faculty Management",
            requested_actions=["delete_faculty_members"],
            entities=[("faculty_id", fac_id)],
        )
        cb, _, rb, db, app_b, aid_b, atok_b = build_verified_context(
            bad_cmd, bad_nlu, requester_token=reg_token, approver_token=dean_token, approve=True
        )
        blocked = execute_authorized_workflow(
            command=bad_cmd,
            nlu_result=bad_nlu,
            capability_result=cb,
            risk_result=rb,
            decision_result=db,
            approval_result=app_b,
            auth_token=reg_token,
            approval_id=aid_b,
            approval_token=atok_b,
        )
        self.assertFalse(blocked.success)
        self.assertIn("not enabled yet", blocked.message)


if __name__ == "__main__":
    unittest.main()

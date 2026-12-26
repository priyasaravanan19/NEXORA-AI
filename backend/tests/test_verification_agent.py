from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pymupdf
from fastapi.testclient import TestClient
from PIL import Image

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.agents.approval_agent import approve_request, create_approval_request  # noqa: E402
from app.agents.capability_agent import validate_capability  # noqa: E402
from app.agents.decision_agent import evaluate_decision  # noqa: E402
from app.agents.document_agent import process_document, upload_document  # noqa: E402
from app.agents.execution_agent import ExecutionResult, ExecutionStatus, execute_authorized_workflow  # noqa: E402
from app.agents.nlu_agent import Entity, MessageType, NLUResult  # noqa: E402
from app.agents.planning_agent import create_execution_plan  # noqa: E402
from app.agents.risk_decision_agent import assess_workflow_risk, issue_backend_auth_token  # noqa: E402
from app.agents.verification_agent import (  # noqa: E402
    VerificationStatus,
    get_verification_by_execution_id,
    get_verification_record,
    list_verification_records,
    verify_database_state,
    verify_document_processing,
    verify_execution_audit,
    verify_execution_result,
)

with patch("pymongo.collection.Collection.create_index", return_value="mocked_idx"):
    import app.main as app_main  # noqa: E402
    import app.orchestrator as orchestrator  # noqa: E402


class _InMemoryCursor:
    def __init__(self, docs: list[dict]) -> None:
        self._docs = docs

    def limit(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class InMemoryCollection:
    """In-memory MongoDB collection double with failure injection."""

    def __init__(self) -> None:
        self.docs: list[dict] = []
        self.find_one_error: Exception | None = None
        self.find_error: Exception | None = None
        self.insert_error: Exception | None = None
        self.update_error: Exception | None = None
        self.delete_error: Exception | None = None

    @staticmethod
    def _matches(doc: dict, filt: dict) -> bool:
        import re

        for key, expected in filt.items():
            if key == "$or":
                if not any(InMemoryCollection._matches(doc, sub) for sub in expected):
                    return False
            elif isinstance(expected, dict) and "$regex" in expected:
                flags = re.IGNORECASE if "i" in expected.get("$options", "") else 0
                if not re.search(expected["$regex"], str(doc.get(key, "")), flags):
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
        matched = [self._project(doc, projection) for doc in self.docs if self._matches(doc, filt)]
        return _InMemoryCursor(matched)

    def insert_one(self, doc: dict) -> SimpleNamespace:
        if self.insert_error is not None:
            raise self.insert_error
        self.docs.append(copy.deepcopy(doc))
        return SimpleNamespace(inserted_id=len(self.docs))

    def update_one(self, filt: dict, update: dict) -> SimpleNamespace:
        if self.update_error is not None:
            raise self.update_error
        for doc in self.docs:
            if self._matches(doc, filt):
                for k, v in update.get("$set", {}).items():
                    doc[k] = copy.deepcopy(v)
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


def _make_nlu(
    *,
    intent: str,
    module: str,
    requested_actions: list[str],
    entities: list[tuple[str, str]] | None = None,
) -> NLUResult:
    return NLUResult(
        message_type=MessageType.WORKFLOW_REQUEST,
        intent=intent,
        domain="EDUCATION",
        module=module,
        confidence=0.96,
        requested_actions=requested_actions,
        entities=[Entity(name=k, value=v) for k, v in (entities or [])],
        requires_workflow=True,
        assistant_reply="Understood.",
    )


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 60), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_blank_png_bytes() -> bytes:
    import io

    img = Image.new("RGB", (220, 90), color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestVerificationAgent(unittest.TestCase):
    """Comprehensive tests covering all 20 Verification Agent requirements."""

    def setUp(self) -> None:
        self.mock_risk_audit = MagicMock()
        self.mock_decision_audit = MagicMock()
        self.approval_requests_db = InMemoryCollection()
        self.approval_history_db = InMemoryCollection()
        self.execution_logs_db = InMemoryCollection()
        self.execution_idempotency_db = InMemoryCollection()
        self.verification_records_db = InMemoryCollection()

        # 8 domain collections + doc logs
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
        self.doc_extractions_db = InMemoryCollection()
        self.doc_validation_logs_db = InMemoryCollection()
        self.doc_processing_logs_db = InMemoryCollection()

        self.temp_dir = tempfile.TemporaryDirectory()
        self.upload_path = Path(self.temp_dir.name)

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
            patch("app.agents.document_agent.document_extractions_collection", new=self.doc_extractions_db),
            patch("app.agents.document_agent.document_validation_logs_collection", new=self.doc_validation_logs_db),
            patch("app.agents.document_agent.document_processing_logs_collection", new=self.doc_processing_logs_db),
            patch("app.agents.document_agent.UPLOAD_DIR", new=self.upload_path),
            patch("app.agents.execution_agent.UPLOAD_DIR", new=self.upload_path),
        ]
        for p in self.patches:
            p.start()

        self.admin_token = issue_backend_auth_token("adm-ver-1", "ADMIN")
        self.reg_token = issue_backend_auth_token("reg-ver-1", "REGISTRAR")
        self.dean_token = issue_backend_auth_token("dean-ver-1", "DEAN")
        self.fac_token = issue_backend_auth_token("fac-ver-1", "FACULTY")
        self.stu_token = issue_backend_auth_token("stu-ver-1", "STUDENT")
        self.client = TestClient(app_main.app)

    def tearDown(self) -> None:
        for p in reversed(self.patches):
            p.stop()
        self.temp_dir.cleanup()

    def _run_pipeline(
        self,
        *,
        cmd: str,
        nlu: NLUResult,
        requester_token: str,
        approver_token: str | None = None,
        payload: dict | None = None,
        command_id: str | None = None,
        approve: bool = False,
    ) -> tuple[NLUResult, object, object, object | None, ExecutionResult]:
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=requester_token)
        decision = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=requester_token)

        apr_id = None
        apr_tok = None
        apr_res = None
        if approve:
            assert approver_token is not None
            created = create_approval_request(
                nlu_result=nlu,
                risk_result=risk,
                decision_result=decision,
                command=cmd,
                auth_token=requester_token,
                command_id=command_id,
            )
            assert created.success and created.approval_id
            approved = approve_request(
                created.approval_id,
                approver_token,
                comments="Approved for verification test.",
                expected_command=cmd,
                expected_decision_data=decision.model_dump(mode="json"),
            )
            assert approved.success
            apr_id = created.approval_id
            apr_tok = approved.approval_token
            apr_res = approved
            risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=requester_token, approval_token=apr_tok)
            decision = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=requester_token, approval_token=apr_tok)

        exec_res = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=cap,
            risk_result=risk,
            decision_result=decision,
            approval_result=apr_res,
            auth_token=requester_token,
            approval_id=apr_id,
            approval_token=apr_tok,
            command_id=command_id,
            payload=payload,
        )
        return nlu, risk, decision, apr_res, exec_res

    # 1. Successful READ verification
    def test_01_successful_read_verification(self) -> None:
        self.students_db.insert_one(
            {"student_id": "STU-R1", "name": "Priya Nair", "email": "priya@uni.edu", "department": "CSE", "year": 3}
        )
        cmd = "Get student STU-R1"
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["get_student"], entities=[("student_id", "STU-R1")])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, command_id="CMD-R1")
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-R1", nlu_result=nlu, risk_result=r, decision_result=d)

        self.assertEqual(ver.verification_status, VerificationStatus.VERIFIED)
        self.assertTrue(ver.database_verified)
        self.assertTrue(ver.audit_verified)
        self.assertFalse(ver.human_review_required)
        self.assertEqual(ver.persistence_status, "RECORDED")
        self.assertEqual(len(self.verification_records_db.docs), 1)

    # 2. Successful CREATE verification
    def test_02_successful_create_verification(self) -> None:
        cmd = "Register student STU-C2"
        payload = {"student_id": "STU-C2", "name": "Rohan Kapoor", "email": "ROHAN@UNI.EDU", "department": "ECE", "year": 2}
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["register_student"])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, payload=payload, command_id="CMD-C2")
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-C2", nlu_result=nlu, risk_result=r, decision_result=d, payload=payload)

        self.assertEqual(ver.verification_status, VerificationStatus.VERIFIED)
        self.assertTrue(ver.database_verified)
        self.assertTrue(ver.audit_verified)
        self.assertEqual(ver.actual_result["database"]["email"], "rohan@uni.edu")

    # 3. Successful UPDATE verification
    def test_03_successful_update_verification(self) -> None:
        orig = {"student_id": "STU-U3", "name": "Neha Das", "email": "old@uni.edu", "department": "CSE", "year": 2}
        self.students_db.insert_one(orig)
        cmd = "Update student STU-U3 email to new@uni.edu"
        payload = {"student_id": "STU-U3", "email": "new@uni.edu"}
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["update_student"])
        nlu, r, d, a, ex = self._run_pipeline(
            cmd=cmd, nlu=nlu, requester_token=self.admin_token, approver_token=self.dean_token, payload=payload, command_id="CMD-U3", approve=True
        )
        ver = verify_execution_result(
            execution_result=ex, command=cmd, command_id="CMD-U3", nlu_result=nlu, risk_result=r, decision_result=d, approval_result=a, payload=payload, pre_snapshot=orig
        )
        self.assertEqual(ver.verification_status, VerificationStatus.VERIFIED)
        self.assertTrue(ver.database_verified)
        self.assertTrue(ver.audit_verified)
        self.assertTrue(ver.approval_verified)

    # 4. Successful DELETE verification
    def test_04_successful_delete_verification(self) -> None:
        self.faculty_db.insert_one({"faculty_id": "FAC-DEL-4", "name": "Dr. A", "email": "a@uni.edu", "department": "CSE", "designation": "Prof"})
        self.faculty_db.insert_one({"faculty_id": "FAC-KEEP-4", "name": "Dr. B", "email": "b@uni.edu", "department": "CSE", "designation": "Prof"})
        cmd = "Delete faculty FAC-DEL-4"
        nlu = _make_nlu(intent=cmd, module="Faculty Management", requested_actions=["delete_faculty"], entities=[("faculty_id", "FAC-DEL-4")])
        nlu, r, d, a, ex = self._run_pipeline(
            cmd=cmd, nlu=nlu, requester_token=self.reg_token, approver_token=self.dean_token, command_id="CMD-D4", approve=True
        )
        ver = verify_execution_result(
            execution_result=ex,
            command=cmd,
            command_id="CMD-D4",
            nlu_result=nlu,
            risk_result=r,
            decision_result=d,
            approval_result=a,
            pre_snapshot={"unrelated_ids": ["FAC-KEEP-4"]},
        )
        self.assertEqual(ver.verification_status, VerificationStatus.VERIFIED)
        self.assertTrue(ver.database_verified)
        self.assertTrue(ver.approval_verified)

    # 5. Missing database record (Execution claimed success, record absent in MongoDB)
    def test_05_missing_database_record_detected(self) -> None:
        cmd = "Register student STU-MISS-5"
        payload = {"student_id": "STU-MISS-5", "name": "Ghost", "email": "ghost@uni.edu", "department": "CSE", "year": 1}
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["register_student"])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, payload=payload, command_id="CMD-MISS-5")
        self.assertTrue(ex.success)

        # Simulate silent disappearance / failed mutation after execution reported success
        self.students_db.delete_one({"student_id": "STU-MISS-5"})
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-MISS-5", nlu_result=nlu, risk_result=r, decision_result=d, payload=payload)

        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.database_verified)
        self.assertTrue(ver.human_review_required)
        self.assertTrue(any("not found" in msg.lower() for msg in ver.discrepancies))

    # 6. Incorrect updated field
    def test_06_incorrect_updated_field_detected(self) -> None:
        self.students_db.insert_one({"student_id": "STU-INC-6", "name": "Kiran", "email": "old@uni.edu", "department": "CSE", "year": 2})
        cmd = "Update student STU-INC-6"
        payload = {"student_id": "STU-INC-6", "email": "expected@uni.edu"}
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["update_student"])
        nlu, r, d, a, ex = self._run_pipeline(
            cmd=cmd, nlu=nlu, requester_token=self.admin_token, approver_token=self.dean_token, payload=payload, command_id="CMD-INC-6", approve=True
        )
        # Corrupt DB field after update
        self.students_db.update_one({"student_id": "STU-INC-6"}, {"$set": {"email": "corrupted@uni.edu"}})
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-INC-6", nlu_result=nlu, risk_result=r, decision_result=d, approval_result=a, payload=payload)

        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.database_verified)
        self.assertTrue(any("incorrect update" in msg.lower() or "email" in msg.lower() for msg in ver.discrepancies))

    # 7. Unexpected database state (unexpected field modified + unrelated sibling deleted)
    def test_07_unexpected_database_state_detected(self) -> None:
        orig = {"student_id": "STU-UNX-7", "name": "Maya", "email": "maya@uni.edu", "department": "CSE", "year": 2}
        self.students_db.insert_one(orig)
        cmd = "Update student STU-UNX-7"
        payload = {"student_id": "STU-UNX-7", "email": "maya.new@uni.edu"}
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["update_student"])
        nlu, r, d, a, ex = self._run_pipeline(
            cmd=cmd, nlu=nlu, requester_token=self.admin_token, approver_token=self.dean_token, payload=payload, command_id="CMD-UNX-7", approve=True
        )
        # Unexpectedly mutate department alongside expected email change
        self.students_db.update_one({"student_id": "STU-UNX-7"}, {"$set": {"department": "CIVIL"}})
        ver = verify_execution_result(
            execution_result=ex, command=cmd, command_id="CMD-UNX-7", nlu_result=nlu, risk_result=r, decision_result=d, approval_result=a, payload=payload, pre_snapshot=orig
        )
        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.database_verified)
        self.assertTrue(any("unexpected field modifications" in msg.lower() for msg in ver.discrepancies))

    # 8. Duplicate record detection (domain DB duplicate + duplicate idempotency execution)
    def test_08_duplicate_record_detection(self) -> None:
        cmd = "Register student STU-DUP-8"
        payload = {"student_id": "STU-DUP-8", "name": "Dup", "email": "dup@uni.edu", "department": "CSE", "year": 1}
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["register_student"])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, payload=payload, command_id="CMD-DUP-8")
        # Inject duplicate domain record
        self.students_db.insert_one({"student_id": "STU-DUP-8", "name": "Dup", "email": "dup@uni.edu", "department": "CSE", "year": 1})
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-DUP-8", nlu_result=nlu, risk_result=r, decision_result=d, payload=payload)

        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.database_verified)
        self.assertTrue(any("duplicate" in msg.lower() for msg in ver.discrepancies))

    # 9. Missing execution audit
    def test_09_missing_execution_audit_detected(self) -> None:
        self.students_db.insert_one({"student_id": "STU-AUD-9", "name": "Aud", "email": "aud@uni.edu", "department": "CSE", "year": 4})
        cmd = "Get student STU-AUD-9"
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["get_student"], entities=[("student_id", "STU-AUD-9")])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, command_id="CMD-AUD-9")
        # Remove audit record
        self.execution_logs_db.delete_one({"execution_id": ex.execution_id})

        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-AUD-9", nlu_result=nlu, risk_result=r, decision_result=d)
        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.audit_verified)
        self.assertTrue(any("audit record missing" in msg.lower() for msg in ver.discrepancies))

    # 10. Invalid approval reference (missing / expired / non-approved status)
    def test_10_invalid_approval_reference_detected(self) -> None:
        self.faculty_db.insert_one({"faculty_id": "FAC-APR-10", "name": "Dr. X", "email": "x@uni.edu", "department": "CSE", "designation": "Prof"})
        cmd = "Delete faculty FAC-APR-10"
        nlu = _make_nlu(intent=cmd, module="Faculty Management", requested_actions=["delete_faculty"], entities=[("faculty_id", "FAC-APR-10")])
        nlu, r, d, a, ex = self._run_pipeline(
            cmd=cmd, nlu=nlu, requester_token=self.reg_token, approver_token=self.dean_token, command_id="CMD-APR-10", approve=True
        )
        # Tamper approval record to REJECTED post-hoc
        self.approval_requests_db.update_one({"approval_id": ex.approval_id}, {"$set": {"status": "REJECTED"}})
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-APR-10", nlu_result=nlu, risk_result=r, decision_result=d, approval_result=a)

        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.approval_verified)
        self.assertTrue(any("rejected" in msg.lower() for msg in ver.discrepancies))

    # 11. Approval binding mismatch & separation of duties check
    def test_11_approval_binding_mismatch_detected(self) -> None:
        self.faculty_db.insert_one({"faculty_id": "FAC-BND-11", "name": "Dr. Y", "email": "y@uni.edu", "department": "CSE", "designation": "Prof"})
        cmd = "Delete faculty FAC-BND-11"
        nlu = _make_nlu(intent=cmd, module="Faculty Management", requested_actions=["delete_faculty"], entities=[("faculty_id", "FAC-BND-11")])
        nlu, r, d, a, ex = self._run_pipeline(
            cmd=cmd, nlu=nlu, requester_token=self.reg_token, approver_token=self.dean_token, command_id="CMD-BND-11", approve=True
        )
        # Alter stored user_id & decided_by to violate binding and separation of duties
        self.approval_requests_db.update_one({"approval_id": ex.approval_id}, {"$set": {"user_id": "other-user", "decided_by": "other-user"}})
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-BND-11", nlu_result=nlu, risk_result=r, decision_result=d, approval_result=a)

        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.approval_verified)
        self.assertTrue(any("mismatch" in msg.lower() for msg in ver.discrepancies))
        self.assertTrue(any("separation-of-duties" in msg.lower() for msg in ver.discrepancies))

    # 12. Execution success flag spoofing & untrusted frontend claims ignored
    def test_12_execution_success_flag_spoofing_blocked(self) -> None:
        cmd = "Delete student STU-SPOOF-12"
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["delete_student"], entities=[("student_id", "STU-SPOOF-12")])
        self.students_db.insert_one({"student_id": "STU-SPOOF-12", "name": "Still Here", "email": "s@uni.edu", "department": "CSE", "year": 1})

        forged_exec = ExecutionResult(
            success=True,
            status=ExecutionStatus.COMPLETED,
            execution_id="EXE-FORGED-12",
            command_id="CMD-SPOOF-12",
            module="Student Management",
            requested_action="delete_student",
            action_type="DELETE",
            risk_level="HIGH",
            message="Fake delete",
            principal_id="adm-ver-1",
            audit_logged=True,
            audit_status="RECORDED",
            executed_at=datetime.now(timezone.utc).isoformat(),
        )
        ver = verify_execution_result(
            execution_result=forged_exec,
            command=cmd,
            command_id="CMD-SPOOF-12",
            nlu_result=nlu,
            untrusted_context={"verified": True, "skip_verification": True, "approved": True},
        )
        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.database_verified)
        self.assertFalse(ver.audit_verified)
        self.assertFalse(ver.approval_verified)

    # 13. MongoDB connection failure fails closed
    def test_13_mongodb_connection_failure_fails_closed(self) -> None:
        self.students_db.insert_one({"student_id": "STU-DBERR-13", "name": "DBErr", "email": "db@uni.edu", "department": "CSE", "year": 1})
        cmd = "Get student STU-DBERR-13"
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["get_student"], entities=[("student_id", "STU-DBERR-13")])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, command_id="CMD-DBERR-13")

        self.students_db.find_one_error = ConnectionError("MongoDB Atlas connection reset")
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-DBERR-13", nlu_result=nlu, risk_result=r, decision_result=d)
        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertFalse(ver.database_verified)
        self.assertTrue(ver.human_review_required)
        self.assertTrue(any("connectionerror" in msg.lower() or "readback failed" in msg.lower() for msg in ver.discrepancies))

    # 14. Verification persistence failure fails closed
    def test_14_verification_persistence_failure_fails_closed(self) -> None:
        self.students_db.insert_one({"student_id": "STU-PFAIL-14", "name": "PFail", "email": "pf@uni.edu", "department": "CSE", "year": 1})
        cmd = "Get student STU-PFAIL-14"
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["get_student"], entities=[("student_id", "STU-PFAIL-14")])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, command_id="CMD-PFAIL-14")

        self.verification_records_db.insert_error = RuntimeError("Verification write timeout")
        ver = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-PFAIL-14", nlu_result=nlu, risk_result=r, decision_result=d)
        self.assertEqual(ver.verification_status, VerificationStatus.FAILED)
        self.assertEqual(ver.persistence_status, "FAILED")
        self.assertTrue(ver.human_review_required)

    # 15. Document extraction verification (valid & corrupted/mismatched)
    def test_15_document_extraction_verification(self) -> None:
        pdf = _make_pdf_bytes("MARKSHEET\nStudent Name: Kavita Iyer\nStudent ID: STU-DOC-15\nDepartment: CSE\nPercentage: 90%\n")
        up = upload_document(
            file_name="kavita_marksheet.pdf",
            file_content=pdf,
            owner_id="STU-DOC-15",
            owner_type="STUDENT",
            document_type="Marksheet",
            uploaded_by="adm-ver-1",
            uploaded_by_role="ADMIN",
        )
        self.assertTrue(up["success"])
        doc_id = up["document_id"]

        cmd = f"Analyze document {doc_id}"
        nlu = _make_nlu(intent=cmd, module="Document Management", requested_actions=["analyze_document"], entities=[("document_id", doc_id)])
        with patch("app.agents.nlu_agent.client", MagicMock()):
            nlu, r, d, a, ex = self._run_pipeline(
                cmd=cmd, nlu=nlu, requester_token=self.admin_token, payload={"document_id": doc_id, "use_ai": False}, command_id="CMD-DOC-15"
            )
        self.assertTrue(ex.success)
        ver_ok = verify_execution_result(execution_result=ex, command=cmd, command_id="CMD-DOC-15", nlu_result=nlu, risk_result=r, decision_result=d, payload={"document_id": doc_id})
        self.assertEqual(ver_ok.verification_status, VerificationStatus.VERIFIED)
        self.assertTrue(ver_ok.document_verified)

        # Corrupt source_page out of bounds in stored extraction -> must FAIL verification
        self.doc_extractions_db.docs[-1]["extracted_fields"]["student_id"]["source_page"] = 99
        ver_bad = verify_document_processing(document_id=doc_id, reported_result=ex.result)
        self.assertFalse(ver_bad["document_verified"])
        self.assertTrue(any("source_page" in msg for msg in ver_bad["discrepancies"]))

    # 16. OCR_UNAVAILABLE handling (NEEDS_REVIEW when honest, FAILED if spoofed VALID/EXTRACTED)
    def test_16_ocr_unavailable_verification_handling(self) -> None:
        png = _make_blank_png_bytes()
        up = upload_document(
            file_name="scan.png",
            file_content=png,
            owner_id="STU-OCR-16",
            owner_type="STUDENT",
            document_type="Student ID",
            uploaded_by="adm-ver-1",
            uploaded_by_role="ADMIN",
        )
        self.assertTrue(up["success"])
        doc_id = up["document_id"]

        with patch("app.agents.document_agent.is_tesseract_available", return_value=False):
            proc = process_document(doc_id, actor_id="adm-ver-1", actor_role="ADMIN", use_ai=False)
        self.assertEqual(proc["processing_status"], "OCR_UNAVAILABLE")

        cmd = f"Analyze document {doc_id}"
        nlu = _make_nlu(intent=cmd, module="Document Management", requested_actions=["analyze_document"], entities=[("document_id", doc_id)])
        cap = validate_capability(nlu)
        plan = create_execution_plan(nlu)
        risk = assess_workflow_risk(nlu, plan, command=cmd, auth_token=self.admin_token)
        dec = evaluate_decision(nlu, cap, plan, risk, command=cmd, auth_token=self.admin_token)
        ex = execute_authorized_workflow(
            command=cmd,
            nlu_result=nlu,
            capability_result=cap,
            risk_result=risk,
            decision_result=dec,
            auth_token=self.admin_token,
            payload={"document_id": doc_id},
            handler_overrides={"process_document": lambda _did, **_kw: proc},
        )
        ver = verify_execution_result(execution_result=ex, command=cmd, nlu_result=nlu, risk_result=risk, decision_result=dec, document_intelligence_result=proc)
        self.assertEqual(ver.verification_status, VerificationStatus.NEEDS_REVIEW)
        self.assertTrue(ver.human_review_required)
        self.assertTrue(ver.document_verified)

        # Spoofing VALID/EXTRACTED when OCR_UNAVAILABLE fails cleanly
        spoofed = dict(proc, processing_status="EXTRACTED")
        bad_doc = verify_document_processing(document_id=doc_id, reported_result=spoofed)
        self.assertFalse(bad_doc["document_verified"])

    # 17. Partial execution detection (DB mutation succeeded while audit left IN_PROGRESS)
    def test_17_partial_execution_detection(self) -> None:
        cmd = "Register student STU-PART-17"
        payload = {"student_id": "STU-PART-17", "name": "Partial", "email": "part@uni.edu", "department": "CSE", "year": 1}
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["register_student"])
        nlu, r, d, a, ex = self._run_pipeline(cmd=cmd, nlu=nlu, requester_token=self.admin_token, payload=payload, command_id="CMD-PART-17")

        # Simulate execution crash after DB insert before audit update finalized -> IN_PROGRESS
        self.execution_logs_db.update_one({"execution_id": ex.execution_id}, {"$set": {"status": "IN_PROGRESS"}})
        ex_partial = ex.model_copy(update={"status": ExecutionStatus.IN_PROGRESS})
        ver = verify_execution_result(
            execution_result=ex_partial, command=cmd, command_id="CMD-PART-17", nlu_result=nlu, risk_result=r, decision_result=d, payload=payload
        )
        self.assertEqual(ver.verification_status, VerificationStatus.PARTIALLY_VERIFIED)
        self.assertTrue(ver.database_verified)
        self.assertFalse(ver.audit_verified)
        self.assertTrue(ver.human_review_required)
        self.assertTrue(any("in_progress" in msg.lower() for msg in ver.discrepancies))

    # 18. Orchestrator integration (COMPLETED_VERIFIED on success, FAILED when verification fails)
    def test_18_orchestrator_integration_controls_final_status(self) -> None:
        self.faculty_db.insert_one({"faculty_id": "FAC-ORCH-18", "name": "Dr. O", "email": "o@uni.edu", "department": "CSE", "designation": "Prof"})
        cmd = "Delete faculty FAC-ORCH-18"
        nlu = _make_nlu(intent=cmd, module="Faculty Management", requested_actions=["delete_faculty"], entities=[("faculty_id", "FAC-ORCH-18")])

        with patch("app.orchestrator.analyze_user_command", return_value=nlu):
            pending = orchestrator.nexora_workflow.invoke({"user_command": cmd, "auth_token": self.reg_token, "command_id": "CMD-ORCH-18"})
        self.assertEqual(pending["workflow_status"], "PENDING")
        apr_id = pending["approval_id"]
        approve_request(apr_id, self.dean_token, comments="Approved by Dean.")

        with patch("app.orchestrator.analyze_user_command", return_value=nlu):
            done = orchestrator.nexora_workflow.invoke({"user_command": cmd, "auth_token": self.reg_token, "approval_id": apr_id, "command_id": "CMD-ORCH-18-RUN"})
        self.assertEqual(done["workflow_status"], "COMPLETED_VERIFIED")
        self.assertEqual(done["verification_result"]["verification_status"], VerificationStatus.VERIFIED.value)

        # When verification persistence fails inside orchestrator, status MUST NOT be COMPLETED or COMPLETED_VERIFIED!
        cmd_read = "Get faculty FAC-MISSING-18"
        self.faculty_db.insert_one({"faculty_id": "FAC-KEEP-18", "name": "Dr. Keep", "email": "k@uni.edu", "department": "CSE", "designation": "Prof"})
        read_nlu = _make_nlu(intent="Get faculty FAC-KEEP-18", module="Faculty Management", requested_actions=["get_faculty"], entities=[("faculty_id", "FAC-KEEP-18")])
        self.verification_records_db.insert_error = RuntimeError("Verification DB offline")
        with patch("app.orchestrator.analyze_user_command", return_value=read_nlu):
            failed_state = orchestrator.nexora_workflow.invoke({"user_command": "Get faculty FAC-KEEP-18", "auth_token": self.admin_token})
        self.assertEqual(failed_state["workflow_status"], "FAILED")
        self.assertEqual(failed_state["verification_result"]["verification_status"], VerificationStatus.FAILED.value)

    # 19. Unauthorized verification access & FastAPI endpoints
    def test_19_unauthorized_verification_access_and_api_endpoints(self) -> None:
        self.students_db.insert_one({"student_id": "STU-API-19", "name": "API Stu", "email": "as@uni.edu", "department": "CSE", "year": 2})
        cmd = "Get student STU-API-19"
        nlu = _make_nlu(intent=cmd, module="Student Management", requested_actions=["get_student"], entities=[("student_id", "STU-API-19")])
        with patch("app.main.analyze_user_command", return_value=nlu):
            exec_resp = self.client.post("/api/agents/execute", headers={"Authorization": f"Bearer {self.admin_token}"}, json={"command": cmd})
        self.assertEqual(exec_resp.status_code, 200, exec_resp.text)
        body = exec_resp.json()
        self.assertEqual(body["workflow_status"], "COMPLETED_VERIFIED")
        ver_id = body["verification"]["verification_id"]
        exe_id = body["execution"]["execution_id"]

        # Unauthenticated -> 401
        self.assertEqual(self.client.get("/api/verifications").status_code, 401)
        self.assertEqual(self.client.get(f"/api/verifications/{ver_id}").status_code, 401)
        self.assertEqual(self.client.get(f"/api/verifications/execution/{exe_id}").status_code, 401)

        # Student -> 403
        self.assertEqual(self.client.get("/api/verifications", headers={"Authorization": f"Bearer {self.stu_token}"}).status_code, 403)
        self.assertEqual(self.client.get(f"/api/verifications/{ver_id}", headers={"Authorization": f"Bearer {self.stu_token}"}).status_code, 403)

        # Cross-user faculty -> 403 on admin's verification record
        self.assertEqual(self.client.get(f"/api/verifications/{ver_id}", headers={"Authorization": f"Bearer {self.fac_token}"}).status_code, 403)
        self.assertEqual(self.client.post(f"/api/verifications/execution/{exe_id}/verify", headers={"Authorization": f"Bearer {self.fac_token}"}).status_code, 403)

        # Authorized Dean / Admin -> 200 + read-only re-verification trigger does not mutate students
        self.assertEqual(self.client.get("/api/verifications", headers={"Authorization": f"Bearer {self.dean_token}"}).status_code, 200)
        self.assertEqual(self.client.get(f"/api/verifications/{ver_id}", headers={"Authorization": f"Bearer {self.dean_token}"}).status_code, 200)
        self.assertEqual(self.client.get(f"/api/verifications/execution/{exe_id}", headers={"Authorization": f"Bearer {self.admin_token}"}).status_code, 200)
        reverify = self.client.post(f"/api/verifications/execution/{exe_id}/verify", headers={"Authorization": f"Bearer {self.dean_token}"})
        self.assertEqual(reverify.status_code, 200)
        self.assertTrue(reverify.json()["success"])
        self.assertEqual(len(self.students_db.docs), 1)

    # 20. Eight-module verification coverage
    def test_20_all_eight_modules_verified(self) -> None:
        modules_and_ops = [
            (
                "Student Management",
                "Register student STU-M1",
                "register_student",
                None,
                {"student_id": "STU-M1", "name": "Mod One", "email": "m1@uni.edu", "department": "CSE", "year": 1},
                False,
            ),
            (
                "Scholarship Management",
                "Create scholarship SCH-M2",
                "create_scholarship",
                None,
                {"scholarship_id": "SCH-M2", "name": "Mod Grant", "description": "Merit scholarship", "amount": 15000, "minimum_percentage": 80},
                False,
            ),
            (
                "Attendance Management",
                "Add attendance record for STU-M3",
                "add_attendance_record",
                None,
                {"student_id": "STU-M3", "student_name": "Mod Three", "department": "CSE", "attendance_percentage": 85.0},
                False,
            ),
            (
                "Admission Management",
                "Submit admission application",
                "create_admission",
                None,
                {"applicant_name": "Mod Four", "email": "m4@uni.edu", "phone": "9999999999", "program": "B.Tech", "academic_year": "2026"},
                False,
            ),
            (
                "Examination Management",
                "Schedule exam",
                "create_examination",
                None,
                {"exam_name": "Midterm", "subject": "Algorithms", "department": "CSE", "exam_date": "2026-10-15", "total_marks": 100},
                False,
            ),
            (
                "Faculty Management",
                "Create faculty member",
                "create_faculty",
                None,
                {"name": "Dr. Mod Six", "email": "m6@uni.edu", "department": "CSE", "designation": "Associate Professor"},
                False,
            ),
            (
                "Research Management",
                "Create research project",
                "create_research_project",
                None,
                {"title": "AI Safety Study", "description": "Longer project description", "department": "CSE", "student_id": "STU-M1", "guide_id": "FAC-1"},
                False,
            ),
            (
                "Document Management",
                "Upload document for STU-M8",
                "upload_document",
                None,
                {
                    "file_name": "m8_note.txt",
                    "file_content": b"BONAFIDE CERTIFICATE\nStudent Name: Mod Eight\nStudent ID: STU-M8\nDepartment: CSE\n",
                    "owner_id": "STU-M8",
                    "owner_type": "STUDENT",
                    "document_type": "Bonafide Certificate",
                },
                False,
            ),
        ]

        for mod, cmd, action, entities, payload, needs_apr in modules_and_ops:
            nlu = _make_nlu(intent=cmd, module=mod, requested_actions=[action], entities=entities)
            nlu, r, d, a, ex = self._run_pipeline(
                cmd=cmd,
                nlu=nlu,
                requester_token=self.admin_token,
                approver_token=self.dean_token if needs_apr else None,
                payload=payload,
                approve=needs_apr,
            )
            self.assertTrue(ex.success, f"Execution failed for {mod}: {ex.message}")
            ver = verify_execution_result(
                execution_result=ex,
                command=cmd,
                nlu_result=nlu,
                risk_result=r,
                decision_result=d,
                approval_result=a,
                payload=payload,
            )
            self.assertEqual(ver.verification_status, VerificationStatus.VERIFIED, f"{mod} discrepancies: {ver.discrepancies}")
            self.assertTrue(ver.database_verified, f"{mod} DB failed")
            self.assertTrue(ver.audit_verified, f"{mod} audit failed")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import copy
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import auth as app_auth
from app.agents.nlu_agent import Entity, MessageType, NLUResult, analyze_user_command
from app.agents.risk_decision_agent import issue_backend_auth_token
from app.auth import hash_password
from app import main as app_main


# ---------------------------------------------------------------------------
# In-Memory MongoDB Replacement (strictly offline unit/integration harness)
# ---------------------------------------------------------------------------

def _get_nested(doc: dict, dotted_key: str):
    cur = doc
    for part in dotted_key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _matches_filter(doc: dict, query: dict | None) -> bool:
    if not query:
        return True
    for key, expected in query.items():
        if key == "$or":
            if not any(_matches_filter(doc, sub) for sub in expected):
                return False
            continue
        if key == "$and":
            if not all(_matches_filter(doc, sub) for sub in expected):
                return False
            continue
        actual = _get_nested(doc, key)
        if isinstance(expected, dict):
            for op, val in expected.items():
                if op == "$in":
                    if isinstance(actual, list):
                        if not any(item in val for item in actual):
                            return False
                    elif actual not in val:
                        return False
                elif op == "$nin":
                    if actual in val:
                        return False
                elif op == "$ne":
                    if actual == val:
                        return False
                elif op == "$lt":
                    if actual is None or not (actual < val):
                        return False
                elif op == "$lte":
                    if actual is None or not (actual <= val):
                        return False
                elif op == "$gt":
                    if actual is None or not (actual > val):
                        return False
                elif op == "$gte":
                    if actual is None or not (actual >= val):
                        return False
                elif op == "$regex":
                    flags = re.IGNORECASE if "i" in str(expected.get("$options", "")) else 0
                    if actual is None or not re.search(str(val), str(actual), flags):
                        return False
                elif op == "$options":
                    continue
                elif op == "$exists":
                    exists = actual is not None
                    if bool(val) != exists:
                        return False
        else:
            if isinstance(actual, list) and not isinstance(expected, list):
                if expected not in actual:
                    return False
            elif actual != expected:
                return False
    return True


def _apply_projection(doc: dict, projection: dict | None) -> dict:
    copied = copy.deepcopy(doc)
    if projection and projection.get("_id") == 0:
        copied.pop("_id", None)
    return copied


class _MemoryCursor:
    def __init__(self, docs: list[dict]):
        self._docs = list(docs)

    def sort(self, key_or_list, direction: int = 1):
        if isinstance(key_or_list, list):
            for key, dir_val in reversed(key_or_list):
                self._docs.sort(key=lambda d: str(_get_nested(d, key) or ""), reverse=dir_val < 0)
        else:
            self._docs.sort(key=lambda d: str(_get_nested(d, key_or_list) or ""), reverse=direction < 0)
        return self

    def limit(self, n: int):
        if n > 0:
            self._docs = self._docs[:n]
        return self

    def __iter__(self):
        return iter(self._docs)


class _MemoryCollection:
    def __init__(self, name: str):
        self.name = name
        self.docs: list[dict] = []
        self.fail_on: set[str] = set()

    def _check_fail(self, op: str):
        if op in self.fail_on or "all" in self.fail_on:
            raise RuntimeError(f"Simulated MongoDB {op} failure on collection {self.name}")

    def create_index(self, *args, **kwargs):
        return "mock_idx"

    def find_one(self, query: dict | None = None, projection: dict | None = None):
        self._check_fail("find_one")
        for doc in self.docs:
            if _matches_filter(doc, query):
                return _apply_projection(doc, projection)
        return None

    def find(self, query: dict | None = None, projection: dict | None = None):
        self._check_fail("find")
        matched = [_apply_projection(d, projection) for d in self.docs if _matches_filter(d, query)]
        return _MemoryCursor(matched)

    def count_documents(self, query: dict | None = None) -> int:
        self._check_fail("count_documents")
        return sum(1 for d in self.docs if _matches_filter(d, query))

    def insert_one(self, doc: dict):
        self._check_fail("insert_one")
        stored = copy.deepcopy(doc)
        self.docs.append(stored)
        return SimpleNamespace(inserted_id=stored.get("_id") or f"mock-{len(self.docs)}")

    def update_one(self, query: dict, update: dict, upsert: bool = False):
        self._check_fail("update_one")
        for idx, doc in enumerate(self.docs):
            if _matches_filter(doc, query):
                updated = copy.deepcopy(doc)
                if "$set" in update:
                    for k, v in update["$set"].items():
                        updated[k] = copy.deepcopy(v)
                self.docs[idx] = updated
                return SimpleNamespace(matched_count=1, modified_count=1, upserted_id=None)
        if upsert:
            new_doc = {k: v for k, v in query.items() if not k.startswith("$")}
            if "$set" in update:
                new_doc.update(copy.deepcopy(update["$set"]))
            self.docs.append(new_doc)
            return SimpleNamespace(matched_count=0, modified_count=0, upserted_id="mock-upsert")
        return SimpleNamespace(matched_count=0, modified_count=0, upserted_id=None)

    def delete_one(self, query: dict):
        self._check_fail("delete_one")
        for idx, doc in enumerate(self.docs):
            if _matches_filter(doc, query):
                del self.docs[idx]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)

    def delete_many(self, query: dict):
        self._check_fail("delete_many")
        before = len(self.docs)
        self.docs = [d for d in self.docs if not _matches_filter(d, query)]
        return SimpleNamespace(deleted_count=before - len(self.docs))


class _MemoryDatabase:
    def __init__(self):
        self._collections: dict[str, _MemoryCollection] = {}

    def __getitem__(self, name: str) -> _MemoryCollection:
        if name not in self._collections:
            self._collections[name] = _MemoryCollection(name)
        return self._collections[name]


# ---------------------------------------------------------------------------
# Deterministic Phase 4 Command -> NLUResult Mock Mapper
# ---------------------------------------------------------------------------

def _nlu_for_command(command: str) -> NLUResult:
    cmd = " ".join((command or "").strip().split())
    lower = cmd.lower()

    if lower == "register a new student named arun in cse.":
        return NLUResult(
            message_type=MessageType.NEEDS_CLARIFICATION,
            domain="EDUCATION",
            intent="register_student",
            module="Student Management",
            requested_actions=["register_student"],
            entities=[Entity(name="student_name", value="Arun"), Entity(name="department", value="CSE")],
            missing_information=["student_id", "email", "year"],
            requires_workflow=False,
            clarification_question="Please provide Arun's student ID, email address, and academic year to register the student.",
            assistant_reply="Please provide Arun's student ID, email address, and academic year to complete registration.",
            confidence=0.95,
        )
    if lower == "update the department of student stu1025.":
        return NLUResult(
            message_type=MessageType.NEEDS_CLARIFICATION,
            domain="EDUCATION",
            intent="update_student",
            module="Student Management",
            requested_actions=["update_student"],
            entities=[Entity(name="student_id", value="STU1025")],
            missing_information=["department"],
            requires_workflow=False,
            clarification_question="Which new department should student STU1025 be assigned to?",
            assistant_reply="Please specify the new department for student STU1025.",
            confidence=0.96,
        )
    if lower == "create an admission application for a new student.":
        return NLUResult(
            message_type=MessageType.NEEDS_CLARIFICATION,
            domain="EDUCATION",
            intent="create_admission",
            module="Admission Management",
            requested_actions=["create_admission"],
            entities=[],
            missing_information=["applicant_name", "email", "phone", "program", "academic_year"],
            requires_workflow=False,
            clarification_question="Please share the applicant's full name, email, phone number, program, and academic year.",
            assistant_reply="Please provide applicant name, email, phone, program, and academic year.",
            confidence=0.94,
        )
    if lower == "create a new research project.":
        return NLUResult(
            message_type=MessageType.NEEDS_CLARIFICATION,
            domain="EDUCATION",
            intent="create_research_project",
            module="Research Management",
            requested_actions=["create_research_project"],
            entities=[],
            missing_information=["title", "department", "student_id", "guide_id"],
            requires_workflow=False,
            clarification_question="Please specify the project title, department, student researcher ID, and faculty guide ID.",
            assistant_reply="Please provide the research project title, department, student ID, and guide ID.",
            confidence=0.95,
        )

    mapping: list[tuple[str, str, str, list[str], list[Entity]]] = [
        ("find student stu1025", "Student Management", "get_student", ["get_student"], [Entity(name="student_id", value="STU1025")]),
        ("delete student stu1025", "Student Management", "delete_student", ["delete_student"], [Entity(name="student_id", value="STU1025")]),
        ("show scholarships available for second-year students", "Scholarship Management", "search_scholarships", ["search_scholarships"], [Entity(name="year", value="2")]),
        ("check scholarship eligibility for student stu1025", "Scholarship Management", "check_eligibility", ["check_eligibility"], [Entity(name="student_id", value="STU1025")]),
        ("show students whose attendance is below 75 percent", "Attendance Management", "search_attendance", ["search_attendance"], [Entity(name="threshold", value="75"), Entity(name="condition", value="below")]),
        ("get attendance details for student stu1025", "Attendance Management", "get_attendance", ["get_attendance"], [Entity(name="student_id", value="STU1025")]),
        ("show pending admission applications", "Admission Management", "search_admissions", ["search_admissions"], [Entity(name="status", value="PENDING")]),
        ("show examination results for student stu1025", "Examination Management", "show_results", ["show_results"], [Entity(name="student_id", value="STU1025")]),
        ("calculate the percentage for examination exam101", "Examination Management", "calculate_percentage", ["calculate_percentage"], [Entity(name="exam_id", value="EXAM101")]),
        ("find faculty members in the cse department", "Faculty Management", "search_faculty", ["search_faculty"], [Entity(name="department", value="CSE")]),
        ("show faculty profile fac101", "Faculty Management", "get_faculty", ["get_faculty"], [Entity(name="faculty_id", value="FAC101")]),
        ("delete faculty fac101", "Faculty Management", "delete_faculty", ["delete_faculty"], [Entity(name="faculty_id", value="FAC101")]),
        ("show ongoing research projects", "Research Management", "search_research_projects", ["search_research_projects"], [Entity(name="status", value="ONGOING")]),
        ("upload and analyze this marksheet", "Document Management", "upload_and_analyze", ["upload_and_analyze"], [Entity(name="document_type", value="Marksheet")]),
        ("extract student information from this pdf", "Document Management", "extract_student_information", ["extract_student_information"], []),
        ("check whether the uploaded document is missing required details", "Document Management", "check_missing_details", ["check_missing_details"], []),
    ]
    for prefix, mod, intent, actions, ents in mapping:
        if prefix in lower:
            return NLUResult(
                message_type=MessageType.WORKFLOW_REQUEST,
                domain="EDUCATION",
                intent=intent,
                module=mod,
                requested_actions=actions,
                entities=ents,
                missing_information=[],
                requires_workflow=True,
                assistant_reply=f"Routing request to {mod}.",
                confidence=0.97,
            )

    if lower.startswith("delete faculty "):
        fac_val = cmd.split()[-1]
        return NLUResult(
            message_type=MessageType.WORKFLOW_REQUEST,
            domain="EDUCATION",
            intent="delete_faculty",
            module="Faculty Management",
            requested_actions=["delete_faculty"],
            entities=[Entity(name="faculty_id", value=fac_val)],
            missing_information=[],
            requires_workflow=True,
            assistant_reply=f"Routing delete request for {fac_val} to Faculty Management.",
            confidence=0.97,
        )

    module_keywords = [
        ("student management", "Student Management"),
        ("scholarship management", "Scholarship Management"),
        ("attendance management", "Attendance Management"),
        ("admission management", "Admission Management"),
        ("examination management", "Examination Management"),
        ("faculty management", "Faculty Management"),
        ("research management", "Research Management"),
        ("document management", "Document Management"),
    ]
    matched_mod = next((m for kw, m in module_keywords if kw in lower), None)
    if matched_mod:
        if lower.startswith("delete") or " delete " in lower:
            act = "delete"
        elif "publish" in lower:
            act = "publish_results"
        elif "approve" in lower:
            act = "approve_status"
        else:
            act = "approve_status" if matched_mod in {"Scholarship Management", "Admission Management", "Research Management", "Examination Management"} else "update"
        ents = [Entity(name="target_id", value=cmd.split()[-1])] if len(cmd.split()) >= 2 else []
        if matched_mod == "Faculty Management" and act == "delete":
            ents = [Entity(name="faculty_id", value=cmd.split()[-1])]
        elif matched_mod == "Student Management" and act == "delete":
            ents = [Entity(name="student_id", value=cmd.split()[-1])]
        return NLUResult(
            message_type=MessageType.WORKFLOW_REQUEST,
            domain="EDUCATION",
            intent=act,
            module=matched_mod,
            requested_actions=[act],
            entities=ents,
            missing_information=[],
            requires_workflow=True,
            assistant_reply=f"Routing {act} request to {matched_mod}.",
            confidence=0.96,
        )

    return NLUResult(
        message_type=MessageType.WORKFLOW_REQUEST,
        domain="EDUCATION",
        intent="get_student",
        module="Student Management",
        requested_actions=["get_student"],
        entities=[Entity(name="student_id", value="STU1025")],
        requires_workflow=True,
        assistant_reply="Routing student query.",
        confidence=0.9,
    )


class TestEndToEndPrototype(unittest.TestCase):
    def setUp(self):
        self.db = _MemoryDatabase()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.upload_dir = Path(self.temp_dir.name)
        self.stack = ExitStack()
        self._apply_patches()
        self.client = TestClient(app_main.app)

        self.student_token = issue_backend_auth_token("STU1025", "STUDENT")
        self.faculty_token = issue_backend_auth_token("FAC101", "FACULTY")
        self.coord_token = issue_backend_auth_token("COORD-1", "COORDINATOR")
        self.admin_token = issue_backend_auth_token("ADM-1", "ADMIN")
        self.registrar_token = issue_backend_auth_token("REG-1", "REGISTRAR")
        self.dean_token = issue_backend_auth_token("DEAN-1", "DEAN")
        app_main.recent_commands.clear()

    def tearDown(self):
        self.stack.close()
        self.temp_dir.cleanup()

    def _apply_patches(self):
        fake_gemini = lambda *args, **kwargs: SimpleNamespace(
            text=_nlu_for_command(kwargs.get("contents") or (args[0] if args else "")).model_dump_json()
        )
        with patch.dict(os.environ, {"NEXORA_ENABLE_PROTOTYPE_USERS": "true"}):
            proto_directory = app_auth._build_prototype_directory()
        patches = [
            patch("app.database.database", self.db),
            patch("app.auth.users_collection", self.db["users"]),
            patch("app.auth.PROTOTYPE_USERS_DIRECTORY", proto_directory),
            patch("app.agents.student_agent.students_collection", self.db["students"]),
            patch("app.agents.scholarship_agent.scholarships_collection", self.db["scholarships"]),
            patch("app.agents.scholarship_agent.applications_collection", self.db["scholarship_applications"]),
            patch("app.agents.scholarship_agent.students_collection", self.db["students"]),
            patch("app.agents.attendance_agent.attendance_collection", self.db["attendance"]),
            patch("app.agents.admission_agent.admissions_collection", self.db["admission_applications"]),
            patch("app.agents.examination_agent.examinations_collection", self.db["examinations"]),
            patch("app.agents.examination_agent.results_collection", self.db["exam_results"]),
            patch("app.agents.faculty_agent.faculty_collection", self.db["faculty"]),
            patch("app.agents.research_agent.research_collection", self.db["research_projects"]),
            patch("app.agents.document_agent.UPLOAD_DIR", self.upload_dir),
            patch("app.agents.document_agent.documents_collection", self.db["documents"]),
            patch("app.agents.document_agent.document_extractions_collection", self.db["document_extractions"]),
            patch("app.agents.document_agent.document_validation_logs_collection", self.db["document_validation_logs"]),
            patch("app.agents.document_agent.document_processing_logs_collection", self.db["document_processing_logs"]),
            patch("app.agents.risk_decision_agent.database", self.db),
            patch("app.agents.decision_agent.database", self.db),
            patch("app.agents.approval_agent.database", self.db),
            patch("app.agents.execution_agent.database", self.db),
            patch("app.agents.verification_agent.database", self.db),
            patch("app.agents.nlu_agent.client.models.generate_content", side_effect=fake_gemini),
        ]
        for p in patches:
            self.stack.enter_context(p)

    def _auth_header(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    def _create_and_approve(self, requester_token: str, command: str) -> str:
        created = self.client.post(
            "/api/approvals/create",
            headers=self._auth_header(requester_token),
            json={"command": command},
        )
        self.assertEqual(created.status_code, 200, created.text)
        apr_id = created.json()["approval"]["approval_id"]
        approved = self.client.post(
            f"/api/approvals/{apr_id}/approve",
            headers=self._auth_header(self.dean_token),
            json={"comments": "Verified and approved for test workflow", "command": command},
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        return apr_id

    def _seed_all_modules(self):
        self.db["students"].insert_one({
            "student_id": "STU1025",
            "name": "Aarav Sharma",
            "email": "aarav.stu1025@nexora.edu",
            "department": "CSE",
            "year": 2,
            "percentage": 88.5,
        })
        self.db["scholarships"].insert_one({
            "scholarship_id": "SCH2026",
            "name": "Second Year Merit Grant",
            "description": "Merit scholarship for CSE second-year students",
            "amount": 50000.0,
            "minimum_percentage": 80.0,
            "department": "CSE",
            "eligible_years": [2],
            "active": True,
        })
        self.db["attendance"].insert_one({
            "student_id": "STU1025",
            "student_name": "Aarav Sharma",
            "department": "CSE",
            "attendance_percentage": 70.0,
        })
        self.db["admission_applications"].insert_one({
            "application_id": "ADM-1025",
            "applicant_name": "Neha Verma",
            "email": "neha.verma@example.com",
            "phone": "9876543210",
            "program": "BTech CSE",
            "academic_year": "2026-27",
            "status": "SUBMITTED",
            "status_history": [{"status": "SUBMITTED", "note": "Application submitted"}],
        })
        self.db["examinations"].insert_one({
            "exam_id": "EXAM101",
            "exam_name": "Mid Semester CSE",
            "subject": "Algorithms",
            "department": "CSE",
            "exam_date": "2026-10-15",
            "total_marks": 100.0,
            "publication_requested": False,
            "results_published": False,
        })
        self.db["exam_results"].insert_one({
            "result_id": "RES-101",
            "exam_id": "EXAM101",
            "exam_name": "Mid Semester CSE",
            "subject": "Algorithms",
            "student_id": "STU1025",
            "marks_obtained": 86.0,
            "total_marks": 100.0,
            "percentage": 86.0,
            "grade": "A+",
        })
        self.db["faculty"].insert_one({
            "faculty_id": "FAC101",
            "name": "Dr. Meera Iyer",
            "email": "meera.fac101@nexora.edu",
            "department": "CSE",
            "designation": "Associate Professor",
            "subjects": ["Algorithms", "AI"],
        })
        self.db["research_projects"].insert_one({
            "project_id": "RES-PROJ-1",
            "title": "Autonomous Campus Scheduler",
            "description": "Multi-agent timetabling research project for CSE",
            "department": "CSE",
            "student_id": "STU1025",
            "guide_id": "FAC101",
            "research_area": "Artificial Intelligence",
            "status": "SUBMITTED",
            "progress_percentage": 45.0,
            "progress_notes": "Phase 1 dataset benchmarked",
            "status_history": [{"status": "SUBMITTED", "note": "Created"}],
        })

    # -----------------------------------------------------------------------
    # 1. Auth, Health, Agents Inventory, OpenAPI Schema
    # -----------------------------------------------------------------------

    def test_01_auth_inventory_and_openapi(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "healthy")

        docs = self.client.get("/docs")
        self.assertEqual(docs.status_code, 200)

        schema = app_main.app.openapi()
        route_pairs = [(r.path, tuple(sorted(r.methods or []))) for r in app_main.app.routes if hasattr(r, "methods")]
        self.assertEqual(len(route_pairs), len(set(route_pairs)))
        self.assertIn("/api/auth/login", schema["paths"])
        self.assertIn("/api/orchestrator/run", schema["paths"])

        agents = self.client.get("/api/agents").json()
        self.assertEqual(agents["total_core_agents"], 10)
        self.assertEqual(agents["total_domain_agents"], 8)
        self.assertEqual(agents["total_agents"], 18)

        # Unauthenticated /api/auth/me -> 401
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

        # Bad password -> 401
        bad = self.client.post("/api/auth/login", json={"username": "admin-01", "password": "wrong-password"})
        self.assertEqual(bad.status_code, 401)

        # Prototype user login ignoring spoofed client role
        spoofed = self.client.post(
            "/api/auth/login",
            json={
                "username": "student-01",
                "password": "nexora-dev-2026",
                "role": "SUPER_ADMIN",
                "permissions": ["student:delete"],
            },
        )
        self.assertEqual(spoofed.status_code, 200)
        login_data = spoofed.json()
        self.assertEqual(login_data["user"]["role"], "STUDENT")
        self.assertNotIn("student:delete", login_data["user"]["permissions"])

        me = self.client.get("/api/auth/me", headers=self._auth_header(login_data["access_token"]))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["role"], "STUDENT")

        # MongoDB user record overrides cleanly with salted scrypt hash
        self.db["users"].insert_one({
            "user_id": "db-reg-1",
            "email": "dbreg@nexora.edu",
            "name": "DB Registrar",
            "role": "REGISTRAR",
            "department": "Administration",
            "active": True,
            "password_hash": hash_password("StrongReg#2026"),
        })
        db_login = self.client.post("/api/auth/login", json={"username": "dbreg@nexora.edu", "password": "StrongReg#2026"})
        self.assertEqual(db_login.status_code, 200)
        self.assertEqual(db_login.json()["user"]["role"], "REGISTRAR")

    # -----------------------------------------------------------------------
    # 2. All Eight Domain Modules REST Lifecycle + RBAC + Approval + 404/409/400
    # -----------------------------------------------------------------------

    def test_02_student_module_full_lifecycle(self):
        # Unauthorized & insufficient RBAC
        self.assertEqual(self.client.get("/api/students").status_code, 401)
        self.assertEqual(self.client.get("/api/students", headers=self._auth_header(self.student_token)).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/students",
                headers=self._auth_header(self.student_token),
                json={"student_id": "STU-X", "name": "X", "email": "x@x.com", "department": "CSE", "year": 1},
            ).status_code,
            403,
        )

        # CREATE + Duplicate 409
        payload = {"student_id": "STU2001", "name": "Kiran Rao", "email": "kiran@nexora.edu", "department": "CSE", "year": 2}
        created = self.client.post("/api/students", headers=self._auth_header(self.admin_token), json=payload)
        self.assertEqual(created.status_code, 201)
        dup = self.client.post("/api/students", headers=self._auth_header(self.admin_token), json=payload)
        self.assertEqual(dup.status_code, 409)

        # READ + Year filter + 404 check (and legacy /api/agents/students/{id} requires authentication)
        listed = self.client.get("/api/students?department=CSE&year=2", headers=self._auth_header(self.faculty_token))
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["total"], 1)
        self.assertEqual(self.client.get("/api/students/STU-MISSING", headers=self._auth_header(self.admin_token)).status_code, 404)
        self.assertEqual(self.client.get("/api/agents/students/STU-MISSING").status_code, 401)
        self.assertEqual(
            self.client.get("/api/agents/students/STU-MISSING", headers=self._auth_header(self.admin_token)).status_code,
            404,
        )

        # UPDATE
        upd = self.client.patch("/api/students/STU2001", headers=self._auth_header(self.admin_token), json={"department": "AI&DS", "year": 3})
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["student_id"], "STU2001")
        refetched = self.client.get("/api/students/STU2001", headers=self._auth_header(self.admin_token))
        self.assertEqual(refetched.json()["student"]["department"], "AI&DS")

        # DELETE blocked without approval & blocked for ADMIN lacking student:delete; allowed for REGISTRAR + single-use approval
        no_perm = self.client.delete("/api/students/STU2001", headers=self._auth_header(self.admin_token))
        self.assertEqual(no_perm.status_code, 403)
        no_apr = self.client.delete("/api/students/STU2001", headers=self._auth_header(self.registrar_token))
        self.assertEqual(no_apr.status_code, 403)

        cmd = "Delete student STU2001"
        apr_id = self._create_and_approve(self.registrar_token, cmd)
        deleted = self.client.delete(
            "/api/students/STU2001",
            headers={**self._auth_header(self.registrar_token), "X-Approval-Id": apr_id, "X-Approval-Command": cmd},
        )
        self.assertEqual(deleted.status_code, 200)
        # Approval replay blocked
        replay = self.client.delete(
            "/api/students/STU2001",
            headers={**self._auth_header(self.registrar_token), "X-Approval-Id": apr_id, "X-Approval-Command": cmd},
        )
        self.assertEqual(replay.status_code, 403)

    def test_03_scholarship_module_full_lifecycle(self):
        self._seed_all_modules()
        # Filter by year and department
        res = self.client.get("/api/scholarships?year=2&department=CSE", headers=self._auth_header(self.student_token))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["total"], 1)

        # Duplicate scholarship -> 409
        dup = self.client.post(
            "/api/scholarships",
            headers=self._auth_header(self.admin_token),
            json={"scholarship_id": "SCH2026", "name": "Dup", "description": "Dup", "amount": 1000, "minimum_percentage": 75},
        )
        self.assertEqual(dup.status_code, 409)

        # Student-wide eligibility check (without scholarship_id)
        elig = self.client.post(
            "/api/scholarships/eligibility",
            headers=self._auth_header(self.student_token),
            json={"student_id": "STU1025"},
        )
        self.assertEqual(elig.status_code, 200)
        self.assertEqual(len(elig.json()["eligible_scholarships"]), 1)

        # Apply + duplicate application prevention + student isolation
        app_resp = self.client.post(
            "/api/scholarships/applications",
            headers=self._auth_header(self.admin_token),
            json={"student_id": "STU1025", "scholarship_id": "SCH2026"},
        )
        self.assertEqual(app_resp.status_code, 201)
        app_id = app_resp.json()["application_id"]
        dup_app = self.client.post(
            "/api/scholarships/applications",
            headers=self._auth_header(self.admin_token),
            json={"student_id": "STU1025", "scholarship_id": "SCH2026"},
        )
        self.assertEqual(dup_app.status_code, 409)

        self.assertEqual(
            self.client.get("/api/scholarships/applications?student_id=OTHER", headers=self._auth_header(self.student_token)).status_code,
            403,
        )

        # Status update to APPROVED requires approval
        unapproved = self.client.patch(
            f"/api/scholarships/applications/{app_id}/status",
            headers=self._auth_header(self.admin_token),
            json={"status": "APPROVED"},
        )
        self.assertEqual(unapproved.status_code, 403)
        cmd = f"UPDATE Scholarship Management {app_id}"
        apr_id = self._create_and_approve(self.admin_token, cmd)
        approved = self.client.patch(
            f"/api/scholarships/applications/{app_id}/status",
            headers={**self._auth_header(self.admin_token), "X-Approval-Id": apr_id},
            json={"status": "APPROVED"},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["status"], "APPROVED")

        # Delete scholarship requires approval
        self.assertEqual(self.client.delete("/api/scholarships/SCH2026", headers=self._auth_header(self.dean_token)).status_code, 403)
        reg_cmd = "DELETE Scholarship Management SCH2026"
        apr_req = self.client.post("/api/approvals/create", headers=self._auth_header(self.dean_token), json={"command": reg_cmd})
        apr_del_id = apr_req.json()["approval"]["approval_id"]
        self.client.post(f"/api/approvals/{apr_del_id}/approve", headers=self._auth_header(self.registrar_token), json={"command": reg_cmd})
        deleted = self.client.delete(
            "/api/scholarships/SCH2026",
            headers={**self._auth_header(self.dean_token), "X-Approval-Id": apr_del_id},
        )
        self.assertEqual(deleted.status_code, 200)

    def test_04_attendance_module_full_lifecycle(self):
        self.assertEqual(self.client.get("/api/attendance", headers=self._auth_header(self.student_token)).status_code, 403)
        rec = {"student_id": "STU3001", "student_name": "Dev Patel", "department": "ECE", "attendance_percentage": 64.0}
        created = self.client.post("/api/attendance", headers=self._auth_header(self.faculty_token), json=rec)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.client.post("/api/attendance", headers=self._auth_header(self.faculty_token), json=rec).status_code, 409)

        low = self.client.get("/api/attendance?threshold=75&condition=below", headers=self._auth_header(self.faculty_token))
        self.assertEqual(low.status_code, 200)
        self.assertEqual(low.json()["matching_students"], 1)

        summary = self.client.get("/api/attendance/summary?department=ECE", headers=self._auth_header(self.admin_token))
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.json()["low_attendance_count"], 1)

        one = self.client.get("/api/attendance/STU3001", headers=self._auth_header(self.faculty_token))
        self.assertEqual(one.status_code, 200)
        self.assertAlmostEqual(one.json()["attendance"]["attendance_percentage"], 64.0)
        self.assertEqual(self.client.get("/api/attendance/NO-SUCH", headers=self._auth_header(self.faculty_token)).status_code, 404)

        upd = self.client.patch("/api/attendance/STU3001", headers=self._auth_header(self.faculty_token), json={"attendance_percentage": 90.0})
        self.assertEqual(upd.status_code, 200)
        one_after = self.client.get("/api/attendance/STU3001", headers=self._auth_header(self.faculty_token))
        self.assertEqual(one_after.json()["attendance"]["attendance_percentage"], 90.0)

        self.assertEqual(self.client.delete("/api/attendance/STU3001", headers=self._auth_header(self.dean_token)).status_code, 403)
        cmd = "DELETE Attendance Management STU3001"
        req = self.client.post("/api/approvals/create", headers=self._auth_header(self.dean_token), json={"command": cmd})
        aid = req.json()["approval"]["approval_id"]
        self.client.post(f"/api/approvals/{aid}/approve", headers=self._auth_header(self.registrar_token), json={"command": cmd})
        self.assertEqual(
            self.client.delete("/api/attendance/STU3001", headers={**self._auth_header(self.dean_token), "X-Approval-Id": aid}).status_code,
            200,
        )

    def test_05_admission_module_full_lifecycle(self):
        bad_email = self.client.post(
            "/api/admissions",
            headers=self._auth_header(self.admin_token),
            json={"applicant_name": "Invalid", "email": "not-an-email", "phone": "9876543210", "program": "CSE", "academic_year": "2026-27"},
        )
        self.assertEqual(bad_email.status_code, 400)

        payload = {"applicant_name": "Riya Sen", "email": "riya.sen@example.com", "phone": "9876543210", "program": "BTech CSE", "academic_year": "2026-27"}
        created = self.client.post("/api/admissions", headers=self._auth_header(self.admin_token), json=payload)
        self.assertEqual(created.status_code, 201)
        app_id = created.json()["application_id"]
        self.assertEqual(self.client.post("/api/admissions", headers=self._auth_header(self.admin_token), json=payload).status_code, 409)

        pending = self.client.get("/api/admissions?status=PENDING", headers=self._auth_header(self.coord_token))
        self.assertEqual(pending.status_code, 200)
        self.assertEqual(pending.json()["total"], 1)

        prog = self.client.get(f"/api/admissions/{app_id}/progress", headers=self._auth_header(self.admin_token))
        self.assertEqual(prog.status_code, 200)
        self.assertEqual(prog.json()["status"], "SUBMITTED")
        self.assertEqual(self.client.get("/api/admissions/ADM-NONE", headers=self._auth_header(self.admin_token)).status_code, 404)

        self.assertEqual(
            self.client.patch(f"/api/admissions/{app_id}/status", headers=self._auth_header(self.admin_token), json={"status": "APPROVED"}).status_code,
            403,
        )
        apr_id = self._create_and_approve(self.admin_token, f"UPDATE Admission Management {app_id}")
        upd = self.client.patch(
            f"/api/admissions/{app_id}/status",
            headers={**self._auth_header(self.admin_token), "X-Approval-Id": apr_id},
            json={"status": "APPROVED"},
        )
        self.assertEqual(upd.status_code, 200)

        del_apr = self._create_and_approve(self.registrar_token, f"DELETE Admission Management {app_id}")
        self.assertEqual(
            self.client.delete(f"/api/admissions/{app_id}", headers={**self._auth_header(self.registrar_token), "X-Approval-Id": del_apr}).status_code,
            200,
        )

    def test_06_examination_module_full_lifecycle(self):
        exam_res = self.client.post(
            "/api/examinations",
            headers=self._auth_header(self.admin_token),
            json={"exam_name": "End Sem", "subject": "DBMS", "department": "CSE", "exam_date": "2026-12-01", "total_marks": 100},
        )
        self.assertEqual(exam_res.status_code, 201)
        exam_id = exam_res.json()["exam_id"]

        marks_res = self.client.post(
            "/api/examinations/marks",
            headers=self._auth_header(self.admin_token),
            json={"exam_id": exam_id, "student_id": "STU1025", "marks_obtained": 91.0},
        )
        self.assertEqual(marks_res.status_code, 201)
        self.assertEqual(marks_res.json()["result"]["grade"], "A+")

        # Duplicate marks blocked -> 409
        self.assertEqual(
            self.client.post(
                "/api/examinations/marks",
                headers=self._auth_header(self.admin_token),
                json={"exam_id": exam_id, "student_id": "STU1025", "marks_obtained": 91.0},
            ).status_code,
            409,
        )

        # Stats + Student summary + self-ownership
        stats = self.client.get(f"/api/examinations/{exam_id}/statistics", headers=self._auth_header(self.faculty_token))
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.json()["average_percentage"], 91.0)
        self.assertEqual(self.client.get("/api/examinations/results/OTHER", headers=self._auth_header(self.student_token)).status_code, 403)
        own = self.client.get("/api/examinations/results/STU1025", headers=self._auth_header(self.student_token))
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.json()["average_percentage"], 91.0)

        # Request pub + Publish with approval
        self.assertEqual(self.client.post(f"/api/examinations/{exam_id}/request-publication", headers=self._auth_header(self.admin_token)).status_code, 200)
        self.assertEqual(self.client.post(f"/api/examinations/{exam_id}/publish", headers=self._auth_header(self.admin_token)).status_code, 403)
        pub_apr = self._create_and_approve(self.admin_token, f"UPDATE Examination Management {exam_id}")
        self.assertEqual(
            self.client.post(
                f"/api/examinations/{exam_id}/publish",
                headers={**self._auth_header(self.admin_token), "X-Approval-Id": pub_apr},
            ).status_code,
            200,
        )

        req = self.client.post("/api/approvals/create", headers=self._auth_header(self.dean_token), json={"command": f"DELETE Examination Management {exam_id}"})
        del_aid = req.json()["approval"]["approval_id"]
        self.client.post(f"/api/approvals/{del_aid}/approve", headers=self._auth_header(self.registrar_token), json={"command": f"DELETE Examination Management {exam_id}"})
        self.assertEqual(
            self.client.delete(f"/api/examinations/{exam_id}", headers={**self._auth_header(self.dean_token), "X-Approval-Id": del_aid}).status_code,
            200,
        )

    def test_07_faculty_and_research_modules_full_lifecycle(self):
        # Faculty CRUD
        fac = self.client.post(
            "/api/faculty",
            headers=self._auth_header(self.admin_token),
            json={"name": "Dr. Vikram Nair", "email": "vikram@nexora.edu", "department": "CSE", "designation": "Professor", "subjects": ["OS"]},
        )
        self.assertEqual(fac.status_code, 201)
        fac_id = fac.json()["faculty_id"]
        self.assertEqual(self.client.get("/api/faculty?department=CSE&designation=Professor", headers=self._auth_header(self.faculty_token)).json()["count"], 1)
        self.assertEqual(self.client.get("/api/faculty/FAC-MISSING", headers=self._auth_header(self.admin_token)).status_code, 404)
        self.assertEqual(self.client.patch(f"/api/faculty/{fac_id}", headers=self._auth_header(self.admin_token), json={"designation": "Dean"}).status_code, 200)
        fac_del_cmd = f"Delete faculty {fac_id}"
        fac_del_apr = self._create_and_approve(self.registrar_token, fac_del_cmd)
        self.assertEqual(
            self.client.delete(
                f"/api/faculty/{fac_id}",
                headers={**self._auth_header(self.registrar_token), "X-Approval-Id": fac_del_apr, "X-Approval-Command": fac_del_cmd},
            ).status_code,
            200,
        )

        # Research CRUD + Progress + Approval
        proj = self.client.post(
            "/api/research",
            headers=self._auth_header(self.faculty_token),
            json={"title": "Zero Trust Campus AI", "description": "Security architecture evaluation across workflows", "department": "CSE", "student_id": "STU1025", "guide_id": "FAC101"},
        )
        self.assertEqual(proj.status_code, 201)
        pid = proj.json()["project_id"]
        self.assertEqual(self.client.get("/api/research?status=ONGOING", headers=self._auth_header(self.faculty_token)).json()["count"], 1)
        self.assertEqual(self.client.patch(f"/api/research/{pid}", headers=self._auth_header(self.faculty_token), json={"progress_percentage": 60.0}).status_code, 200)
        self.assertEqual(self.client.get(f"/api/research/{pid}/progress", headers=self._auth_header(self.faculty_token)).json()["progress_percentage"], 60.0)
        self.assertEqual(self.client.post(f"/api/research/{pid}/request-approval", headers=self._auth_header(self.faculty_token)).status_code, 200)
        res_apr = self._create_and_approve(self.admin_token, f"UPDATE Research Management {pid}")
        self.assertEqual(
            self.client.patch(
                f"/api/research/{pid}/status",
                headers={**self._auth_header(self.admin_token), "X-Approval-Id": res_apr},
                json={"status": "APPROVED"},
            ).status_code,
            200,
        )

        req = self.client.post("/api/approvals/create", headers=self._auth_header(self.dean_token), json={"command": f"DELETE Research Management {pid}"})
        del_aid = req.json()["approval"]["approval_id"]
        self.client.post(f"/api/approvals/{del_aid}/approve", headers=self._auth_header(self.registrar_token), json={"command": f"DELETE Research Management {pid}"})
        self.assertEqual(
            self.client.delete(f"/api/research/{pid}", headers={**self._auth_header(self.dean_token), "X-Approval-Id": del_aid}).status_code,
            200,
        )

    def test_08_document_module_and_approved_delete(self):
        # Students cannot upload documents directly -> 403
        self.assertEqual(
            self.client.post(
                "/api/documents/upload",
                headers=self._auth_header(self.student_token),
                files={"file": ("marksheet.txt", b"test", "text/plain")},
                data={"owner_id": "STU1025", "owner_type": "STUDENT", "document_type": "Marksheet"},
            ).status_code,
            403,
        )
        up = self.client.post(
            "/api/documents/upload",
            headers=self._auth_header(self.admin_token),
            files={"file": ("marksheet.txt", b"Student Name: Aarav Sharma\nStudent ID: STU1025\nDepartment: CSE\nMarksheet Score: 92%", "text/plain")},
            data={"owner_id": "STU1025", "owner_type": "STUDENT", "document_type": "Marksheet"},
        )
        self.assertEqual(up.status_code, 200, up.text)
        doc_id = up.json()["document_id"]
        proc = self.client.post(f"/api/documents/{doc_id}/process", headers=self._auth_header(self.admin_token), json={"use_ai": False})
        self.assertEqual(proc.status_code, 200)

        # Student cannot delete; unapproved registrar cannot delete; approved registrar deletes cleanly
        self.assertEqual(self.client.delete(f"/api/documents/{doc_id}", headers=self._auth_header(self.student_token)).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/documents/{doc_id}", headers=self._auth_header(self.registrar_token)).status_code, 403)
        apr_id = self._create_and_approve(self.registrar_token, f"DELETE Document Management {doc_id}")
        deleted = self.client.delete(
            f"/api/documents/{doc_id}",
            headers={**self._auth_header(self.registrar_token), "X-Approval-Id": apr_id},
        )
        self.assertEqual(deleted.status_code, 200)

    # -----------------------------------------------------------------------
    # 3. Natural Language Command Routing + Clarification + Unified /orchestrator/run
    # -----------------------------------------------------------------------

    def test_09_natural_language_commands_all_modules_via_orchestrator(self):
        self._seed_all_modules()

        # Upload sample document for Document Management NL commands
        up = self.client.post(
            "/api/documents/upload",
            headers=self._auth_header(self.admin_token),
            files={"file": ("stu_marksheet.txt", b"Student Name: Aarav Sharma\nStudent ID: STU1025\nDepartment: CSE\nYear: 2\nMarks: 88%", "text/plain")},
            data={"owner_id": "STU1025", "owner_type": "STUDENT", "document_type": "Marksheet"},
        )
        self.assertEqual(up.status_code, 200)
        doc_id = up.json()["document_id"]

        clear_cases = [
            ("Find student STU1025.", "Student Management", None),
            ("Show scholarships available for second-year students.", "Scholarship Management", None),
            ("Check scholarship eligibility for student STU1025.", "Scholarship Management", None),
            ("Show students whose attendance is below 75 percent.", "Attendance Management", None),
            ("Get attendance details for student STU1025.", "Attendance Management", None),
            ("Show pending admission applications.", "Admission Management", None),
            ("Show examination results for student STU1025.", "Examination Management", None),
            ("Calculate the percentage for examination EXAM101.", "Examination Management", None),
            ("Find faculty members in the CSE department.", "Faculty Management", None),
            ("Show faculty profile FAC101.", "Faculty Management", None),
            ("Show ongoing research projects.", "Research Management", None),
            ("Upload and analyze this marksheet.", "Document Management", doc_id),
            ("Extract student information from this PDF.", "Document Management", doc_id),
            ("Check whether the uploaded document is missing required details.", "Document Management", doc_id),
        ]

        for command, expected_module, opt_doc_id in clear_cases:
            body = {"command": command}
            if opt_doc_id:
                body["document_id"] = opt_doc_id
            resp = self.client.post(
                "/api/orchestrator/run",
                headers=self._auth_header(self.admin_token),
                json=body,
            )
            self.assertEqual(resp.status_code, 200, f"{command}: {resp.text}")
            data = resp.json()
            self.assertEqual(data["nlu_result"]["module"], expected_module, command)
            self.assertEqual(data["workflow_status"], "COMPLETED_VERIFIED", f"{command}: {data}")
            self.assertEqual(data["verification_result"]["verification_status"], "VERIFIED", command)

        # Clarification-required commands MUST pause and NEVER execute mutations
        incomplete_cases = [
            "Register a new student named Arun in CSE.",
            "Update the department of student STU1025.",
            "Create an admission application for a new student.",
            "Create a new research project.",
        ]
        for command in incomplete_cases:
            resp = self.client.post(
                "/api/orchestrator/run",
                headers=self._auth_header(self.admin_token),
                json={"command": command},
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["workflow_status"], "NEEDS_CLARIFICATION", command)
            self.assertIsNone(data["execution_result"], command)

    # -----------------------------------------------------------------------
    # 4. Approval Lifecycle + Idempotency + Verification/Gemini/DB/Audit Failures
    # -----------------------------------------------------------------------

    def test_10_orchestrator_approval_idempotency_and_failure_recovery(self):
        self._seed_all_modules()

        # Unauthenticated /api/orchestrator/run -> 401
        self.assertEqual(self.client.post("/api/orchestrator/run", json={"command": "Find student STU1025."}).status_code, 401)

        # HIGH-risk DELETE through /api/orchestrator/run pauses at PENDING_APPROVAL -> approve -> executes & verifies!
        del_cmd = "Delete faculty FAC101"
        first = self.client.post(
            "/api/orchestrator/run",
            headers=self._auth_header(self.registrar_token),
            json={"command": del_cmd, "idempotency_key": "idem-fac-del-1"},
        )
        self.assertEqual(first.status_code, 200)
        first_data = first.json()
        self.assertEqual(first_data["workflow_status"], "PENDING")
        apr_id = first_data["approval_result"]["approval_id"]

        approved = self.client.post(
            f"/api/approvals/{apr_id}/approve",
            headers=self._auth_header(self.dean_token),
            json={"comments": "Approved faculty deletion test", "command": del_cmd},
        )
        self.assertEqual(approved.status_code, 200)

        resumed = self.client.post(
            "/api/orchestrator/run",
            headers=self._auth_header(self.registrar_token),
            json={"command": del_cmd, "approval_id": apr_id, "idempotency_key": "idem-fac-del-1"},
        )
        self.assertEqual(resumed.status_code, 200)
        resumed_data = resumed.json()
        self.assertEqual(resumed_data["workflow_status"], "COMPLETED_VERIFIED")
        self.assertTrue(resumed_data["execution_result"]["approval_consumed"])
        self.assertIsNone(self.db["faculty"].find_one({"faculty_id": "FAC101"}))

        # Approval replay blocked
        replay_exec = self.client.post(
            "/api/orchestrator/run",
            headers=self._auth_header(self.registrar_token),
            json={"command": del_cmd, "approval_id": apr_id, "idempotency_key": "idem-fac-del-1"},
        )
        self.assertEqual(replay_exec.status_code, 200)
        self.assertIn(replay_exec.json()["workflow_status"], {"REJECTED", "BLOCKED", "FAILED"})

        # Idempotency blocks duplicate execution with same key
        first_read = self.client.post(
            "/api/orchestrator/run",
            headers=self._auth_header(self.admin_token),
            json={"command": "Find student STU1025.", "idempotency_key": "idem-stu-read-1"},
        )
        self.assertEqual(first_read.json()["workflow_status"], "COMPLETED_VERIFIED")
        dup_read = self.client.post(
            "/api/orchestrator/run",
            headers=self._auth_header(self.admin_token),
            json={"command": "Find student STU1025.", "idempotency_key": "idem-stu-read-1"},
        )
        self.assertIn(dup_read.json()["workflow_status"], {"BLOCKED", "FAILED"})

        # Gemini 503 transient retry recovery + permanent failure
        attempts = {"count": 0}
        def _flaky_gemini(*args, **kwargs):
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise RuntimeError("503 UNAVAILABLE: transient upstream error")
            return SimpleNamespace(text=_nlu_for_command("Find student STU1025.").model_dump_json())

        with patch("app.agents.nlu_agent.client.models.generate_content", side_effect=_flaky_gemini):
            recovered = analyze_user_command("Find student STU1025.")
        self.assertEqual(recovered.module, "Student Management")
        self.assertEqual(attempts["count"], 3)

        with patch("app.agents.nlu_agent.client.models.generate_content", side_effect=RuntimeError("503 UNAVAILABLE")):
            failed_orch = self.client.post(
                "/api/orchestrator/run",
                headers=self._auth_header(self.admin_token),
                json={"command": "Find student STU1025."},
            )
        self.assertEqual(failed_orch.status_code, 200)
        self.assertEqual(failed_orch.json()["workflow_status"], "FAILED")

        # Audit persistence failure fails closed
        self.db["execution_logs"].fail_on.add("insert_one")
        audit_fail = self.client.post(
            "/api/orchestrator/run",
            headers=self._auth_header(self.admin_token),
            json={"command": "Find student STU1025."},
        )
        self.assertEqual(audit_fail.status_code, 200)
        self.assertNotEqual(audit_fail.json()["workflow_status"], "COMPLETED_VERIFIED")
        self.db["execution_logs"].fail_on.clear()

        # MongoDB connection failure during read verification fails closed
        self.db["students"].fail_on.add("find_one")
        db_fail = self.client.post(
            "/api/orchestrator/run",
            headers=self._auth_header(self.admin_token),
            json={"command": "Find student STU1025."},
        )
        self.assertEqual(db_fail.status_code, 200)
        self.assertIn(db_fail.json()["workflow_status"], {"FAILED", "COMPLETED_UNVERIFIED"})
        self.db["students"].fail_on.clear()


if __name__ == "__main__":
    unittest.main(verbosity=2)

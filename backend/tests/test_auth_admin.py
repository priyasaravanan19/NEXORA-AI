from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import auth as app_auth  # noqa: E402
from app import main as app_main  # noqa: E402
from scripts import create_admin  # noqa: E402
from tests.test_end_to_end_prototype import _MemoryDatabase  # noqa: E402


class TestAdminAuthAndBootstrap(unittest.TestCase):
    def setUp(self):
        self.db = _MemoryDatabase()
        self.client = TestClient(app_main.app)

    def test_password_strength_policy(self):
        # Too short / missing classes / contains email local part / common token
        self.assertTrue(app_auth.validate_password_strength("short"))
        self.assertTrue(app_auth.validate_password_strength("alllowercase123!"))
        self.assertTrue(app_auth.validate_password_strength("ALLUPPERCASE123!"))
        self.assertTrue(app_auth.validate_password_strength("NoDigitsHere!!Aa"))
        self.assertTrue(app_auth.validate_password_strength("NoSpecialChar123Aa"))
        self.assertTrue(
            app_auth.validate_password_strength(
                "AdminPriya#2026Strong",
                username="admin-priya-01",
                email="adminpriya@gmail.com",
            )
        )
        self.assertTrue(app_auth.validate_password_strength("nexora-dev-2026-Strong!1"))
        self.assertTrue(app_auth.validate_password_strength("  LeadingSpace#2026Aa  "))

        # Strong passphrase passes
        self.assertEqual(
            app_auth.validate_password_strength(
                "V3rify!Vault#Nexora94",
                username="admin-priya-01",
                email="adminpriya@gmail.com",
            ),
            [],
        )

    def test_create_admin_account_scrypt_and_duplicate_prevention(self):
        users_col = self.db["users"]
        strong_pw = "V3rify!Vault#Nexora94"

        created = create_admin.create_admin_account(users_col, strong_pw)
        self.assertEqual(created["email"], "adminpriya@gmail.com")
        self.assertEqual(created["role"], "ADMIN")
        self.assertEqual(created["status"], "ACTIVE")
        self.assertTrue(created["active"])

        stored = users_col.find_one({"email": "adminpriya@gmail.com"})
        self.assertIsNotNone(stored)
        self.assertNotIn("password", stored)
        self.assertTrue(stored["password_hash"].startswith("scrypt$"))
        self.assertTrue(app_auth.verify_password(strong_pw, stored["password_hash"]))
        self.assertFalse(app_auth.verify_password("Wrong!Pass#999", stored["password_hash"]))

        # Duplicate email rejected
        with self.assertRaises(FileExistsError):
            create_admin.create_admin_account(users_col, strong_pw)

    def test_login_me_dashboard_and_disabled_prototype_users(self):
        users_col = self.db["users"]
        strong_pw = "V3rify!Vault#Nexora94"
        created = create_admin.create_admin_account(users_col, strong_pw)

        with (
            patch("app.auth.users_collection", users_col),
            patch("app.auth.PROTOTYPE_USERS_DIRECTORY", {}),
            patch.dict(os.environ, {"NEXORA_ENABLE_PROTOTYPE_USERS": "false"}),
            patch("app.agents.student_agent.students_collection", self.db["students"]),
            patch("app.agents.faculty_agent.faculty_collection", self.db["faculty"]),
            patch("app.agents.scholarship_agent.scholarships_collection", self.db["scholarships"]),
            patch("app.agents.scholarship_agent.applications_collection", self.db["scholarship_applications"]),
            patch("app.agents.attendance_agent.attendance_collection", self.db["attendance"]),
            patch("app.agents.admission_agent.admissions_collection", self.db["admission_applications"]),
            patch("app.agents.examination_agent.examinations_collection", self.db["examinations"]),
            patch("app.agents.research_agent.research_collection", self.db["research_projects"]),
            patch("app.agents.document_agent.documents_collection", self.db["documents"]),
            patch("app.agents.approval_agent.database", self.db),
            patch("app.agents.execution_agent.database", self.db),
            patch("app.agents.verification_agent.database", self.db),
        ):
            summary = create_admin.verify_login_and_dashboard(
                self.client,
                email="adminpriya@gmail.com",
                user_id=created["user_id"],
                password=strong_pw,
                expect_prototype_disabled=True,
            )
            self.assertEqual(summary["login_status"], 200)
            self.assertEqual(summary["wrong_password_status"], 401)
            self.assertEqual(summary["me_status"], 200)
            self.assertEqual(summary["me_role"], "ADMIN")
            self.assertEqual(
                summary["dashboard_endpoints_verified"],
                len(create_admin.PROTECTED_DASHBOARD_ENDPOINTS),
            )

            # Inactive status blocks login
            users_col.update_one({"user_id": created["user_id"]}, {"$set": {"status": "INACTIVE"}})
            inactive_resp = self.client.post(
                "/api/auth/login",
                json={"username": "adminpriya@gmail.com", "password": strong_pw},
            )
            self.assertEqual(inactive_resp.status_code, 401)

    def test_set_prototype_users_disabled_preserves_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            original = (
                "MONGODB_URI=mongodb+srv://user:pass@cluster.example.net/test\n"
                "MONGODB_DATABASE=nexora_ai\n"
                "NEXORA_AUTH_SECRET=super-persistent-auth-secret\n"
                "NEXORA_APPROVAL_SECRET=super-persistent-approval-secret\n"
                "NEXORA_DECISION_SECRET=super-persistent-decision-secret\n"
            )
            env_file.write_text(original, encoding="utf-8")

            create_admin.set_prototype_users_disabled(env_file)
            updated = env_file.read_text(encoding="utf-8")
            self.assertIn("NEXORA_ENABLE_PROTOTYPE_USERS=false\n", updated)
            self.assertIn("NEXORA_AUTH_SECRET=super-persistent-auth-secret\n", updated)
            self.assertIn("NEXORA_APPROVAL_SECRET=super-persistent-approval-secret\n", updated)
            self.assertIn("NEXORA_DECISION_SECRET=super-persistent-decision-secret\n", updated)
            self.assertIn("MONGODB_URI=mongodb+srv://user:pass@cluster.example.net/test\n", updated)

            # Idempotent second run when line already exists with true -> replaces cleanly
            env_file.write_text(
                updated.replace("NEXORA_ENABLE_PROTOTYPE_USERS=false", "NEXORA_ENABLE_PROTOTYPE_USERS=true"),
                encoding="utf-8",
            )
            create_admin.set_prototype_users_disabled(env_file)
            updated_twice = env_file.read_text(encoding="utf-8")
            self.assertEqual(updated_twice.count("NEXORA_ENABLE_PROTOTYPE_USERS="), 1)
            self.assertIn("NEXORA_ENABLE_PROTOTYPE_USERS=false\n", updated_twice)


if __name__ == "__main__":
    unittest.main()

"""Interactive CLI to create and verify the first NEXORA AI administrator account.

Usage (from workspace root or backend directory):
    backend\\venv\\Scripts\\python.exe backend\\scripts\\create_admin.py

Security guarantees:
- Prompts interactively using getpass (no terminal echo, no hardcoded password).
- Never logs, prints, or stores plaintext passwords or password hashes.
- Reuses app.auth.hash_password (salted scrypt), verify_password, and existing schema.
- Confirms real MongoDB admin login, /api/auth/me, 401 rejection, and protected
  dashboard routes BEFORE disabling prototype users (NEXORA_ENABLE_PROTOTYPE_USERS=false).
- Preserves all existing persistent signing secrets and credentials in backend/.env.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pymongo
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import auth as app_auth  # noqa: E402
from app import database as app_database  # noqa: E402
from app import main as app_main  # noqa: E402

ADMIN_EMAIL = "adminpriya@gmail.com"
DEFAULT_ADMIN_USER_ID = "admin-priya-01"
DEFAULT_ADMIN_NAME = "Priya Admin"
DEFAULT_ADMIN_DEPARTMENT = "Administration"
ENV_PATH = BACKEND_DIR / ".env"

PROTECTED_DASHBOARD_ENDPOINTS = [
    "/api/students",
    "/api/faculty",
    "/api/scholarships",
    "/api/scholarships/applications",
    "/api/attendance/summary",
    "/api/admissions",
    "/api/examinations",
    "/api/research",
    "/api/documents",
    "/api/approvals/pending",
    "/api/executions",
    "/api/verifications",
    "/api/commands/recent",
]

PRESERVED_SECRET_KEYS = (
    "NEXORA_AUTH_SECRET",
    "NEXORA_APPROVAL_SECRET",
    "NEXORA_DECISION_SECRET",
    "MONGODB_URI",
    "GEMINI_API_KEY",
)


def _ensure_users_indexes(users_col: Any) -> None:
    """Ensure unique indexes on users.user_id and users.email exist."""
    existing_keys: set[tuple[tuple[str, Any], ...]] = set()
    if hasattr(users_col, "index_information"):
        info = users_col.index_information()
        if isinstance(info, dict):
            existing_keys = {
                tuple(tuple(item) for item in val.get("key", []))
                for val in info.values()
                if isinstance(val, dict)
            }
    if (("user_id", 1),) not in existing_keys:
        users_col.create_index([("user_id", 1)], unique=True, name="idx_users_user_id")
    if (("email", 1),) not in existing_keys:
        users_col.create_index([("email", 1)], unique=True, sparse=True, name="idx_users_email")


def generate_unique_user_id(users_col: Any, preferred: str = DEFAULT_ADMIN_USER_ID) -> str:
    """Return preferred user_id if unused, otherwise generate a collision-free ID."""
    candidate = preferred.strip()
    if not users_col.find_one({"user_id": candidate}, {"_id": 1}):
        return candidate
    for _ in range(10):
        generated = f"admin-priya-{secrets.token_hex(4)}"
        if not users_col.find_one({"user_id": generated}, {"_id": 1}):
            return generated
    raise RuntimeError("Unable to generate a unique user_id after multiple attempts.")


def prompt_strong_password(
    email: str,
    user_id: str,
    *,
    prompt_fn: Callable[[str], str] = getpass.getpass,
    max_attempts: int = 5,
) -> str:
    """Interactively prompt for and validate a strong password without echoing."""
    print("\nPassword Policy Requirements:")
    print("  - 12 to 256 characters")
    print("  - At least 1 uppercase letter, 1 lowercase letter, 1 digit, and 1 special character")
    print("  - No leading/trailing whitespace and no email/user ID substrings\n")

    for attempt in range(1, max_attempts + 1):
        try:
            password = prompt_fn(f"Enter password for {email}: ")
        except (KeyboardInterrupt, EOFError) as exc:
            raise RuntimeError("Password entry cancelled by user.") from exc

        issues = app_auth.validate_password_strength(
            password,
            username=user_id,
            email=email,
        )
        if issues:
            print(f"[Attempt {attempt}/{max_attempts}] Password did not meet strength requirements:")
            for issue in issues:
                print(f"  - {issue}")
            continue

        try:
            confirm = prompt_fn("Confirm password: ")
        except (KeyboardInterrupt, EOFError) as exc:
            raise RuntimeError("Password confirmation cancelled by user.") from exc

        if not hmac.compare_digest(password.encode("utf-8"), confirm.encode("utf-8")):
            print(f"[Attempt {attempt}/{max_attempts}] Passwords do not match. Please try again.")
            continue

        return password

    raise RuntimeError("Maximum password entry attempts exceeded. No account was created.")


def create_admin_account(
    users_col: Any,
    password: str,
    *,
    email: str = ADMIN_EMAIL,
    preferred_user_id: str = DEFAULT_ADMIN_USER_ID,
    name: str = DEFAULT_ADMIN_NAME,
    department: str = DEFAULT_ADMIN_DEPARTMENT,
) -> dict[str, Any]:
    """Create and verify the administrator document in MongoDB using salted scrypt."""
    clean_email = email.strip().lower()
    if not clean_email:
        raise ValueError("Administrator email is required.")

    existing = users_col.find_one(
        {"email": clean_email},
        {"_id": 0, "user_id": 1, "email": 1, "role": 1, "status": 1, "active": 1},
    )
    if existing:
        raise FileExistsError(
            f"An account for {clean_email} already exists (user_id={existing.get('user_id')}, "
            f"role={existing.get('role')}). Aborting to prevent duplicate creation."
        )

    user_id = generate_unique_user_id(users_col, preferred=preferred_user_id)
    issues = app_auth.validate_password_strength(password, username=user_id, email=clean_email)
    if issues:
        raise ValueError("; ".join(issues))

    now_iso = datetime.now(timezone.utc).isoformat()
    password_hash = app_auth.hash_password(password)
    doc = {
        "user_id": user_id,
        "email": clean_email,
        "name": name,
        "role": "ADMIN",
        "department": department,
        "status": "ACTIVE",
        "active": True,
        "password_hash": password_hash,
        "created_at": now_iso,
        "updated_at": now_iso,
    }

    try:
        insert_res = users_col.insert_one(doc)
    except pymongo.errors.DuplicateKeyError as exc:
        raise FileExistsError("Duplicate email or user_id rejected by MongoDB unique index.") from exc

    if not getattr(insert_res, "inserted_id", None):
        raise RuntimeError("MongoDB insert_one did not return an inserted_id.")

    stored = users_col.find_one({"user_id": user_id, "email": clean_email}, {"_id": 0})
    if not isinstance(stored, dict):
        raise RuntimeError("Inserted administrator document could not be verified in MongoDB.")
    if "password" in stored:
        raise RuntimeError("Security invariant violated: plaintext password field detected.")
    if stored.get("role") != "ADMIN" or stored.get("status") != "ACTIVE" or stored.get("active") is not True:
        raise RuntimeError("Stored administrator metadata verification failed.")
    stored_hash = str(stored.get("password_hash", ""))
    if not stored_hash.startswith("scrypt$") or not app_auth.verify_password(password, stored_hash):
        raise RuntimeError("Stored scrypt password hash verification failed.")

    return {
        "user_id": stored["user_id"],
        "email": stored["email"],
        "name": stored.get("name"),
        "role": stored["role"],
        "department": stored.get("department"),
        "status": stored["status"],
        "active": stored["active"],
    }


def verify_login_and_dashboard(
    client: TestClient,
    *,
    email: str,
    user_id: str,
    password: str,
    expect_prototype_disabled: bool,
) -> dict[str, Any]:
    """Exercise /api/auth/login, /api/auth/me, 401 rejection, and protected dashboard routes."""
    # 1. Correct email + password login
    login_resp = client.post("/api/auth/login", json={"username": email, "password": password})
    if login_resp.status_code != 200:
        raise AssertionError(f"POST /api/auth/login failed with HTTP {login_resp.status_code}")
    login_data = login_resp.json()
    token = login_data.get("access_token")
    if not token or login_data.get("user", {}).get("role") != "ADMIN":
        raise AssertionError("Login response missing ADMIN role or Bearer token.")

    # 2. Correct user_id + password login
    uid_resp = client.post("/api/auth/login", json={"username": user_id, "password": password})
    if uid_resp.status_code != 200 or uid_resp.json().get("user", {}).get("role") != "ADMIN":
        raise AssertionError(f"Login by user_id failed with HTTP {uid_resp.status_code}")

    # 3. Incorrect password rejection (401)
    wrong_pw = f"Wrong!{secrets.token_hex(8)}"
    bad_resp = client.post("/api/auth/login", json={"username": email, "password": wrong_pw})
    if bad_resp.status_code != 401:
        raise AssertionError(f"Expected 401 for wrong password, got {bad_resp.status_code}")

    # 4. /api/auth/me verification
    headers = {"Authorization": f"Bearer {token}"}
    me_resp = client.get("/api/auth/me", headers=headers)
    if me_resp.status_code != 200:
        raise AssertionError(f"GET /api/auth/me failed with HTTP {me_resp.status_code}")
    me_data = me_resp.json()
    if (
        me_data.get("authenticated") is not True
        or me_data.get("role") != "ADMIN"
        or me_data.get("user_id") != user_id
    ):
        raise AssertionError("/api/auth/me returned unexpected principal metadata.")

    # 5. Unauthenticated protected dashboard endpoints must reject with 401
    for unauth_path in ("/api/auth/me", "/api/students", "/api/approvals/pending", "/api/executions"):
        r_unauth = client.get(unauth_path)
        if r_unauth.status_code != 401:
            raise AssertionError(f"Expected 401 without auth on {unauth_path}, got {r_unauth.status_code}")

    # 6. Authenticated ADMIN protected dashboard access
    checked_endpoints = []
    for path in PROTECTED_DASHBOARD_ENDPOINTS:
        r_authed = client.get(path, headers=headers)
        if r_authed.status_code != 200:
            raise AssertionError(f"Expected 200 for ADMIN on {path}, got {r_authed.status_code}")
        checked_endpoints.append(path)

    # 7. Prototype users check when disabled
    if expect_prototype_disabled:
        proto_pass = os.getenv("NEXORA_DEV_PASSCODE", "nexora-dev-2026")
        for proto_id in ("admin-01", "student-01"):
            r_proto = client.post("/api/auth/login", json={"username": proto_id, "password": proto_pass})
            if r_proto.status_code != 401:
                raise AssertionError(
                    f"Prototype user {proto_id} was not rejected with 401 (got {r_proto.status_code})."
                )

    return {
        "login_status": login_resp.status_code,
        "wrong_password_status": bad_resp.status_code,
        "me_status": me_resp.status_code,
        "me_role": me_data.get("role"),
        "me_user_id": me_data.get("user_id"),
        "me_auth_source": me_data.get("auth_source"),
        "dashboard_endpoints_verified": len(checked_endpoints),
        "prototype_disabled_verified": expect_prototype_disabled,
    }


def _read_env_secret_digests(env_path: Path) -> dict[str, str]:
    """Compute SHA-256 digests of preserved keys without exposing their values."""
    digests: dict[str, str] = {}
    if not env_path.exists():
        return digests
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        clean_key = key.strip()
        if clean_key in PRESERVED_SECRET_KEYS:
            digests[clean_key] = hashlib.sha256(val.encode("utf-8")).hexdigest()
    return digests


def set_prototype_users_disabled(env_path: Path = ENV_PATH) -> None:
    """Set NEXORA_ENABLE_PROTOTYPE_USERS=false in backend/.env while preserving all secrets."""
    if not env_path.exists():
        raise FileNotFoundError(f"Expected backend env file at {env_path}")

    before_digests = _read_env_secret_digests(env_path)
    raw_text = env_path.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in raw_text else "\n"
    lines = raw_text.splitlines()

    updated_lines: list[str] = []
    replaced = False
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("#") and "=" in stripped:
            key, _ = stripped.split("=", 1)
            if key.strip() == "NEXORA_ENABLE_PROTOTYPE_USERS":
                updated_lines.append("NEXORA_ENABLE_PROTOTYPE_USERS=false")
                replaced = True
                continue
        updated_lines.append(line)

    if not replaced:
        if updated_lines and updated_lines[-1].strip() != "":
            updated_lines.append("")
        updated_lines.append("NEXORA_ENABLE_PROTOTYPE_USERS=false")

    env_path.write_text(newline.join(updated_lines) + newline, encoding="utf-8")
    after_digests = _read_env_secret_digests(env_path)
    if before_digests != after_digests:
        raise RuntimeError("Env update safety check failed: secret digest mismatch.")


def _run_fresh_subprocess_verification(email: str, user_id: str, password: str) -> dict[str, Any]:
    """Verify login & disabled prototype directory in a fresh Python process loading backend/.env."""
    child_code = """
import json
import os
import sys
from pathlib import Path
from fastapi.testclient import TestClient

backend_dir = Path(sys.argv[1])
email = sys.argv[2]
user_id = sys.argv[3]
password = sys.stdin.read()

sys.path.insert(0, str(backend_dir))
from app import auth as app_auth
from app import main as app_main
from scripts.create_admin import verify_login_and_dashboard

if os.getenv("NEXORA_ENABLE_PROTOTYPE_USERS", "").strip().lower() != "false":
    raise AssertionError("NEXORA_ENABLE_PROTOTYPE_USERS is not false in fresh environment.")
if app_auth.PROTOTYPE_USERS_DIRECTORY:
    raise AssertionError("PROTOTYPE_USERS_DIRECTORY is not empty when disabled.")

with TestClient(app_main.app) as client:
    summary = verify_login_and_dashboard(
        client,
        email=email,
        user_id=user_id,
        password=password,
        expect_prototype_disabled=True,
    )
print(json.dumps(summary))
"""
    child_env = os.environ.copy()
    child_env.pop("NEXORA_ENABLE_PROTOTYPE_USERS", None)
    proc = subprocess.run(
        [sys.executable, "-c", child_code, str(BACKEND_DIR), email, user_id],
        input=password,
        env=child_env,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        err_tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-8:]
        raise RuntimeError("Fresh process post-toggle verification failed:\n" + "\n".join(err_tail))
    last_line = proc.stdout.strip().splitlines()[-1]
    return json.loads(last_line)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create and verify NEXORA AI first administrator account.")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Verify existing adminpriya@gmail.com account, test endpoints, and ensure prototype auth is disabled.",
    )
    args = parser.parse_args()

    print("=== NEXORA AI First Administrator Setup ===")
    if not app_database.check_database_connection():
        print("ERROR: Could not connect to MongoDB Atlas. Check MONGODB_URI and network connectivity.")
        return 1

    users_col = app_auth.users_collection
    _ensure_users_indexes(users_col)
    print(f"[OK] Connected to MongoDB database '{app_database.database.name}', collection 'users'.")

    password = ""
    try:
        if args.verify_only:
            existing = users_col.find_one(
                {"email": ADMIN_EMAIL},
                {"_id": 0, "user_id": 1, "email": 1, "role": 1, "status": 1, "active": 1},
            )
            if not existing:
                print(f"ERROR: No account found for {ADMIN_EMAIL}. Run without --verify-only first.")
                return 1
            user_id = str(existing["user_id"])
            try:
                password = getpass.getpass(f"Enter existing password for {ADMIN_EMAIL}: ")
            except (KeyboardInterrupt, EOFError) as exc:
                print(f"\nERROR: Password entry cancelled ({exc}).")
                return 1
            if not password:
                print("ERROR: Password cannot be empty.")
                return 1
            account_info = existing
        else:
            existing = users_col.find_one(
                {"email": ADMIN_EMAIL},
                {"_id": 0, "user_id": 1, "role": 1, "status": 1},
            )
            if existing:
                print(
                    f"Account for {ADMIN_EMAIL} already exists (user_id={existing.get('user_id')}, "
                    f"role={existing.get('role')}, status={existing.get('status')}). "
                    "Skipping creation to prevent duplicates. Re-run with --verify-only to test."
                )
                return 1

            planned_uid = generate_unique_user_id(users_col)
            password = prompt_strong_password(ADMIN_EMAIL, planned_uid)
            account_info = create_admin_account(users_col, password, preferred_user_id=planned_uid)
            user_id = account_info["user_id"]
            print(
                f"[OK] Administrator created & verified in MongoDB Atlas: "
                f"user_id={user_id}, email={account_info['email']}, "
                f"role={account_info['role']}, status={account_info['status']}."
            )

        # Phase 1: Confirm real MongoDB administrator login BEFORE disabling prototype auth
        print("[..] Testing POST /api/auth/login, GET /api/auth/me, 401 rejection, and protected dashboard routes...")
        with TestClient(app_main.app) as client:
            pre_summary = verify_login_and_dashboard(
                client,
                email=ADMIN_EMAIL,
                user_id=user_id,
                password=password,
                expect_prototype_disabled=(
                    os.getenv("NEXORA_ENABLE_PROTOTYPE_USERS", "true").strip().lower() != "true"
                ),
            )
        print(
            f"[OK] Pre-toggle verification passed: login=HTTP {pre_summary['login_status']}, "
            f"bad_password=HTTP {pre_summary['wrong_password_status']}, "
            f"/api/auth/me=HTTP {pre_summary['me_status']} (role={pre_summary['me_role']}), "
            f"dashboard_routes={pre_summary['dashboard_endpoints_verified']}/"
            f"{len(PROTECTED_DASHBOARD_ENDPOINTS)} returned HTTP 200."
        )

        # Phase 2: Disable prototype users now that the real admin account is verified
        set_prototype_users_disabled(ENV_PATH)
        print("[OK] Updated backend/.env: NEXORA_ENABLE_PROTOTYPE_USERS=false (all signing secrets preserved).")

        # Phase 3: Verify fresh process loads NEXORA_ENABLE_PROTOTYPE_USERS=false & real admin still works
        print("[..] Verifying fresh backend process with prototype authentication disabled...")
        post_summary = _run_fresh_subprocess_verification(ADMIN_EMAIL, user_id, password)
        print(
            f"[OK] Post-toggle verification passed: prototype_disabled={post_summary['prototype_disabled_verified']}, "
            f"login=HTTP {post_summary['login_status']}, /api/auth/me role={post_summary['me_role']}, "
            f"dashboard_routes={post_summary['dashboard_endpoints_verified']}/{len(PROTECTED_DASHBOARD_ENDPOINTS)} HTTP 200."
        )
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1
    finally:
        password = ""


if __name__ == "__main__":
    raise SystemExit(main())

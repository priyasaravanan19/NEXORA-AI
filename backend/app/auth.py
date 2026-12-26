import hashlib
import hmac
import logging
import os
import secrets
from typing import Any, Optional

import pymongo
from pydantic import BaseModel, ConfigDict, Field

from app.agents.risk_decision_agent import (
    ROLE_PERMISSIONS,
    issue_backend_auth_token,
)
from app.database import database

logger = logging.getLogger(__name__)

users_collection = database["users"]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    username: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=4, max_length=256)


def validate_password_strength(
    password: str,
    *,
    username: Optional[str] = None,
    email: Optional[str] = None,
) -> list[str]:
    """Validate password complexity and return a list of unmet requirements (empty if strong)."""
    errors: list[str] = []
    if not isinstance(password, str) or not password:
        return ["Password cannot be empty."]

    if password != password.strip():
        errors.append("Password must not start or end with whitespace.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in password):
        errors.append("Password must not contain control characters.")
    if len(password) < 12:
        errors.append("Password must be at least 12 characters long.")
    if len(password) > 256:
        errors.append("Password must not exceed 256 characters.")
    if not any(ch.isupper() for ch in password):
        errors.append("Password must contain at least one uppercase letter.")
    if not any(ch.islower() for ch in password):
        errors.append("Password must contain at least one lowercase letter.")
    if not any(ch.isdigit() for ch in password):
        errors.append("Password must contain at least one digit.")
    if not any(not ch.isalnum() and not ch.isspace() for ch in password):
        errors.append("Password must contain at least one special character.")

    lowered = password.lower()
    disallowed_tokens: set[str] = {
        "password",
        "admin123",
        "administrator",
        "nexora-dev-2026",
        "changeme",
        "qwerty123",
    }
    if username and len(username.strip()) >= 3:
        disallowed_tokens.add(username.strip().lower())
    if email and "@" in email:
        clean_email = email.strip().lower()
        disallowed_tokens.add(clean_email)
        local_part = clean_email.split("@", 1)[0]
        if len(local_part) >= 3:
            disallowed_tokens.add(local_part)

    for token in disallowed_tokens:
        if token in lowered:
            errors.append("Password must not contain common words or account identifiers.")
            break

    return errors


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a password with salted scrypt for server-side verification."""
    clean_password = password or ""
    if not clean_password:
        raise ValueError("Password cannot be empty.")
    used_salt = salt or secrets.token_hex(16)
    derived = hashlib.scrypt(
        clean_password.encode("utf-8"),
        salt=used_salt.encode("utf-8"),
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${used_salt}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a salted scrypt hash in constant time."""
    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    _, salt, expected_hex = parts
    try:
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt.encode("utf-8"),
            n=2**14,
            r=8,
            p=1,
            dklen=32,
        )
        return hmac.compare_digest(derived.hex(), expected_hex)
    except Exception:
        return False


def _build_prototype_directory() -> dict[str, dict[str, Any]]:
    """Build server-authoritative prototype user directory (role always server-assigned)."""
    if os.getenv("NEXORA_ENABLE_PROTOTYPE_USERS", "true").strip().lower() != "true":
        return {}

    passcode_default = os.getenv("NEXORA_DEV_PASSCODE", "nexora-dev-2026")
    raw_accounts = [
        ("student-01", "student01@nexora.edu", "Demo Student", "STUDENT", "CSE", os.getenv("NEXORA_STUDENT_PASSCODE", passcode_default)),
        ("faculty-01", "faculty01@nexora.edu", "Demo Faculty", "FACULTY", "CSE", os.getenv("NEXORA_FACULTY_PASSCODE", passcode_default)),
        ("coord-01", "coordinator01@nexora.edu", "Demo Coordinator", "COORDINATOR", "CSE", os.getenv("NEXORA_COORDINATOR_PASSCODE", passcode_default)),
        ("admin-01", "admin01@nexora.edu", "Demo Admin", "ADMIN", "Administration", os.getenv("NEXORA_ADMIN_PASSCODE", passcode_default)),
        ("registrar-01", "registrar01@nexora.edu", "Demo Registrar", "REGISTRAR", "Administration", os.getenv("NEXORA_REGISTRAR_PASSCODE", passcode_default)),
        ("dean-01", "dean01@nexora.edu", "Demo Dean", "DEAN", "Administration", os.getenv("NEXORA_DEAN_PASSCODE", passcode_default)),
    ]
    directory: dict[str, dict[str, Any]] = {}
    for uid, email, name, role, dept, pwd in raw_accounts:
        if role not in ROLE_PERMISSIONS or not pwd:
            continue
        directory[uid] = {
            "user_id": uid,
            "email": email,
            "name": name,
            "role": role,
            "department": dept,
            "active": True,
            "password_hash": hash_password(pwd, salt=f"proto-{uid}"),
            "source": "PROTOTYPE_DIRECTORY",
        }
    return directory


PROTOTYPE_USERS_DIRECTORY = _build_prototype_directory()


def _lookup_user_record(identifier: str) -> Optional[dict[str, Any]]:
    clean_id = (identifier or "").strip()
    if not clean_id:
        return None
    lowered = clean_id.lower()

    # Query MongoDB users directory; keep timeout short when prototype fallback is enabled
    lookup_timeout_s = 5.0 if not PROTOTYPE_USERS_DIRECTORY else 1.5
    try:
        with pymongo.timeout(lookup_timeout_s):
            db_user = users_collection.find_one(
                {"$or": [{"user_id": clean_id}, {"email": lowered}]},
                {"_id": 0},
            )
        if isinstance(db_user, dict):
            return db_user
    except Exception as exc:
        logger.debug("MongoDB user lookup skipped/failed (%s)", type(exc).__name__)

    for proto in PROTOTYPE_USERS_DIRECTORY.values():
        if proto["user_id"].lower() == lowered or proto["email"].lower() == lowered:
            return proto
    return None


def authenticate_user(
    username: str,
    password: str,
    *,
    ttl_seconds: int = 3600,
) -> Optional[dict[str, Any]]:
    """Authenticate credentials against server-side records and mint a signed Bearer JWT."""
    user = _lookup_user_record(username)
    if not user or not user.get("active", True):
        return None
    status_val = str(user.get("status", "ACTIVE")).strip().upper()
    if status_val != "ACTIVE":
        return None

    if not verify_password(password, str(user.get("password_hash", ""))):
        return None

    role = str(user.get("role", "")).strip().upper()
    if role not in ROLE_PERMISSIONS:
        logger.warning("Authenticated user %s has invalid server role %s", user.get("user_id"), role)
        return None

    user_id = str(user["user_id"]).strip()
    token = issue_backend_auth_token(user_id=user_id, role=role, ttl_seconds=ttl_seconds)
    return {
        "success": True,
        "access_token": token,
        "token_type": "bearer",
        "expires_in": int(ttl_seconds),
        "user": {
            "user_id": user_id,
            "name": user.get("name"),
            "email": user.get("email"),
            "role": role,
            "department": user.get("department"),
            "permissions": sorted(ROLE_PERMISSIONS[role]),
        },
    }

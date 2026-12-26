

import re
from datetime import datetime, timezone
from uuid import uuid4

from pymongo.errors import DuplicateKeyError

from app.database import database


# MongoDB collection
faculty_collection = database["faculty"]


def create_faculty(faculty_data: dict):
    """Register a new faculty member."""

    required_fields = [
        "name",
        "email",
        "department",
        "designation"
    ]

    for field in required_fields:
        if (
            not faculty_data.get(field)
            or not str(faculty_data[field]).strip()
        ):
            return {
                "success": False,
                "message": f"{field} is required"
            }

    name = str(faculty_data["name"]).strip()
    email = str(faculty_data["email"]).strip().lower()
    department = str(faculty_data["department"]).strip()
    designation = str(faculty_data["designation"]).strip()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return {
            "success": False,
            "message": "Enter a valid email address"
        }

    faculty_id = f"FAC-{uuid4().hex[:8].upper()}"

    faculty = {
        "faculty_id": faculty_id,
        "name": name,
        "email": email,
        "department": department,
        "designation": designation,
        "subjects": faculty_data.get("subjects", []),
        "created_at": datetime.now(timezone.utc)
    }

    if faculty_collection.find_one({"email": email}, {"_id": 1}):
        return {
            "success": False,
            "message": "Faculty email or ID already exists"
        }

    try:
        faculty_collection.insert_one(faculty)

        return {
            "success": True,
            "message": "Faculty registered successfully",
            "faculty_id": faculty_id
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Faculty email or ID already exists"
        }


def get_faculty(faculty_id: str):
    """Retrieve faculty using Faculty ID."""
    clean_id = (faculty_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "faculty_id is required"}

    faculty = faculty_collection.find_one(
        {"faculty_id": clean_id},
        {"_id": 0}
    )

    if not faculty:
        return {
            "success": False,
            "message": "Faculty member not found"
        }

    return {
        "success": True,
        "faculty": faculty
    }


def search_faculty(
    name=None,
    department=None,
    designation=None
):
    """Search faculty using name, department or designation."""

    query = {}

    if name:
        query["name"] = {
            "$regex": re.escape(name),
            "$options": "i"
        }

    if department:
        query["department"] = {
            "$regex": f"^{re.escape(department)}$",
            "$options": "i"
        }

    if designation:
        query["designation"] = {
            "$regex": re.escape(designation),
            "$options": "i"
        }

    faculty_members = list(
        faculty_collection.find(
            query,
            {"_id": 0}
        ).limit(100)
    )

    return {
        "success": True,
        "count": len(faculty_members),
        "faculty": faculty_members
    }


def update_faculty(faculty_id: str, updates: dict):
    """Update permitted faculty details."""

    allowed_fields = [
        "name",
        "email",
        "department",
        "designation",
        "subjects"
    ]

    clean_updates = {
        key: value
        for key, value in updates.items()
        if key in allowed_fields
    }

    if not clean_updates:
        return {
            "success": False,
            "message": "No valid fields provided for update"
        }

    for field in ["name", "email", "department", "designation"]:
        if field in clean_updates:

            if (
                not isinstance(clean_updates[field], str)
                or not clean_updates[field].strip()
            ):
                return {
                    "success": False,
                    "message": f"{field} cannot be empty"
                }

            clean_updates[field] = clean_updates[field].strip()

    if "email" in clean_updates:

        clean_updates["email"] = clean_updates["email"].lower()

        if not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            clean_updates["email"]
        ):
            return {
                "success": False,
                "message": "Enter a valid email address"
            }

    if "subjects" in clean_updates:

        if (
            not isinstance(clean_updates["subjects"], list)
            or not all(
                isinstance(subject, str) and subject.strip()
                for subject in clean_updates["subjects"]
            )
        ):
            return {
                "success": False,
                "message": "Subjects must be a list of non-empty strings"
            }

        clean_updates["subjects"] = [
            subject.strip()
            for subject in clean_updates["subjects"]
        ]

    clean_updates["updated_at"] = datetime.now(timezone.utc)

    try:
        result = faculty_collection.update_one(
            {"faculty_id": faculty_id},
            {"$set": clean_updates}
        )

        if result.matched_count == 0:
            return {
                "success": False,
                "message": "Faculty member not found"
            }

        return {
            "success": True,
            "message": "Faculty details updated successfully",
            "faculty_id": faculty_id
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Another faculty member already uses this email"
        }


def delete_faculty(faculty_id: str, approved: bool = False):
    """Delete faculty only after an approval check."""
    clean_id = (faculty_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "faculty_id is required"}

    if not approved:
        return {
            "success": False,
            "message": "Faculty deletion requires human approval"
        }

    result = faculty_collection.delete_one(
        {"faculty_id": clean_id}
    )

    if result.deleted_count == 0:
        return {
            "success": False,
            "message": "Faculty member not found"
        }

    return {
        "success": True,
        "message": "Faculty record deleted successfully",
        "faculty_id": clean_id
    }


import re
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.database import database


# MongoDB students collection
students_collection = database["students"]


def register_student(student_data: dict):
    """Register a new student."""

    required_fields = [
        "student_id",
        "name",
        "email",
        "department",
        "year"
    ]

    for field in required_fields:
        if not student_data.get(field):
            return {
                "success": False,
                "message": f"Missing required field: {field}"
            }

    email = student_data["email"].strip().lower()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return {
            "success": False,
            "message": "Invalid email address"
        }

    try:
        student = {
            "student_id": str(student_data["student_id"]).strip(),
            "name": str(student_data["name"]).strip(),
            "email": email,
            "department": str(student_data["department"]).strip(),
            "year": int(student_data["year"]),
            "created_at": datetime.now(timezone.utc)
        }

        if not 1 <= student["year"] <= 6:
            return {
                "success": False,
                "message": "Year must be between 1 and 6"
            }

        if not all([
            student["student_id"],
            student["name"],
            student["department"]
        ]):
            return {
                "success": False,
                "message": "Student fields cannot be empty"
            }

        students_collection.insert_one(student)

        return {
            "success": True,
            "message": "Student registered successfully",
            "student": {
                key: value
                for key, value in student.items()
                if key != "created_at"
            }
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Student already exists"
        }

    except (TypeError, ValueError):
        return {
            "success": False,
            "message": "Invalid student year"
        }


def get_student(student_id: str):
    """Get a student using student ID."""

    student = students_collection.find_one(
        {"student_id": student_id.strip()},
        {"_id": 0}
    )

    if not student:
        return {
            "success": False,
            "message": "Student not found"
        }

    return {
        "success": True,
        "student": student
    }


def search_students(name=None, department=None):
    """Search students by name or department."""

    query = {}

    if name:
        query["name"] = {
            "$regex": re.escape(name.strip()),
            "$options": "i"
        }

    if department:
        query["department"] = {
            "$regex": f"^{re.escape(department.strip())}$",
            "$options": "i"
        }

    students = list(
        students_collection.find(query, {"_id": 0})
    )

    return {
        "success": True,
        "count": len(students),
        "students": students
    }


def update_student(student_id: str, updates: dict):
    """Update permitted student details."""

    allowed_fields = {
        "name",
        "email",
        "department",
        "year"
    }

    if not updates:
        return {
            "success": False,
            "message": "No updates provided"
        }

    if not set(updates).issubset(allowed_fields):
        return {
            "success": False,
            "message": "Invalid update fields"
        }

    if "email" in updates:
        email = str(updates["email"]).strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return {
                "success": False,
                "message": "Invalid email address"
            }

        updates["email"] = email

    if "year" in updates:
        try:
            updates["year"] = int(updates["year"])
            if not 1 <= updates["year"] <= 6:
                raise ValueError
        except (TypeError, ValueError):
            return {
                "success": False,
                "message": "Year must be between 1 and 6"
            }

    for field in ("name", "department"):
        if field in updates:
            updates[field] = str(updates[field]).strip()
            if not updates[field]:
                return {
                    "success": False,
                    "message": f"{field} cannot be empty"
                }

    result = students_collection.update_one(
        {"student_id": student_id.strip()},
        {"$set": updates}
    )

    if result.matched_count == 0:
        return {
            "success": False,
            "message": "Student not found"
        }

    return {
        "success": True,
        "message": "Student updated successfully"
    }

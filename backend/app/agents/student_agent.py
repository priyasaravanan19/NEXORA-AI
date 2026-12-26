
import re
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.database import database

students_collection = database["students"]

_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def register_student(student_data: dict):
    required_fields = [
        "student_id",
        "name",
        "email",
        "department",
        "year"
    ]

    for field in required_fields:
        val = student_data.get(field)
        if val is None or (isinstance(val, str) and not val.strip()):
            return {
                "success": False,
                "message": f"{field} is required"
            }

    student_id = str(student_data["student_id"]).strip()
    name = str(student_data["name"]).strip()
    email = str(student_data["email"]).strip().lower()
    department = str(student_data["department"]).strip()

    if not _EMAIL_RE.fullmatch(email):
        return {
            "success": False,
            "message": "Invalid email address"
        }

    try:
        year = int(student_data["year"])
    except (TypeError, ValueError):
        return {
            "success": False,
            "message": "Invalid student year"
        }

    if not 1 <= year <= 6:
        return {
            "success": False,
            "message": "Year must be between 1 and 6"
        }

    now = datetime.now(timezone.utc)
    doc = {
        "student_id": student_id,
        "name": name,
        "email": email,
        "department": department,
        "year": year,
        "created_at": now,
        "updated_at": now,
    }
    if student_data.get("phone"):
        doc["phone"] = str(student_data["phone"]).strip()
    if student_data.get("percentage") is not None:
        try:
            pct = float(student_data["percentage"])
            if not 0 <= pct <= 100:
                raise ValueError
            doc["percentage"] = pct
        except (TypeError, ValueError):
            return {
                "success": False,
                "message": "Percentage must be between 0 and 100"
            }

    existing = students_collection.find_one(
        {"$or": [{"student_id": student_id}, {"email": email}]},
        {"_id": 1},
    )
    if existing:
        return {
            "success": False,
            "message": "Student ID or email already exists"
        }

    try:
        result = students_collection.insert_one(doc)

        return {
            "success": True,
            "message": "Student registered successfully",
            "student_id": student_id,
            "record_id": str(result.inserted_id)
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Student ID or email already exists"
        }


def parse_academic_year(value) -> int | None:
    """Parse integer or natural-language ordinal academic year (e.g., '2', 'second-year')."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if 1 <= value <= 6 else None
    text = str(value or "").strip().lower()
    if not text:
        return None
    word_map = {
        "first": 1, "1st": 1, "one": 1, "i": 1,
        "second": 2, "2nd": 2, "two": 2, "ii": 2,
        "third": 3, "3rd": 3, "three": 3, "iii": 3,
        "fourth": 4, "4th": 4, "four": 4, "iv": 4,
        "fifth": 5, "5th": 5, "five": 5, "v": 5,
        "sixth": 6, "6th": 6, "six": 6, "vi": 6,
    }
    for word, num in word_map.items():
        if word in re.findall(r"[a-z0-9]+", text):
            return num
    digits = re.search(r"\b([1-6])\b", text)
    return int(digits.group(1)) if digits else None


def get_student(student_id: str):
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required"}

    student = students_collection.find_one(
        {"student_id": clean_id},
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


def search_students(name: str = None, department: str = None, year: int = None):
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

    if year is not None:
        parsed_year = parse_academic_year(year)
        if parsed_year is None:
            return {"success": False, "message": "Invalid student year filter"}
        query["year"] = parsed_year

    results = list(
        students_collection.find(query, {"_id": 0}).limit(100)
    )

    return {
        "success": True,
        "total": len(results),
        "students": results
    }


def update_student(student_id: str, updates: dict):
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required"}

    allowed_fields = {
        "name",
        "email",
        "department",
        "year",
        "phone",
        "percentage",
    }

    safe_updates = {
        key: value
        for key, value in updates.items()
        if key in allowed_fields and value is not None
    }

    if not safe_updates:
        return {
            "success": False,
            "message": "No valid fields provided"
        }

    if "email" in safe_updates:
        email = str(safe_updates["email"]).strip().lower()
        if not _EMAIL_RE.fullmatch(email):
            return {"success": False, "message": "Invalid email address"}
        safe_updates["email"] = email

    if "year" in safe_updates:
        try:
            year = int(safe_updates["year"])
            if not 1 <= year <= 6:
                raise ValueError
            safe_updates["year"] = year
        except (TypeError, ValueError):
            return {"success": False, "message": "Year must be between 1 and 6"}

    if "percentage" in safe_updates:
        try:
            pct = float(safe_updates["percentage"])
            if not 0 <= pct <= 100:
                raise ValueError
            safe_updates["percentage"] = pct
        except (TypeError, ValueError):
            return {"success": False, "message": "Percentage must be between 0 and 100"}

    for field in ("name", "department", "phone"):
        if field in safe_updates:
            cleaned = str(safe_updates[field]).strip()
            if not cleaned:
                return {"success": False, "message": f"{field} cannot be empty"}
            safe_updates[field] = cleaned

    safe_updates["updated_at"] = datetime.now(timezone.utc)

    result = students_collection.update_one(
        {"student_id": clean_id},
        {"$set": safe_updates}
    )

    if result.matched_count == 0:
        return {
            "success": False,
            "message": "Student not found"
        }

    return {
        "success": True,
        "message": "Student updated successfully",
        "student_id": clean_id,
    }


def delete_student(student_id: str, approved: bool = False):
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required"}

    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval required before deletion"
        }

    result = students_collection.delete_one(
        {"student_id": clean_id}
    )

    if result.deleted_count == 0:
        return {
            "success": False,
            "message": "Student not found"
        }

    return {
        "success": True,
        "message": "Student deleted successfully",
        "student_id": clean_id,
    }

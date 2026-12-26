
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pymongo.errors import DuplicateKeyError

from app.database import database


# MongoDB collection
attendance_collection = database["attendance"]

# Unique attendance record per student
attendance_collection.create_index(
    "student_id",
    unique=True
)


class AttendanceRecord(BaseModel):
    student_id: str
    student_name: str
    department: str
    attendance_percentage: float

    @field_validator("attendance_percentage")
    @classmethod
    def validate_attendance(cls, value):
        if not 0 <= value <= 100:
            raise ValueError("Attendance must be between 0 and 100.")
        return value


class AttendanceResult(BaseModel):
    success: bool
    department: str
    threshold: float
    condition: str
    total_records_scanned: int
    matching_students: int
    students: list[AttendanceRecord] = Field(default_factory=list)
    message: str


def add_attendance_record(record: AttendanceRecord):
    """Save an attendance record in MongoDB."""

    attendance_data = record.model_dump()

    if attendance_collection.find_one({"student_id": record.student_id}, {"_id": 1}):
        return {
            "success": False,
            "message": "Attendance record already exists for this student.",
            "student_id": record.student_id
        }

    try:
        attendance_collection.insert_one(attendance_data)

        return {
            "success": True,
            "message": "Attendance record added successfully.",
            "student_id": record.student_id
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Attendance record already exists for this student.",
            "student_id": record.student_id
        }


def get_attendance_record(student_id: str):
    """Retrieve attendance details for a single student."""
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required."}
    record = attendance_collection.find_one({"student_id": clean_id}, {"_id": 0})
    if not record:
        return {"success": False, "message": "Attendance record not found."}
    return {"success": True, "attendance": record}


def get_attendance_records(department: str = None):
    """Retrieve attendance records from MongoDB."""

    query = {}

    if department:
        query["department"] = {
            "$regex": f"^{re.escape(department.strip())}$",
            "$options": "i"
        }

    records = list(attendance_collection.find(query, {"_id": 0}))

    return [
        AttendanceRecord(**record)
        for record in records
    ]


def generate_attendance_summary(department: str = None, low_threshold: float = 75.0):
    """Calculate aggregate attendance percentage and shortage summary."""
    records = get_attendance_records(department)
    total = len(records)
    avg_pct = round(sum(r.attendance_percentage for r in records) / total, 2) if total else 0.0
    low_students = [r.model_dump() for r in records if r.attendance_percentage < low_threshold]
    scope = department.strip() if department else "ALL"
    return {
        "success": True,
        "department": scope,
        "threshold": low_threshold,
        "total_students": total,
        "average_attendance_percentage": avg_pct,
        "low_attendance_count": len(low_students),
        "low_attendance_students": low_students,
        "message": f"Attendance summary for {scope}: {total} records scanned, average={avg_pct}%.",
    }


def update_attendance_record(student_id: str, updates: dict):
    """Update an existing student's attendance record."""
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required."}

    allowed_fields = {"student_name", "department", "attendance_percentage"}
    safe_updates = {
        k: v for k, v in updates.items() if k in allowed_fields and v is not None
    }
    if not safe_updates:
        return {"success": False, "message": "No valid attendance fields provided."}

    for field in ("student_name", "department"):
        if field in safe_updates:
            cleaned = str(safe_updates[field]).strip()
            if not cleaned:
                return {"success": False, "message": f"{field} cannot be empty."}
            safe_updates[field] = cleaned

    if "attendance_percentage" in safe_updates:
        try:
            pct = float(safe_updates["attendance_percentage"])
            if not 0 <= pct <= 100:
                raise ValueError
            safe_updates["attendance_percentage"] = pct
        except (TypeError, ValueError):
            return {"success": False, "message": "Attendance must be between 0 and 100."}

    result = attendance_collection.update_one(
        {"student_id": clean_id},
        {"$set": safe_updates},
    )
    if result.matched_count == 0:
        return {"success": False, "message": "Attendance record not found."}

    return {
        "success": True,
        "message": "Attendance record updated successfully.",
        "student_id": clean_id,
    }


def delete_attendance_record(student_id: str, approved: bool = False):
    """Delete an attendance record only after human approval."""
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required."}
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval required before attendance deletion.",
        }

    result = attendance_collection.delete_one({"student_id": clean_id})
    if result.deleted_count == 0:
        return {"success": False, "message": "Attendance record not found."}

    return {
        "success": True,
        "message": "Attendance record deleted successfully.",
        "student_id": clean_id,
    }


def process_attendance_records(
    records: list[AttendanceRecord],
    department: str | None = None,
    threshold: float = 75.0,
    condition: Literal["below", "above", "equal"] = "below",
) -> AttendanceResult:

    if not 0 <= threshold <= 100:
        raise ValueError("Attendance threshold must be between 0 and 100.")

    clean_dept = department.strip() if isinstance(department, str) and department.strip() else None
    if clean_dept:
        department_records = [
            record for record in records
            if record.department.strip().casefold() == clean_dept.casefold()
        ]
    else:
        department_records = list(records)

    scope_label = clean_dept or "ALL"

    if condition == "below":
        matching = [
            record for record in department_records
            if record.attendance_percentage < threshold
        ]

    elif condition == "above":
        matching = [
            record for record in department_records
            if record.attendance_percentage > threshold
        ]

    elif condition == "equal":
        matching = [
            record for record in department_records
            if record.attendance_percentage == threshold
        ]

    else:
        raise ValueError("Condition must be below, above, or equal.")

    return AttendanceResult(
        success=True,
        department=scope_label,
        threshold=threshold,
        condition=condition,
        total_records_scanned=len(records),
        matching_students=len(matching),
        students=matching,
        message=(
            f"Found {len(matching)} students in {scope_label} "
            f"with attendance {condition} {threshold}%."
        ),
    )


def search_attendance(
    department: str | None = None,
    threshold: float = 75.0,
    condition: Literal["below", "above", "equal"] = "below",
):
    """Retrieve actual records and process attendance."""

    records = get_attendance_records(department)

    return process_attendance_records(
        records=records,
        department=department,
        threshold=threshold,
        condition=condition,
    )

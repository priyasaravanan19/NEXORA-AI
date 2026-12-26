
import re
from datetime import datetime, timezone
from uuid import uuid4

from pymongo.errors import DuplicateKeyError

from app.database import database
from app.agents.student_agent import parse_academic_year, students_collection


# MongoDB collections
scholarships_collection = database["scholarships"]
applications_collection = database["scholarship_applications"]


def create_scholarship(scholarship_data: dict):
    required_fields = [
        "scholarship_id",
        "name",
        "description",
        "amount",
        "minimum_percentage"
    ]

    for field in required_fields:
        if field not in scholarship_data or scholarship_data[field] is None:
            return {
                "success": False,
                "message": f"{field} is required"
            }

    data = scholarship_data.copy()

    if not isinstance(data["scholarship_id"], str):
        return {"success": False, "message": "Scholarship ID must be text"}

    if not isinstance(data["name"], str):
        return {"success": False, "message": "Scholarship name must be text"}

    data["scholarship_id"] = data["scholarship_id"].strip()
    data["name"] = data["name"].strip()

    if not data["scholarship_id"] or not data["name"]:
        return {"success": False, "message": "ID and name cannot be empty"}

    try:
        amount = float(data["amount"])
        percentage = float(data["minimum_percentage"])

        if amount <= 0:
            return {"success": False, "message": "Amount must be greater than zero"}

        if not 0 <= percentage <= 100:
            return {"success": False, "message": "Minimum percentage must be between 0 and 100"}

    except (ValueError, TypeError):
        return {"success": False, "message": "Amount and percentage must be numbers"}

    data["amount"] = amount
    data["minimum_percentage"] = percentage
    if data.get("department"):
        data["department"] = str(data["department"]).strip()
    if data.get("eligible_years") is not None:
        if isinstance(data["eligible_years"], list):
            data["eligible_years"] = [int(y) for y in data["eligible_years"]]
        else:
            data["eligible_years"] = [int(data["eligible_years"])]
    data["created_at"] = datetime.now(timezone.utc)
    data["updated_at"] = datetime.now(timezone.utc)
    data["active"] = True

    if scholarships_collection.find_one({"scholarship_id": data["scholarship_id"]}, {"_id": 1}):
        return {
            "success": False,
            "message": "Scholarship ID already exists"
        }

    try:
        result = scholarships_collection.insert_one(data)

        return {
            "success": True,
            "message": "Scholarship created successfully",
            "scholarship_id": data["scholarship_id"],
            "record_id": str(result.inserted_id)
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Scholarship ID already exists"
        }


def get_scholarship(scholarship_id: str):
    scholarship = scholarships_collection.find_one(
        {"scholarship_id": scholarship_id},
        {"_id": 0}
    )

    if not scholarship:
        return {
            "success": False,
            "message": "Scholarship not found"
        }

    return {
        "success": True,
        "scholarship": scholarship
    }


def search_scholarships(
    name: str = None,
    active: bool = None,
    year: int = None,
    department: str = None,
):
    query: dict = {}

    if name:
        query["name"] = {
            "$regex": re.escape(name.strip()),
            "$options": "i"
        }

    if active is not None:
        query["active"] = active

    if department:
        clean_dept = re.escape(department.strip())
        query.setdefault("$and", []).append(
            {
                "$or": [
                    {"department": {"$regex": f"^{clean_dept}$", "$options": "i"}},
                    {"department": None},
                    {"department": {"$exists": False}},
                ]
            }
        )

    results = list(
        scholarships_collection.find(query, {"_id": 0}).limit(100)
    )
    if year is not None:
        target_year = parse_academic_year(year)
        if target_year is None:
            return {"success": False, "message": "Invalid academic year filter"}
        results = [
            s
            for s in results
            if not s.get("eligible_years") or target_year in s.get("eligible_years", [])
        ]

    return {
        "success": True,
        "total": len(results),
        "scholarships": results
    }


def check_student_eligible_scholarships(student_id: str):
    """Evaluate a student's eligibility across all active scholarships."""
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required"}

    student = students_collection.find_one({"student_id": clean_id}, {"_id": 0})
    if not student:
        return {"success": False, "message": "Student not found"}

    active_scholarships = list(scholarships_collection.find({"active": True}, {"_id": 0}).limit(100))
    student_percentage = student.get("percentage")
    student_year = student.get("year")
    evaluations = []
    for sch in active_scholarships:
        eligible = True
        reasons: list[str] = []
        if sch.get("eligible_years") and student_year not in sch["eligible_years"]:
            eligible = False
            reasons.append(f"Restricted to years {sch['eligible_years']}.")
        if student_percentage is None:
            eligible = False
            reasons.append("Student academic percentage is not available.")
        elif float(student_percentage) < float(sch.get("minimum_percentage", 0)):
            eligible = False
            reasons.append("Below minimum percentage requirement.")
        evaluations.append(
            {
                "scholarship_id": sch.get("scholarship_id"),
                "name": sch.get("name"),
                "amount": sch.get("amount"),
                "minimum_percentage": sch.get("minimum_percentage"),
                "eligible": eligible,
                "reason": "; ".join(reasons) if reasons else "Student meets all scholarship criteria.",
            }
        )

    return {
        "success": True,
        "student_id": clean_id,
        "total_checked": len(evaluations),
        "eligible_scholarships": [e for e in evaluations if e["eligible"]],
        "evaluations": evaluations,
        "message": f"Checked {len(evaluations)} active scholarships for {clean_id}.",
    }


def check_eligibility(student_id: str, scholarship_id: str):
    student = students_collection.find_one(
        {"student_id": student_id}
    )

    if not student:
        return {
            "success": False,
            "message": "Student not found"
        }

    scholarship = scholarships_collection.find_one(
        {"scholarship_id": scholarship_id}
    )

    if not scholarship:
        return {
            "success": False,
            "message": "Scholarship not found"
        }

    if not scholarship.get("active", False):
        return {
            "success": True,
            "eligible": False,
            "reason": "Scholarship is inactive"
        }

    student_percentage = student.get("percentage")

    if student_percentage is None:
        return {
            "success": True,
            "eligible": False,
            "reason": "Student academic percentage is not available"
        }

    try:
        student_percentage = float(student_percentage)

        if not 0 <= student_percentage <= 100:
            raise ValueError

    except (ValueError, TypeError):
        return {
            "success": False,
            "message": "Student academic percentage is invalid"
        }

    minimum = scholarship["minimum_percentage"]
    eligible = student_percentage >= minimum

    return {
        "success": True,
        "student_id": student_id,
        "scholarship_id": scholarship_id,
        "eligible": eligible,
        "student_percentage": student_percentage,
        "minimum_percentage": minimum,
        "reason": (
            "Student meets the academic requirement"
            if eligible
            else "Student does not meet the academic requirement"
        )
    }


def apply_for_scholarship(student_id: str, scholarship_id: str):
    eligibility = check_eligibility(student_id, scholarship_id)

    if not eligibility["success"]:
        return eligibility

    if not eligibility["eligible"]:
        return {
            "success": False,
            "message": eligibility["reason"]
        }

    existing = applications_collection.find_one({
        "student_id": student_id,
        "scholarship_id": scholarship_id
    })

    if existing:
        return {
            "success": False,
            "message": "Student has already applied for this scholarship"
        }

    now = datetime.now(timezone.utc)
    application_id = str(uuid4())

    application = {
        "application_id": application_id,
        "student_id": student_id,
        "scholarship_id": scholarship_id,
        "status": "SUBMITTED",
        "status_history": [
            {
                "status": "SUBMITTED",
                "timestamp": now.isoformat(),
                "note": "Scholarship application submitted.",
            }
        ],
        "submitted_at": now,
        "updated_at": now
    }

    try:
        applications_collection.insert_one(application)

        return {
            "success": True,
            "message": "Scholarship application submitted successfully",
            "application_id": application_id,
            "student_id": student_id,
            "scholarship_id": scholarship_id,
            "status": "SUBMITTED"
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Application already exists"
        }


def search_applications(
    student_id: str = None,
    scholarship_id: str = None,
    status: str = None
):
    query = {}

    if student_id:
        query["student_id"] = student_id

    if scholarship_id:
        query["scholarship_id"] = scholarship_id

    if status:
        query["status"] = status.upper()

    results = list(
        applications_collection.find(query, {"_id": 0}).limit(100)
    )

    return {
        "success": True,
        "total": len(results),
        "applications": results
    }


def get_application(application_id: str):
    clean_id = (application_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "application_id is required"}
    app_doc = applications_collection.find_one({"application_id": clean_id}, {"_id": 0})
    if not app_doc:
        return {"success": False, "message": "Application not found"}
    return {"success": True, "application": app_doc}


def update_application_status(
    application_id: str,
    new_status: str,
    approved: bool = False
):
    allowed_statuses = {
        "UNDER_REVIEW",
        "APPROVED",
        "REJECTED"
    }

    new_status = new_status.strip().upper()

    if new_status not in allowed_statuses:
        return {
            "success": False,
            "message": "Invalid application status"
        }

    if new_status in {"APPROVED", "REJECTED"} and not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval required for this decision"
        }

    existing_app = applications_collection.find_one({"application_id": application_id}, {"_id": 0})
    if not existing_app:
        return {
            "success": False,
            "message": "Application not found"
        }

    now = datetime.now(timezone.utc)
    history = list(existing_app.get("status_history") or [])
    history.append({"status": new_status, "timestamp": now.isoformat()})

    result = applications_collection.update_one(
        {"application_id": application_id},
        {
            "$set": {
                "status": new_status,
                "status_history": history,
                "updated_at": now,
            }
        }
    )

    if result.matched_count == 0:
        return {
            "success": False,
            "message": "Application not found"
        }

    return {
        "success": True,
        "message": "Application status updated",
        "application_id": application_id,
        "status": new_status
    }


def update_scholarship(scholarship_id: str, updates: dict):
    """Update permitted scholarship details."""
    clean_id = (scholarship_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "scholarship_id is required"}

    allowed_fields = {"name", "description", "amount", "minimum_percentage", "active"}
    safe_updates = {
        k: v for k, v in updates.items() if k in allowed_fields and v is not None
    }
    if not safe_updates:
        return {"success": False, "message": "No valid scholarship fields provided"}

    for text_field in ("name", "description"):
        if text_field in safe_updates:
            cleaned = str(safe_updates[text_field]).strip()
            if not cleaned:
                return {"success": False, "message": f"{text_field} cannot be empty"}
            safe_updates[text_field] = cleaned

    if "amount" in safe_updates:
        try:
            amt = float(safe_updates["amount"])
            if amt <= 0:
                raise ValueError
            safe_updates["amount"] = amt
        except (ValueError, TypeError):
            return {"success": False, "message": "Amount must be greater than zero"}

    if "minimum_percentage" in safe_updates:
        try:
            pct = float(safe_updates["minimum_percentage"])
            if not 0 <= pct <= 100:
                raise ValueError
            safe_updates["minimum_percentage"] = pct
        except (ValueError, TypeError):
            return {"success": False, "message": "Minimum percentage must be between 0 and 100"}

    if "active" in safe_updates and not isinstance(safe_updates["active"], bool):
        return {"success": False, "message": "active must be a boolean"}

    safe_updates["updated_at"] = datetime.now(timezone.utc)
    result = scholarships_collection.update_one(
        {"scholarship_id": clean_id},
        {"$set": safe_updates},
    )
    if result.matched_count == 0:
        return {"success": False, "message": "Scholarship not found"}

    return {
        "success": True,
        "message": "Scholarship updated successfully",
        "scholarship_id": clean_id,
    }


def delete_scholarship(scholarship_id: str, approved: bool = False):
    """Delete a scholarship record only after human approval."""
    clean_id = (scholarship_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "scholarship_id is required"}
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval required before scholarship deletion",
        }

    result = scholarships_collection.delete_one({"scholarship_id": clean_id})
    if result.deleted_count == 0:
        return {"success": False, "message": "Scholarship not found"}

    return {
        "success": True,
        "message": "Scholarship deleted successfully",
        "scholarship_id": clean_id,
    }


def delete_application(application_id: str, approved: bool = False):
    """Delete a scholarship application only after human approval."""
    clean_id = (application_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "application_id is required"}
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval required before application deletion",
        }

    result = applications_collection.delete_one({"application_id": clean_id})
    if result.deleted_count == 0:
        return {"success": False, "message": "Application not found"}

    return {
        "success": True,
        "message": "Scholarship application deleted successfully",
        "application_id": clean_id,
    }

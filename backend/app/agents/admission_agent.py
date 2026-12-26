
import re
from datetime import datetime, timezone
from uuid import uuid4

from pymongo.errors import DuplicateKeyError

from app.database import database


# MongoDB collection
admissions_collection = database["admission_applications"]

_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def create_admission(application_data: dict):
    required_fields = [
        "applicant_name",
        "email",
        "phone",
        "program",
        "academic_year"
    ]

    for field in required_fields:
        if not application_data.get(field):
            return {
                "success": False,
                "message": f"{field} is required"
            }

    data = application_data.copy()

    for field in ["applicant_name", "email", "phone", "program", "academic_year"]:
        data[field] = str(data[field]).strip()

    data["email"] = data["email"].lower()

    if not _EMAIL_RE.fullmatch(data["email"]):
        return {"success": False, "message": "Invalid email address"}

    digits = re.sub(r"\D", "", data["phone"])
    if not 7 <= len(digits) <= 15:
        return {"success": False, "message": "Invalid phone number"}

    duplicate = admissions_collection.find_one(
        {
            "email": data["email"],
            "program": data["program"],
            "academic_year": data["academic_year"],
        },
        {"_id": 1},
    )
    if duplicate:
        return {"success": False, "message": "Duplicate admission application already exists for this program and year"}

    application_id = "ADM-" + uuid4().hex[:8].upper()

    now = datetime.now(timezone.utc)

    data.update({
        "application_id": application_id,
        "status": "SUBMITTED",
        "status_history": [
            {
                "status": "SUBMITTED",
                "timestamp": now.isoformat(),
                "note": "Admission application created.",
            }
        ],
        "created_at": now,
        "updated_at": now
    })

    try:
        admissions_collection.insert_one(data)

        return {
            "success": True,
            "message": "Admission application submitted successfully",
            "application_id": application_id,
            "status": "SUBMITTED"
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Admission application already exists"
        }


def get_admission(application_id: str):
    application = admissions_collection.find_one(
        {"application_id": application_id},
        {"_id": 0}
    )

    if not application:
        return {
            "success": False,
            "message": "Admission application not found"
        }

    return {
        "success": True,
        "application": application
    }


def search_admissions(
    applicant_name: str = None,
    program: str = None,
    status: str = None
):
    query = {}

    if applicant_name:
        query["applicant_name"] = {
            "$regex": re.escape(applicant_name.strip()),
            "$options": "i"
        }

    if program:
        query["program"] = {
            "$regex": re.escape(program.strip()),
            "$options": "i"
        }

    if status:
        clean_status = status.strip().upper()
        if clean_status == "PENDING":
            query["status"] = {"$in": ["SUBMITTED", "UNDER_REVIEW"]}
        else:
            query["status"] = clean_status

    applications = list(
        admissions_collection.find(
            query,
            {"_id": 0}
        ).limit(100)
    )

    return {
        "success": True,
        "total": len(applications),
        "applications": applications
    }


def get_admission_progress(application_id: str):
    """Retrieve admission application status and progress history."""
    clean_id = (application_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "application_id is required"}
    app_doc = admissions_collection.find_one({"application_id": clean_id}, {"_id": 0})
    if not app_doc:
        return {"success": False, "message": "Admission application not found"}
    return {
        "success": True,
        "application_id": clean_id,
        "status": app_doc.get("status"),
        "status_history": app_doc.get("status_history", []),
    }


def update_admission_status(
    application_id: str,
    new_status: str,
    approved: bool = False,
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
            "message": "Invalid admission status"
        }

    # Approval and rejection need authenticated human review.
    if new_status in {"APPROVED", "REJECTED"} and not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval is required for this decision"
        }

    existing = admissions_collection.find_one({"application_id": application_id}, {"_id": 0})
    if not existing:
        return {
            "success": False,
            "message": "Admission application not found"
        }

    now = datetime.now(timezone.utc)
    history = list(existing.get("status_history") or [])
    history.append({"status": new_status, "timestamp": now.isoformat()})

    result = admissions_collection.update_one(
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
            "message": "Admission application not found"
        }

    return {
        "success": True,
        "message": "Admission status updated successfully",
        "application_id": application_id,
        "status": new_status
    }


def delete_admission(application_id: str, approved: bool = False):
    """Delete an admission application only after human approval."""
    clean_id = (application_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "application_id is required"}
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval required before admission deletion",
        }

    result = admissions_collection.delete_one({"application_id": clean_id})
    if result.deleted_count == 0:
        return {"success": False, "message": "Admission application not found"}

    return {
        "success": True,
        "message": "Admission application deleted successfully",
        "application_id": clean_id,
    }

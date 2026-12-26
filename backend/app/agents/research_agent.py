
import re
from datetime import datetime, timezone
from uuid import uuid4

from pymongo.errors import DuplicateKeyError

from app.database import database


research_collection = database["research_projects"]


def create_research_project(project_data: dict):
    """Register a new research project."""

    required_fields = [
        "title",
        "description",
        "department",
        "student_id",
        "guide_id"
    ]

    for field in required_fields:
        value = project_data.get(field)

        if not isinstance(value, str) or not value.strip():
            return {
                "success": False,
                "message": f"{field} is required"
            }

    now = datetime.now(timezone.utc)
    project = {
        "project_id": f"RES-{uuid4().hex[:8].upper()}",
        "title": project_data["title"].strip(),
        "description": project_data["description"].strip(),
        "department": project_data["department"].strip(),
        "student_id": project_data["student_id"].strip(),
        "guide_id": project_data["guide_id"].strip(),
        "research_area": project_data.get("research_area", "").strip(),
        "progress_percentage": 0.0,
        "status": "SUBMITTED",
        "status_history": [
            {
                "status": "SUBMITTED",
                "timestamp": now.isoformat(),
                "note": "Research project created.",
            }
        ],
        "created_at": now,
    }

    try:
        research_collection.insert_one(project)

        return {
            "success": True,
            "message": "Research project submitted successfully",
            "project_id": project["project_id"],
            "status": project["status"]
        }

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Research project already exists"
        }


def get_research_project(project_id: str):
    """Retrieve a research project."""

    project = research_collection.find_one(
        {"project_id": project_id},
        {"_id": 0}
    )

    if not project:
        return {
            "success": False,
            "message": "Research project not found"
        }

    return {
        "success": True,
        "project": project
    }


def search_research_projects(
    title=None,
    department=None,
    student_id=None,
    guide_id=None,
    status=None
):
    """Search research projects using filters."""

    query = {}

    if title:
        query["title"] = {
            "$regex": re.escape(title),
            "$options": "i"
        }

    if department:
        query["department"] = department

    if student_id:
        query["student_id"] = student_id

    if guide_id:
        query["guide_id"] = guide_id

    if status:
        clean_status = status.strip().upper()
        if clean_status in {"ONGOING", "ACTIVE", "IN_PROGRESS"}:
            query["status"] = {"$in": ["SUBMITTED", "PENDING_APPROVAL", "UNDER_REVIEW", "APPROVED"]}
        else:
            query["status"] = clean_status

    projects = list(
        research_collection.find(
            query,
            {"_id": 0}
        ).limit(100)
    )

    return {
        "success": True,
        "count": len(projects),
        "projects": projects
    }


def track_research_progress(project_id: str):
    """Retrieve progress metrics and milestone history for a research project."""
    clean_id = (project_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "project_id is required"}
    project = research_collection.find_one({"project_id": clean_id}, {"_id": 0})
    if not project:
        return {"success": False, "message": "Research project not found"}
    return {
        "success": True,
        "project_id": clean_id,
        "status": project.get("status"),
        "progress_percentage": float(project.get("progress_percentage", 0.0)),
        "progress_notes": project.get("progress_notes", ""),
        "status_history": project.get("status_history", []),
    }


def update_research_project(project_id: str, updates: dict):
    """Update permitted research project details."""

    allowed_fields = [
        "title",
        "description",
        "research_area",
        "guide_id",
        "progress_percentage",
        "progress_notes",
    ]

    clean_updates = {
        key: value
        for key, value in updates.items()
        if key in allowed_fields and value is not None
    }

    if not clean_updates:
        return {
            "success": False,
            "message": "No valid update fields provided"
        }

    for field in ["title", "description", "research_area", "guide_id", "progress_notes"]:
        if field in clean_updates:
            value = clean_updates[field]
            if not isinstance(value, str) or not value.strip():
                return {
                    "success": False,
                    "message": f"{field} must be a non-empty string"
                }
            clean_updates[field] = value.strip()

    if "progress_percentage" in clean_updates:
        try:
            prog = float(clean_updates["progress_percentage"])
            if not 0 <= prog <= 100:
                raise ValueError
            clean_updates["progress_percentage"] = round(prog, 2)
        except (TypeError, ValueError):
            return {
                "success": False,
                "message": "progress_percentage must be between 0 and 100"
            }

    clean_updates["updated_at"] = datetime.now(timezone.utc)

    result = research_collection.update_one(
        {"project_id": project_id},
        {"$set": clean_updates}
    )

    if result.matched_count == 0:
        return {
            "success": False,
            "message": "Research project not found"
        }

    return {
        "success": True,
        "message": "Research project updated successfully",
        "project_id": project_id
    }


def request_research_approval(project_id: str):
    """Submit a research project for human approval."""

    project = research_collection.find_one(
        {"project_id": project_id}
    )

    if not project:
        return {
            "success": False,
            "message": "Research project not found"
        }

    if project["status"] != "SUBMITTED":
        return {
            "success": False,
            "message": "Only submitted projects can request approval"
        }

    research_collection.update_one(
        {"project_id": project_id},
        {
            "$set": {
                "status": "PENDING_APPROVAL",
                "approval_requested_at": datetime.now(timezone.utc)
            }
        }
    )

    return {
        "success": True,
        "message": "Research project submitted for human approval",
        "project_id": project_id,
        "status": "PENDING_APPROVAL"
    }


def update_research_status(
    project_id: str,
    new_status: str,
    approved: bool = False,
):
    """Update research project approval status (requires human approval for final decisions)."""
    clean_id = (project_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "project_id is required"}

    allowed_statuses = {"UNDER_REVIEW", "APPROVED", "REJECTED"}
    clean_status = (new_status or "").strip().upper()
    if clean_status not in allowed_statuses:
        return {"success": False, "message": "Invalid research project status"}

    if clean_status in {"APPROVED", "REJECTED"} and not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval is required for this research decision",
        }

    now = datetime.now(timezone.utc)
    existing = research_collection.find_one({"project_id": clean_id}, {"_id": 0})
    if not existing:
        return {"success": False, "message": "Research project not found"}
    history = list(existing.get("status_history") or [])
    history.append({"status": clean_status, "timestamp": now.isoformat()})

    result = research_collection.update_one(
        {"project_id": clean_id},
        {
            "$set": {
                "status": clean_status,
                "status_history": history,
                "updated_at": now,
            }
        },
    )
    if result.matched_count == 0:
        return {"success": False, "message": "Research project not found"}

    return {
        "success": True,
        "message": "Research project status updated successfully",
        "project_id": clean_id,
        "status": clean_status,
    }


def delete_research_project(project_id: str, approved: bool = False):
    """Delete a research project only after human approval."""
    clean_id = (project_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "project_id is required"}
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval required before deleting research project",
        }

    result = research_collection.delete_one({"project_id": clean_id})
    if result.deleted_count == 0:
        return {"success": False, "message": "Research project not found"}

    return {
        "success": True,
        "message": "Research project deleted successfully",
        "project_id": clean_id,
    }

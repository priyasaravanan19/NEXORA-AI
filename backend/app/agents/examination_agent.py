
import re
from datetime import datetime, timezone
from uuid import uuid4
from pymongo.errors import DuplicateKeyError

from app.database import database


examinations_collection = database["examinations"]
results_collection = database["exam_results"]


def calculate_grade(percentage: float):
    if percentage >= 90:
        return "A+"
    elif percentage >= 80:
        return "A"
    elif percentage >= 70:
        return "B"
    elif percentage >= 60:
        return "C"
    elif percentage >= 50:
        return "D"
    else:
        return "F"


def create_examination(exam_data: dict):
    required_fields = [
        "exam_name",
        "subject",
        "department",
        "exam_date",
        "total_marks"
    ]

    for field in required_fields:
        if not exam_data.get(field):
            return {
                "success": False,
                "message": f"{field} is required"
            }

    try:
        total_marks = float(exam_data["total_marks"])

        if total_marks <= 0:
            return {
                "success": False,
                "message": "Total marks must be greater than zero"
            }

        exam_id = f"EXM-{uuid4().hex[:8].upper()}"

        exam = {
            "exam_id": exam_id,
            "exam_name": exam_data["exam_name"].strip(),
            "subject": exam_data["subject"].strip(),
            "department": exam_data["department"].strip(),
            "exam_date": exam_data["exam_date"],
            "total_marks": total_marks,
            "status": "SCHEDULED",
            "created_at": datetime.now(timezone.utc)
        }

        examinations_collection.insert_one(exam)

        return {
            "success": True,
            "message": "Examination scheduled successfully",
            "exam_id": exam_id,
            "status": "SCHEDULED"
        }

    except (ValueError, TypeError):
        return {
            "success": False,
            "message": "Total marks must be a valid number"
        }


def get_examination(exam_id: str):
    exam = examinations_collection.find_one(
        {"exam_id": exam_id},
        {"_id": 0}
    )

    if not exam:
        return {
            "success": False,
            "message": "Examination not found"
        }

    return {
        "success": True,
        "examination": exam
    }


def search_examinations(
    exam_name=None,
    subject=None,
    department=None,
    status=None,
    published=None,
):
    query = {}

    if exam_name:
        query["exam_name"] = {
            "$regex": re.escape(exam_name.strip()),
            "$options": "i"
        }

    if subject:
        query["subject"] = {
            "$regex": re.escape(subject.strip()),
            "$options": "i"
        }

    if department:
        query["department"] = {
            "$regex": f"^{re.escape(department.strip())}$",
            "$options": "i"
        }

    if status:
        query["status"] = status.upper()

    if published is True:
        query["results_published"] = True
    elif published is False:
        query["results_published"] = {"$ne": True}

    exams = list(
        examinations_collection.find(
            query,
            {"_id": 0}
        ).limit(100)
    )

    return {
        "success": True,
        "count": len(exams),
        "examinations": exams
    }


def record_student_marks(
    exam_id: str,
    student_id: str,
    marks_obtained: float
):
    exam = examinations_collection.find_one(
        {"exam_id": exam_id}
    )

    if not exam:
        return {
            "success": False,
            "message": "Examination not found"
        }

    try:
        marks_obtained = float(marks_obtained)
    except (ValueError, TypeError):
        return {
            "success": False,
            "message": "Marks must be a valid number"
        }

    total_marks = float(exam["total_marks"])

    if marks_obtained < 0 or marks_obtained > total_marks:
        return {
            "success": False,
            "message": f"Marks must be between 0 and {total_marks}"
        }

    percentage = (marks_obtained / total_marks) * 100
    grade = calculate_grade(percentage)

    result = {
        "result_id": f"RES-{uuid4().hex[:8].upper()}",
        "exam_id": exam_id,
        "student_id": student_id,
        "marks_obtained": marks_obtained,
        "total_marks": total_marks,
        "percentage": round(percentage, 2),
        "grade": grade,
        "status": "RECORDED",
        "recorded_at": datetime.now(timezone.utc)
    }

    existing_result = results_collection.find_one(
        {"exam_id": exam_id, "student_id": student_id},
        {"_id": 1},
    )
    if existing_result:
        return {
            "success": False,
            "message": "Marks already recorded for this student and examination"
        }

    try:
        results_collection.insert_one(result)

    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Marks already recorded for this student and examination"
        }

    return {
        "success": True,
        "message": "Student marks recorded successfully",
        "result": {
            key: value
            for key, value in result.items()
            if key != "_id"
        }
    }


def get_student_exam_results(student_id: str):
    clean_id = (student_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "student_id is required"}

    results = list(
        results_collection.find(
            {"student_id": clean_id},
            {"_id": 0}
        ).limit(100)
    )
    avg_pct = (
        round(sum(float(r.get("percentage", 0)) for r in results) / len(results), 2)
        if results
        else 0.0
    )

    return {
        "success": True,
        "student_id": clean_id,
        "count": len(results),
        "average_percentage": avg_pct,
        "overall_grade": calculate_grade(avg_pct) if results else None,
        "results": results
    }


def calculate_exam_statistics(exam_id: str):
    """Calculate percentages, grades, and summary statistics for an examination."""
    clean_id = (exam_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "exam_id is required"}

    exam = examinations_collection.find_one({"exam_id": clean_id}, {"_id": 0})
    if not exam:
        return {"success": False, "message": "Examination not found"}

    exam_results = list(results_collection.find({"exam_id": clean_id}, {"_id": 0}).limit(500))
    total_marks = float(exam.get("total_marks") or 100.0)
    computed_rows = []
    for row in exam_results:
        obtained = float(row.get("marks_obtained", 0.0))
        pct = round((obtained / total_marks) * 100.0, 2) if total_marks > 0 else 0.0
        computed_rows.append(
            {
                "result_id": row.get("result_id"),
                "student_id": row.get("student_id"),
                "marks_obtained": obtained,
                "total_marks": total_marks,
                "percentage": pct,
                "grade": calculate_grade(pct),
            }
        )

    percentages = [r["percentage"] for r in computed_rows]
    count = len(computed_rows)
    avg_pct = round(sum(percentages) / count, 2) if count else 0.0
    highest_pct = max(percentages) if count else 0.0
    lowest_pct = min(percentages) if count else 0.0
    pass_count = sum(1 for p in percentages if p >= 50.0)

    return {
        "success": True,
        "exam_id": clean_id,
        "exam_name": exam.get("exam_name"),
        "subject": exam.get("subject"),
        "total_marks": total_marks,
        "total_students": count,
        "average_percentage": avg_pct,
        "highest_percentage": highest_pct,
        "lowest_percentage": lowest_pct,
        "pass_count": pass_count,
        "results": computed_rows,
        "message": f"Calculated examination statistics for {clean_id}: {count} student results, average={avg_pct}%.",
    }


def request_result_publication(exam_id: str):
    exam = examinations_collection.find_one(
        {"exam_id": exam_id}
    )

    if not exam:
        return {
            "success": False,
            "message": "Examination not found"
        }

    examinations_collection.update_one(
        {"exam_id": exam_id},
        {
            "$set": {
                "status": "PENDING_APPROVAL",
                "publication_requested_at": datetime.now(timezone.utc)
            }
        }
    )

    return {
        "success": True,
        "message": "Result publication submitted for human approval",
        "exam_id": exam_id,
        "status": "PENDING_APPROVAL"
    }


def update_examination(exam_id: str, updates: dict):
    """Update permitted examination details."""
    clean_id = (exam_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "exam_id is required"}

    allowed_fields = {"exam_name", "subject", "department", "exam_date", "total_marks"}
    safe_updates = {
        k: v for k, v in updates.items() if k in allowed_fields and v is not None
    }
    if not safe_updates:
        return {"success": False, "message": "No valid examination fields provided"}

    for text_field in ("exam_name", "subject", "department", "exam_date"):
        if text_field in safe_updates:
            cleaned = str(safe_updates[text_field]).strip()
            if not cleaned:
                return {"success": False, "message": f"{text_field} cannot be empty"}
            safe_updates[text_field] = cleaned

    if "total_marks" in safe_updates:
        try:
            tm = float(safe_updates["total_marks"])
            if tm <= 0:
                raise ValueError
            safe_updates["total_marks"] = tm
        except (TypeError, ValueError):
            return {"success": False, "message": "Total marks must be greater than zero"}

    safe_updates["updated_at"] = datetime.now(timezone.utc)
    result = examinations_collection.update_one(
        {"exam_id": clean_id},
        {"$set": safe_updates},
    )
    if result.matched_count == 0:
        return {"success": False, "message": "Examination not found"}

    return {
        "success": True,
        "message": "Examination updated successfully",
        "exam_id": clean_id,
    }


def update_student_marks(
    exam_id: str,
    student_id: str,
    marks_obtained: float,
    approved: bool = False,
):
    """Update an existing student's marks after human approval."""
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval is required to update student marks",
        }

    exam = examinations_collection.find_one({"exam_id": exam_id})
    if not exam:
        return {"success": False, "message": "Examination not found"}

    try:
        marks_val = float(marks_obtained)
    except (ValueError, TypeError):
        return {"success": False, "message": "Marks must be a valid number"}

    total_marks = float(exam["total_marks"])
    if marks_val < 0 or marks_val > total_marks:
        return {
            "success": False,
            "message": f"Marks must be between 0 and {total_marks}",
        }

    percentage = (marks_val / total_marks) * 100
    grade = calculate_grade(percentage)

    res = results_collection.update_one(
        {"exam_id": exam_id, "student_id": student_id},
        {
            "$set": {
                "marks_obtained": marks_val,
                "total_marks": total_marks,
                "percentage": round(percentage, 2),
                "grade": grade,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    if res.matched_count == 0:
        return {
            "success": False,
            "message": "Existing student exam result not found",
        }

    return {
        "success": True,
        "message": "Student marks updated successfully",
        "exam_id": exam_id,
        "student_id": student_id,
        "marks_obtained": marks_val,
        "percentage": round(percentage, 2),
        "grade": grade,
    }


def publish_examination_results(exam_id: str, approved: bool = False):
    """Publish examination results only after human approval."""
    clean_id = (exam_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "exam_id is required"}
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval is required before publishing examination results",
        }

    res = examinations_collection.update_one(
        {"exam_id": clean_id},
        {
            "$set": {
                "status": "PUBLISHED",
                "published_at": datetime.now(timezone.utc),
            }
        },
    )
    if res.matched_count == 0:
        return {"success": False, "message": "Examination not found"}

    return {
        "success": True,
        "message": "Examination results published successfully",
        "exam_id": clean_id,
        "status": "PUBLISHED",
    }


def delete_examination(exam_id: str, approved: bool = False):
    """Delete an examination record only after human approval."""
    clean_id = (exam_id or "").strip()
    if not clean_id:
        return {"success": False, "message": "exam_id is required"}
    if not approved:
        return {
            "success": False,
            "status": "PENDING_APPROVAL",
            "message": "Human approval is required before deleting an examination",
        }

    res = examinations_collection.delete_one({"exam_id": clean_id})
    if res.deleted_count == 0:
        return {"success": False, "message": "Examination not found"}

    return {
        "success": True,
        "message": "Examination deleted successfully",
        "exam_id": clean_id,
    }

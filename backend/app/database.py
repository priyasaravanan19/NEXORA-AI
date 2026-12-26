
import os
import logging

from pymongo import MongoClient
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from backend/.env
BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)
ENV_PATH = os.path.join(BASE_DIR, ".env")

load_dotenv(dotenv_path=ENV_PATH)

# MongoDB configuration
MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DATABASE = os.getenv(
    "MONGODB_DATABASE",
    "nexora_ai"
)

if not MONGODB_URI:
    raise ValueError(
        "MONGODB_URI is missing from backend/.env"
    )

# Create MongoDB client
client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=15000,
    connectTimeoutMS=15000
)

# Select database
database = client[MONGODB_DATABASE]


def check_database_connection():
    """Check MongoDB Atlas connectivity."""
    try:
        client.admin.command("ping")

        logger.info("MongoDB connected successfully!")

        return True

    except Exception:
        logger.exception("MongoDB connection failed!")
        return False


def ensure_database_indexes() -> dict:
    """Create required unique and query indexes across all NEXORA AI collections."""
    specs = [
        ("users", [("user_id", 1)], {"unique": True, "name": "idx_users_user_id"}),
        ("users", [("email", 1)], {"unique": True, "sparse": True, "name": "idx_users_email"}),
        ("students", [("student_id", 1)], {"unique": True, "name": "idx_students_student_id"}),
        ("students", [("email", 1)], {"unique": True, "sparse": True, "name": "idx_students_email"}),
        ("students", [("department", 1), ("year", 1)], {"name": "idx_students_dept_year"}),
        ("scholarships", [("scholarship_id", 1)], {"unique": True, "name": "idx_scholarships_id"}),
        ("scholarships", [("active", 1), ("department", 1)], {"name": "idx_scholarships_active_dept"}),
        ("scholarship_applications", [("application_id", 1)], {"unique": True, "name": "idx_sch_app_id"}),
        ("scholarship_applications", [("student_id", 1), ("scholarship_id", 1)], {"name": "idx_sch_app_student_sch"}),
        ("attendance", [("student_id", 1)], {"unique": True, "name": "idx_attendance_student_id"}),
        ("attendance", [("department", 1), ("attendance_percentage", 1)], {"name": "idx_attendance_dept_pct"}),
        ("admission_applications", [("application_id", 1)], {"unique": True, "name": "idx_admissions_app_id"}),
        ("admission_applications", [("status", 1), ("program", 1)], {"name": "idx_admissions_status_prog"}),
        ("examinations", [("exam_id", 1)], {"unique": True, "name": "idx_exams_exam_id"}),
        ("examinations", [("department", 1), ("results_published", 1)], {"name": "idx_exams_dept_pub"}),
        ("exam_results", [("exam_id", 1), ("student_id", 1)], {"unique": True, "name": "idx_exam_results_pair"}),
        ("exam_results", [("student_id", 1)], {"name": "idx_exam_results_student"}),
        ("faculty", [("faculty_id", 1)], {"unique": True, "name": "idx_faculty_id"}),
        ("faculty", [("email", 1)], {"unique": True, "sparse": True, "name": "idx_faculty_email"}),
        ("faculty", [("department", 1), ("designation", 1)], {"name": "idx_faculty_dept_desig"}),
        ("research_projects", [("project_id", 1)], {"unique": True, "name": "idx_research_project_id"}),
        ("research_projects", [("status", 1), ("department", 1)], {"name": "idx_research_status_dept"}),
        ("documents", [("document_id", 1)], {"unique": True, "name": "idx_documents_id"}),
        ("documents", [("file_hash", 1)], {"name": "idx_documents_hash"}),
        ("documents", [("uploaded_by", 1), ("validation_status", 1)], {"name": "idx_documents_owner_val"}),
        ("document_extractions", [("document_id", 1)], {"name": "idx_doc_ext_doc_id"}),
        ("document_validation_logs", [("document_id", 1), ("timestamp", -1)], {"name": "idx_doc_val_logs"}),
        ("document_processing_logs", [("document_id", 1), ("timestamp", -1)], {"name": "idx_doc_proc_logs"}),
        ("approval_requests", [("approval_id", 1)], {"unique": True, "name": "idx_approval_requests_id"}),
        ("approval_requests", [("command_id", 1), ("status", 1)], {"name": "idx_approval_req_cmd_status"}),
        ("approval_history", [("approval_id", 1), ("timestamp", -1)], {"name": "idx_approval_hist_id_ts"}),
        ("execution_logs", [("execution_id", 1)], {"unique": True, "name": "idx_exec_logs_id"}),
        ("execution_logs", [("command_id", 1), ("module", 1)], {"name": "idx_exec_logs_cmd_mod"}),
        ("execution_idempotency", [("claim_key", 1)], {"unique": True, "name": "idx_exec_claim_key"}),
        ("verification_records", [("verification_id", 1)], {"unique": True, "name": "idx_ver_id"}),
        ("verification_records", [("execution_id", 1)], {"name": "idx_ver_exec_id"}),
        ("risk_assessments", [("assessment_id", 1)], {"sparse": True, "name": "idx_risk_assessment_id"}),
        ("decision_logs", [("decision_id", 1)], {"unique": True, "name": "idx_decision_logs_id"}),
        ("human_approvals", [("approval_id", 1)], {"unique": True, "name": "idx_human_approvals_id"}),
        ("enhanced_authorizations", [("auth_id", 1)], {"sparse": True, "name": "idx_enhanced_auth_id"}),
    ]
    ensured = []
    errors = []
    for coll_name, keys, kwargs in specs:
        try:
            col = database[coll_name]
            target_key = tuple(keys)
            existing_keys = set()
            if hasattr(col, "index_information"):
                info = col.index_information()
                if isinstance(info, dict):
                    existing_keys = {
                        tuple(tuple(item) for item in val.get("key", []))
                        for val in info.values()
                        if isinstance(val, dict)
                    }
            if target_key in existing_keys:
                ensured.append(f"{coll_name}.existing({kwargs.get('name')})")
                continue
            idx_name = col.create_index(keys, **kwargs)
            ensured.append(f"{coll_name}.{idx_name}")
        except Exception as exc:
            logger.warning("Index creation skipped/failed for %s (%s): %s", coll_name, kwargs.get("name"), exc)
            errors.append({"collection": coll_name, "index": kwargs.get("name"), "error": str(exc)})
    return {
        "success": len(errors) == 0,
        "ensured_count": len(ensured),
        "ensured": ensured,
        "errors": errors,
    }


def close_database_connection():
    """Close MongoDB client."""
    client.close()
    logger.info("MongoDB connection closed.")

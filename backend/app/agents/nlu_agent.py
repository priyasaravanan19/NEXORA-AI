
import os
import time
import logging
from enum import Enum
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# Load the backend environment variables
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

if not API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is missing. Check backend/.env"
    )

client = genai.Client(api_key=API_KEY)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# --------------------------------------------------
# MESSAGE CLASSIFICATION
# --------------------------------------------------

class MessageType(str, Enum):
    GREETING = "GREETING"
    CONVERSATION = "CONVERSATION"
    CAPABILITY_QUESTION = "CAPABILITY_QUESTION"
    WORKFLOW_REQUEST = "WORKFLOW_REQUEST"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    NON_EDUCATION_REQUEST = "NON_EDUCATION_REQUEST"


class Entity(BaseModel):
    name: str = Field(
        description="Entity type, such as department, student_id, "
                    "attendance_percentage, academic_year or record_count"
    )
    value: str = Field(
        description="Exact value extracted from the administrator command"
    )


class NLUResult(BaseModel):
    message_type: MessageType

    domain: str = Field(
        description="EDUCATION, NON_EDUCATION or UNCLEAR"
    )

    intent: str = Field(
        description="Short description of what the administrator wants"
    )

    module: Optional[str] = Field(
        default=None,
        description="One of the eight education modules, "
                    "OTHER_EDUCATION, or null"
    )

    requested_actions: list[str] = Field(
        default_factory=list,
        description="Actions requested by the administrator"
    )

    entities: list[Entity] = Field(
        default_factory=list,
        description="Important details extracted from the command"
    )

    missing_information: list[str] = Field(
        default_factory=list,
        description="Information genuinely required to proceed"
    )

    requires_workflow: bool = False

    clarification_question: Optional[str] = None

    assistant_reply: str = Field(
        description="A short, helpful response to the administrator"
    )

    confidence: float = Field(
        ge=0,
        le=1,
        description="Confidence in understanding the command"
    )


# --------------------------------------------------
# NLU SYSTEM INSTRUCTIONS
# --------------------------------------------------

SYSTEM_PROMPT = """
You are the Natural Language Understanding (NLU) Agent
of NEXORA AI.

NEXORA AI is an AI-powered administrative automation
platform for colleges and universities.

YOUR MAIN RESPONSIBILITY:
Understand administrator messages written in natural language.
Extract intent, actions, entities and missing information.
Return accurate structured JSON using the required schema.

SUPPORTED EDUCATION MODULES:

1. Student Management
   Student registration, student records, profile lookup, searching/filtering by department and year, profile updates, student deletion, and student reports.

2. Scholarship Management
   Scholarship creation, listing/searching active scholarships (including by academic year or department), scholarship applications, checking student eligibility (with or without a specific scholarship_id), scholarship document verification, and status updates.

3. Attendance Management
   Attendance recording, single-student attendance lookup (by student_id), attendance shortage detection (e.g., below 75%), department/institution attendance calculation, attendance summaries, updates, and deletion.

4. Admission Management
   Admission applications, retrieving application details and progress, listing pending/under-review applications, admission status updates, validation, and application deletion.

5. Examination Management
   Examination creation, recording/updating marks, retrieving student examination results and grades, calculating examination percentage/statistics for an exam_id, and publishing results.

6. Faculty Management
   Faculty profile creation, faculty lookup (by faculty_id), filtering faculty by department or designation, faculty updates, deletion, and workload reports.

7. Research Management
   Research project creation, listing ongoing/active projects, tracking research progress, submitting for approval, status updates, and project deletion.

8. Document Management
   Document upload, analysis, classification, information extraction (such as student info from marksheets or PDFs), missing-field/required-detail checks, validation, and document management.

CANONICAL REQUESTED_ACTIONS RULE:
Return ONE single concise canonical snake_case action in `requested_actions` per command.
Never return multiple redundant verbs like ["lookup", "search"] or ["list", "filter"], and never return verbose full-sentence strings.
Use these exact canonical action names whenever applicable:
- Student Management: register_student, get_student, search_students, update_student, delete_student
- Scholarship Management: create_scholarship, search_scholarships, get_scholarship, check_eligibility, apply_for_scholarship, update_application_status, delete_scholarship
- Attendance Management: add_attendance_record, get_attendance, search_attendance, generate_attendance_summary, update_attendance, delete_attendance
- Admission Management: create_admission, get_admission, search_admissions, update_admission_status, delete_admission
- Examination Management: create_examination, get_examination, search_examinations, record_marks, show_results, calculate_percentage, request_publication, publish_results, delete_examination
- Faculty Management: create_faculty, get_faculty, search_faculty, update_faculty, delete_faculty
- Research Management: create_research_project, get_research_project, search_research_projects, track_research_progress, update_research_project, request_research_approval, update_research_status, delete_research_project
- Document Management: analyze_document, extract_student_information, check_missing_details, search_documents, get_document, delete_document

CANONICAL ENTITY NAMES TO EXTRACT WHEN PRESENT:
Use clear, consistent lowercase snake_case entity names whenever values appear in the command:
- student_id (e.g., STU1025)
- faculty_id (e.g., FAC101)
- exam_id (e.g., EXAM101)
- scholarship_id, application_id, project_id, document_id
- student_name or name (e.g., Arun)
- department (e.g., CSE, ECE)
- year or academic_year (convert words like "second-year" -> "2", "first year" -> "1")
- designation (e.g., Professor, Assistant Professor)
- attendance_percentage or threshold (e.g., 75)
- status (e.g., PENDING, ONGOING, APPROVED, REJECTED, UNDER_REVIEW)
- document_type (e.g., Marksheet, Scholarship Application, Research Proposal)

IMPORTANT UNDERSTANDING RULES:

1. Understand the meaning of the entire message.
   Do not depend on exact keywords.

2. Recognize different ways of expressing the same task.
   For example:
   - Show students below 75% attendance.
   - Find students whose attendance is less than 75%.
   - List students with attendance shortages.
   These express an attendance-related request.

3. Understand bulk and read/analytics operations.
   Examples:
   - Show scholarships available for second-year students.
   - Check scholarship eligibility for student STU1025.
   - Show students whose attendance is below 75 percent.
   - Get attendance details for student STU1025.
   - Show pending admission applications.
   - Show examination results for student STU1025.
   - Calculate the percentage for examination EXAM101.
   - Find faculty members in the CSE department.
   - Show faculty profile FAC101.
   - Show ongoing research projects.
   All of these READ / check / calculation commands have sufficient information and should set requires_workflow=true and message_type=WORKFLOW_REQUEST.
   Similarly, Document Management analysis commands such as:
   - Upload and analyze this marksheet.
   - Extract student information from this PDF.
   - Check whether the uploaded document is missing required details.
   refer to a document being uploaded or provided in workflow state, so classify them as WORKFLOW_REQUEST in Document Management with requires_workflow=true (do not ask for clarification unless the request itself is contradictory).

4. Extract all explicitly provided information:
   student IDs, faculty IDs, exam IDs, project IDs, document IDs, departments, academic years, percentages, dates, statuses, document types, and names.

5. Never invent entities, values, eligibility rules,
   student records or administrative results.

6. Do not assume scholarship or admission eligibility criteria.
   When checking eligibility for a student (even without specifying a scholarship ID), route to Scholarship Management so the backend can evaluate against configured institutional scholarship records.

7. Ask for clarification (message_type=NEEDS_CLARIFICATION, requires_workflow=false, populate missing_information and clarification_question) when essential parameters required to perform a CREATE, UPDATE, or targeted operation are genuinely missing and cannot be queried:
   - Example: "Find eligible students." -> ask which scholarship program or criteria should be evaluated.
   - Example: "Register a new student named Arun in CSE." -> ask for missing student_id, email, and academic year.
   - Example: "Update the department of student STU1025." -> ask which new department should replace the current one.
   - Example: "Create an admission application for a new student." -> ask for applicant name, email, phone, program, and academic year.
   - Example: "Create a new research project." -> ask for project title, principal investigator, department, and research domain.

8. Do not ask unnecessary questions when a query or lookup command already contains sufficient information (e.g., "Find student STU1025", "Show faculty profile FAC101", "Show ongoing research projects", "Show pending admission applications", "Calculate the percentage for examination EXAM101").

9. A request about a college task outside the eight modules
   should have domain EDUCATION and module OTHER_EDUCATION.
   It must not be treated as a supported workflow.

10. An unrelated request such as booking a flight or ordering
    food should be NON_EDUCATION_REQUEST.

11. A greeting should be GREETING.

12. A normal conversation should be CONVERSATION.

13. Questions about what NEXORA AI can do should be
    CAPABILITY_QUESTION.

14. A clear supported educational task should be
    WORKFLOW_REQUEST.

15. An educational task that needs essential details should be
    NEEDS_CLARIFICATION.

16. Do not execute commands.
    Do not access databases.
    Do not claim that records were analysed.
    Do not claim that an operation was completed.

17. Capability Validation is handled by a separate agent.
    Do not claim that a request is authorized or approved.

WORKFLOW RULE:

Set requires_workflow to true only when the message is
a sufficiently clear educational administrative task
belonging to one of the eight supported modules.

For greetings, conversations, capability questions,
unrelated requests and clarification-needed messages,
set requires_workflow to false.

RESPONSE RULE:

Return a concise, professional assistant_reply.
For clarification, ask one clear question.
For unrelated requests, explain that NEXORA AI focuses
on educational administration.
For capability questions, describe the relevant capabilities.

Return only the structured response matching the schema.
"""


# --------------------------------------------------
# ANALYSE ADMINISTRATOR COMMAND
# --------------------------------------------------

def _is_transient_gemini_error(exc: Exception) -> bool:
    msg = f"{type(exc).__name__} {exc}".lower()
    transient_markers = (
        "503",
        "unavailable",
        "429",
        "resource_exhausted",
        "timeout",
        "timed out",
        "deadline",
        "connecterror",
        "getaddrinfo",
        "connection reset",
    )
    return any(marker in msg for marker in transient_markers)


def analyze_user_command(command: str) -> NLUResult:

    command = command.strip()

    if not command:
        raise ValueError("Command cannot be empty.")

    if len(command) > 5000:
        raise ValueError("Command is too long. Maximum is 5000 characters.")

    max_retries = max(0, int(os.getenv("NLU_GEMINI_MAX_RETRIES", "2")))
    backoff_seconds = max(0.0, float(os.getenv("NLU_GEMINI_RETRY_BACKOFF_SECONDS", "0.4")))

    response = None
    last_exc: Optional[Exception] = None

    for attempt in range(max_retries + 1):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=command,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=NLUResult,
                    temperature=0.1,
                ),
            )
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries and _is_transient_gemini_error(exc):
                logger.warning(
                    "Transient Gemini error in NLU Agent (attempt %s/%s): %s",
                    attempt + 1,
                    max_retries + 1,
                    type(exc).__name__,
                )
                err_lower = str(exc).lower()
                if "429" in err_lower or "resource_exhausted" in err_lower:
                    time.sleep(float(os.getenv("NLU_GEMINI_RATE_LIMIT_SLEEP_SECONDS", "5.0")))
                elif backoff_seconds > 0:
                    time.sleep(backoff_seconds * (attempt + 1))
                continue
            logger.exception("NLU Agent analysis failed.")
            raise

    if last_exc is not None:
        raise last_exc

    try:
        if not response or not response.text:
            raise ValueError("Gemini returned an empty response.")

        result = NLUResult.model_validate_json(response.text)

        # Enforce workflow restrictions independently
        if result.message_type != MessageType.WORKFLOW_REQUEST:
            result.requires_workflow = False

        if result.domain != "EDUCATION":
            result.requires_workflow = False

        if result.module == "OTHER_EDUCATION":
            result.requires_workflow = False

        if result.missing_information:
            result.requires_workflow = False

        if result.message_type == MessageType.NEEDS_CLARIFICATION:
            result.requires_workflow = False

        logger.info(
            "NLU analysis completed: type=%s module=%s",
            result.message_type.value,
            result.module,
        )

        return result

    except Exception:
        logger.exception("NLU Agent response validation failed.")
        raise

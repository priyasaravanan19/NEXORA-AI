
from enum import Enum
from pydantic import BaseModel, Field

from app.agents.nlu_agent import NLUResult


class TaskStatus(str, Enum):
    PENDING = "PENDING"


class PlannedTask(BaseModel):
    step: int
    task_id: str
    description: str
    assigned_agent: str
    status: TaskStatus = TaskStatus.PENDING


class PlanningResult(BaseModel):
    success: bool
    module: str
    original_intent: str
    total_steps: int
    tasks: list[PlannedTask] = Field(default_factory=list)
    next_step: str


AGENT_MAPPING = {
    "Student Management": "Student Agent",
    "Scholarship Management": "Scholarship Agent",
    "Attendance Management": "Attendance Agent",
    "Admission Management": "Admission Agent",
    "Examination Management": "Examination Agent",
    "Faculty Management": "Faculty Agent",
    "Research Management": "Research Agent",
    "Document Management": "Document Agent",
}


def create_execution_plan(nlu_result: NLUResult) -> PlanningResult:

    if not nlu_result.requires_workflow:
        raise ValueError("This command is not ready for workflow planning.")

    if nlu_result.module not in AGENT_MAPPING:
        raise ValueError("Unsupported module for planning.")

    specialized_agent = AGENT_MAPPING[nlu_result.module]

    tasks = [
        PlannedTask(
            step=1,
            task_id="UNDERSTAND_REQUEST",
            description="Review the administrator's request and extracted information.",
            assigned_agent="Planning Agent",
        ),
        PlannedTask(
            step=2,
            task_id="RETRIEVE_RECORDS",
            description=f"Identify and retrieve relevant {nlu_result.module} records.",
            assigned_agent=specialized_agent,
        ),
        PlannedTask(
            step=3,
            task_id="PROCESS_REQUEST",
            description="Apply the requested filters, checks, and processing rules.",
            assigned_agent=specialized_agent,
        ),
        PlannedTask(
            step=4,
            task_id="PREPARE_RESULTS",
            description="Prepare the results with supporting information.",
            assigned_agent=specialized_agent,
        ),
        PlannedTask(
            step=5,
            task_id="RISK_REVIEW",
            description="Review the proposed results for missing data and inconsistencies.",
            assigned_agent="Risk & Decision Agent",
        ),
    ]

    return PlanningResult(
        success=True,
        module=nlu_result.module,
        original_intent=nlu_result.intent,
        total_steps=len(tasks),
        tasks=tasks,
        next_step="SEND_TO_RISK_AND_DECISION_AGENT",
    )

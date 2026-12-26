import logging
from app.agents.nlu_agent import NLUResult, MessageType
from enum import Enum

from pydantic import BaseModel
from app.agents.nlu_agent import NLUResult, MessageType


# The eight supported NEXORA AI modules
SUPPORTED_MODULES = {
    "Student Management",
    "Scholarship Management",
    "Attendance Management",
    "Admission Management",
    "Examination Management",
    "Faculty Management",
    "Research Management",
    "Document Management",
}


class CapabilityStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"


class CapabilityResult(BaseModel):
    status: CapabilityStatus
    supported: bool
    module: str | None = None
    reason: str
    next_step: str
    assistant_reply: str


def validate_capability(nlu_result: NLUResult) -> CapabilityResult:

    # Greetings and normal conversations do not create workflows
    if nlu_result.message_type in {
        MessageType.GREETING,
        MessageType.CONVERSATION,
        MessageType.CAPABILITY_QUESTION,
    }:
        return CapabilityResult(
            status=CapabilityStatus.SUPPORTED,
            supported=False,
            reason="This message does not require an administrative workflow.",
            next_step="RESPOND_TO_USER",
            assistant_reply=nlu_result.assistant_reply,
        )

    # Reject unrelated domains
    if nlu_result.domain != "EDUCATION":
        return CapabilityResult(
            status=CapabilityStatus.UNSUPPORTED,
            supported=False,
            reason="The request is outside educational administration.",
            next_step="STOP_WORKFLOW",
            assistant_reply=(
                "NEXORA AI supports educational administrative tasks. "
                "This request is outside its supported capabilities."
            ),
        )

    # Reject educational modules not yet implemented
    if nlu_result.module not in SUPPORTED_MODULES:
        return CapabilityResult(
            status=CapabilityStatus.UNSUPPORTED,
            supported=False,
            module=nlu_result.module,
            reason="This educational module is not currently supported.",
            next_step="STOP_WORKFLOW",
            assistant_reply=(
                "This educational task is not currently supported "
                "by NEXORA AI. Please use one of its eight available modules."
            ),
        )

    # Do not proceed if NLU identified missing information
    if (
        nlu_result.message_type == MessageType.NEEDS_CLARIFICATION
        or nlu_result.missing_information
        or not nlu_result.requires_workflow
    ):
        return CapabilityResult(
            status=CapabilityStatus.NEEDS_CLARIFICATION,
            supported=False,
            module=nlu_result.module,
            reason="The request needs additional information before planning.",
            next_step="ASK_FOR_CLARIFICATION",
            assistant_reply=(
                nlu_result.clarification_question
                or nlu_result.assistant_reply
            ),
        )

    # Only a clear request in one of the eight modules can proceed
    if nlu_result.message_type == MessageType.WORKFLOW_REQUEST:
        return CapabilityResult(
            status=CapabilityStatus.SUPPORTED,
            supported=True,
            module=nlu_result.module,
            reason="The requested module is supported by NEXORA AI.",
            next_step="SEND_TO_PLANNING_AGENT",
            assistant_reply=(
                "Your request is supported. It can proceed to workflow planning."
            ),
        )

    # Default safe rejection
    return CapabilityResult(
        status=CapabilityStatus.UNSUPPORTED,
        supported=False,
        module=nlu_result.module,
        reason="The request cannot be validated for workflow execution.",
        next_step="STOP_WORKFLOW",
        assistant_reply=(
            "I could not validate this request as a supported workflow."
        ),
    )

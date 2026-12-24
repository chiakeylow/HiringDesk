import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.auth import current_hr_actor
from app.core.database import get_session
from app.core.errors import ErrorResponse
from app.llm.gateway import LlmGateway, get_gateway
from app.modules.assessments.schemas import QuestionEdit
from app.modules.jobs import approval, service
from app.modules.jobs.schemas import (
    ApprovalSettings,
    ApprovalView,
    JobSummary,
    JobView,
    SendMessageRequest,
)

DbSession = Annotated[Session, Depends(get_session)]
Actor = Annotated[str, Depends(current_hr_actor)]
Gateway = Annotated[LlmGateway, Depends(get_gateway)]

_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Not logged in."},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    400: {"model": ErrorResponse, "description": "A rule was broken; the message says which."},
    503: {"model": ErrorResponse, "description": "The LLM did not answer."},
}

# Every job route is for HR only.
router = APIRouter(
    prefix="/jobs", tags=["jobs"], dependencies=[Depends(current_hr_actor)], responses=_ERRORS
)


@router.get("")
def list_jobs(session: DbSession) -> list[JobSummary]:
    return approval.list_jobs(session)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_job(session: DbSession, actor: Actor) -> JobView:
    return service.create_job(session, actor=actor)


@router.get("/{job_id}")
def get_job(job_id: uuid.UUID, session: DbSession) -> JobView:
    return service.get_job(session, job_id)


@router.post("/{job_id}/messages")
def send_message(
    job_id: uuid.UUID, body: SendMessageRequest, session: DbSession, gateway: Gateway, actor: Actor
) -> JobView:
    return service.send_message(session, gateway, job_id, body.text, actor=actor)


@router.post("/{job_id}/finish-describing")
def finish_describing(
    job_id: uuid.UUID, session: DbSession, gateway: Gateway, actor: Actor
) -> ApprovalView:
    return approval.finish_describing(session, gateway, job_id, actor=actor)


@router.get("/{job_id}/approval")
def get_approval(job_id: uuid.UUID, session: DbSession) -> ApprovalView:
    return approval.approval_view(session, job_id)


@router.put("/{job_id}/approval")
def save_settings(
    job_id: uuid.UUID, body: ApprovalSettings, session: DbSession, actor: Actor
) -> ApprovalView:
    return approval.save_settings(session, job_id, body, actor=actor)


@router.put("/{job_id}/questions/{question_id}")
def edit_question(
    job_id: uuid.UUID, question_id: uuid.UUID, body: QuestionEdit, session: DbSession, actor: Actor
) -> ApprovalView:
    return approval.edit_question(session, job_id, question_id, body, actor=actor)


@router.post("/{job_id}/questions/{question_id}/swap")
def swap_question(
    job_id: uuid.UUID, question_id: uuid.UUID, session: DbSession, gateway: Gateway, actor: Actor
) -> ApprovalView:
    return approval.swap_question(session, gateway, job_id, question_id, actor=actor)


@router.post("/{job_id}/approve")
def approve(job_id: uuid.UUID, session: DbSession, actor: Actor) -> ApprovalView:
    return approval.approve(session, job_id, actor=actor)


@router.post("/{job_id}/versions", status_code=status.HTTP_201_CREATED)
def new_version(job_id: uuid.UUID, session: DbSession, actor: Actor) -> ApprovalView:
    return approval.new_version(session, job_id, actor=actor)

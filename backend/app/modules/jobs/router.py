import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.auth import current_hr_actor
from app.core.database import get_session
from app.core.errors import ErrorResponse
from app.llm.gateway import LlmGateway, get_gateway
from app.modules.jobs import service
from app.modules.jobs.schemas import JobView, SendMessageRequest

router = APIRouter(prefix="/jobs", tags=["jobs"])

DbSession = Annotated[Session, Depends(get_session)]
Actor = Annotated[str, Depends(current_hr_actor)]
Gateway = Annotated[LlmGateway, Depends(get_gateway)]

_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    503: {"model": ErrorResponse, "description": "The LLM did not answer."},
}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_job(session: DbSession, actor: Actor) -> JobView:
    return service.create_job(session, actor=actor)


@router.get("/{job_id}", responses=_ERRORS)
def get_job(job_id: uuid.UUID, session: DbSession) -> JobView:
    return service.get_job(session, job_id)


@router.post("/{job_id}/messages", responses=_ERRORS)
def send_message(
    job_id: uuid.UUID,
    body: SendMessageRequest,
    session: DbSession,
    gateway: Gateway,
    actor: Actor,
) -> JobView:
    return service.send_message(session, gateway, job_id, body.text, actor=actor)

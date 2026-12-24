"""Candidate routes. The private token in the path is the only key; there is no login."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.errors import ErrorResponse
from app.modules.assessments import apply
from app.modules.assessments.schemas import (
    AnswerRequest,
    CandidateDetails,
    CandidateView,
    EmailChange,
    Progress,
    TestView,
)

DbSession = Annotated[Session, Depends(get_session)]

_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "The link does not work."},
    409: {"model": ErrorResponse, "description": "Not possible at this step."},
}

router = APIRouter(prefix="/apply", tags=["apply"], responses=_ERRORS)


@router.get("/{token}")
def get_invitation(token: str, session: DbSession) -> CandidateView:
    return apply.view(session, token)


@router.put("/{token}/details")
def save_details(token: str, body: CandidateDetails, session: DbSession) -> CandidateView:
    return apply.save_details(session, token, body)


@router.put("/{token}/email")
def change_email(token: str, body: EmailChange, session: DbSession) -> CandidateView:
    return apply.change_email(session, token, str(body.email))


@router.post("/{token}/start")
def start_test(token: str, session: DbSession) -> TestView:
    return apply.start_test(session, token)


@router.put("/{token}/answers/{question_id}")
def save_answer(
    token: str, question_id: uuid.UUID, body: AnswerRequest, session: DbSession
) -> Progress:
    return apply.save_answer(session, token, question_id, body.choice)


@router.post("/{token}/finish")
def finish_test(token: str, session: DbSession) -> CandidateView:
    return apply.finish_test(session, token)

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.domain.requirements import Topic
from app.domain.statuses import JobStatus
from app.llm.schemas import JobDraft

MAX_MESSAGE_LENGTH = 4000


class SendMessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)


class MessageView(BaseModel):
    role: Literal["hr", "assistant"]
    text: str
    question: str | None
    suggested_answers: list[str]


class Highlight(BaseModel):
    """What the latest answer changed, so the page can mark it."""

    fields: list[str]
    items: list[str]


class JobView(BaseModel):
    id: uuid.UUID
    title: str
    status: JobStatus
    draft: JobDraft
    missing_topics: list[Topic]
    messages: list[MessageView]
    highlight: Highlight

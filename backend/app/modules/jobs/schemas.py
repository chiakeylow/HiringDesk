import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.domain.requirements import Topic
from app.domain.statuses import JobStatus
from app.llm.schemas import JobDraft
from app.modules.assessments.schemas import QuestionView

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


class JobSummary(BaseModel):
    id: uuid.UUID
    title: str
    status: JobStatus
    version: int | None
    created_at: datetime


class SubSkillView(BaseModel):
    id: uuid.UUID
    name: str


class SkillView(BaseModel):
    id: uuid.UUID
    name: str
    weight: int
    sub_skills: list[SubSkillView]


class Filters(BaseModel):
    """A candidate outside a filter gets a flag. Nobody is removed."""

    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    start_within_days: int | None = Field(default=None, ge=0, description="None: no rush.")
    work_permit_required: bool = False


class ApprovalQuestion(QuestionView):
    skill: str
    sub_skill: str


class ApprovalView(BaseModel):
    job_id: uuid.UUID
    title: str
    status: JobStatus
    version_id: uuid.UUID
    version: int
    locked: bool
    approved_at: datetime | None
    summary: str
    duties: list[str]
    needs: list[str]
    level: str | None
    skills: list[SkillView]
    weights_total: int
    filters: Filters
    pass_mark: int | None
    reply_by: date | None
    questions: list[ApprovalQuestion]


class ApprovalSettings(BaseModel):
    """Saved as HR edits. Weights only have to add up to 100 when approving."""

    weights: dict[uuid.UUID, int] = Field(description="Skill id -> weight (0-100).")
    filters: Filters
    pass_mark: int | None = Field(default=None, ge=0, le=100)
    reply_by: date | None = None

    @field_validator("weights")
    @classmethod
    def _weights_in_range(cls, weights: dict[uuid.UUID, int]) -> dict[uuid.UUID, int]:
        if any(not 0 <= weight <= 100 for weight in weights.values()):
            raise ValueError("Each weight must be between 0 and 100.")
        return weights


@dataclass(frozen=True)
class SkillInfo:
    name: str
    weight: int
    sub_skills: dict[uuid.UUID, str]  # sub-skill id -> name, in order


@dataclass(frozen=True)
class VersionInfo:
    """What other modules may know about one job version. They never read job tables."""

    version_id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    job_status: JobStatus
    locked: bool
    level: str | None
    salary_min: int | None
    salary_max: int | None
    start_within_days: int | None
    work_permit_required: bool
    pass_mark: int | None
    reply_by: date | None
    skills: tuple[SkillInfo, ...]

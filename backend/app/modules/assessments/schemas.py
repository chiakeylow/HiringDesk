import uuid
from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.domain.questions import OPTIONS_PER_QUESTION


@dataclass(frozen=True)
class SubSkillSpec:
    """What the jobs module tells this module about one sub-skill to test."""

    sub_skill_id: uuid.UUID
    skill: str
    sub_skill: str
    count: int


class QuestionView(BaseModel):
    """For HR only. Candidates get a view without the correct option."""

    id: uuid.UUID
    sub_skill_id: uuid.UUID
    level: str
    text: str
    options: list[str]
    correct_option: int
    position: int


class QuestionEdit(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=OPTIONS_PER_QUESTION, max_length=OPTIONS_PER_QUESTION)
    correct_option: int = Field(ge=0, lt=OPTIONS_PER_QUESTION)

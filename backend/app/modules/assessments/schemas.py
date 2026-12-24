import uuid
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, EmailStr, Field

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


# Candidate side. Nothing here carries a correct answer, a score or a weight.

MAX_SALARY = 10_000_000


class CandidateDetails(BaseModel):
    """Asked before the test. They never change the test score."""

    salary_wanted: int = Field(ge=0, le=MAX_SALARY, description="Monthly, in dollars.")
    start_in_days: int = Field(ge=0, le=365)
    needs_work_permit: bool
    email: EmailStr


class EmailChange(BaseModel):
    email: EmailStr


class CandidateView(BaseModel):
    first_name: str
    job_title: str
    level: str | None
    salary_min: int | None
    salary_max: int | None
    skills: list[str]
    question_count: int
    job_open: bool
    details: CandidateDetails | None
    started: bool
    finished: bool
    answered_count: int
    reply_by: date | None


class TestQuestion(BaseModel):
    id: uuid.UUID
    number: int
    skill: str
    text: str
    options: list[str]


class TestView(BaseModel):
    questions: list[TestQuestion]
    answered: list[uuid.UUID] = Field(description="Questions already answered, in any order.")


class AnswerRequest(BaseModel):
    choice: int | None = Field(
        ge=0, lt=OPTIONS_PER_QUESTION, description="Option index, or null for 'I am not sure'."
    )


class Progress(BaseModel):
    answered_count: int
    question_count: int

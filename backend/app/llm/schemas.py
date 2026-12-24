"""Pydantic models for every LLM output. Each output is checked against one of these."""

from pydantic import BaseModel, Field

from app.domain.fairness import ProtectedTrait
from app.domain.requirements import Level, StartWindow, Topic


class SkillRequirement(BaseModel):
    name: str = Field(description="Short skill name, e.g. 'SQL' or 'Working with others'.")
    sub_skills: list[str] = Field(
        description="Two to four parts of the skill to test, e.g. 'Joins', 'Query speed'."
    )


class JobDraft(BaseModel):
    """The job description as it stands. Every field is optional until HR has said it."""

    title: str = Field(default="", description="Job title, e.g. 'Junior Data Analyst'.")
    summary: str = Field(default="", description="One or two plain sentences about the job.")
    duties: list[str] = Field(default_factory=list, description="'What you will do' bullets.")
    needs: list[str] = Field(default_factory=list, description="'What you need' bullets.")
    skills: list[SkillRequirement] = Field(default_factory=list)
    level: Level | None = None
    salary_min: int | None = Field(default=None, ge=0, description="Monthly, in dollars.")
    salary_max: int | None = Field(default=None, ge=0, description="Monthly, in dollars.")
    start: StartWindow | None = None
    work_permit_required: bool | None = Field(
        default=None, description="True if candidates must already have the right to work."
    )
    pass_mark: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Match % at or above which a scored candidate is shortlisted.",
    )


class RequirementsReply(BaseModel):
    draft: JobDraft = Field(description="The full updated job description.")
    acknowledgement: str = Field(
        description="One short sentence saying what changed, e.g. 'I've added SQL and Python.'"
    )
    protected_traits_requested: list[ProtectedTrait] = Field(
        default_factory=list,
        description="Protected traits the HR message asked for. They must not be in the draft.",
    )
    next_topic: Topic | None = Field(
        default=None, description="The one missing topic to ask about next, or null if none."
    )
    next_question: str | None = Field(default=None, description="One short question.")
    suggested_answers: list[str] = Field(
        default_factory=list, description="Up to three short answers HR can tap."
    )


class GeneratedQuestion(BaseModel):
    sub_skill: str = Field(description="Exactly one of the sub-skill names given.")
    text: str = Field(description="The question, one or two plain sentences.")
    options: list[str] = Field(description="Exactly 4 answer options, short and plain.")
    correct_index: int = Field(description="Index (0-3) of the one correct option.")


class GeneratedQuestions(BaseModel):
    questions: list[GeneratedQuestion]

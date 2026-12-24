"""What a job description needs before it can be approved, and how to ask for it."""

from dataclasses import dataclass
from enum import StrEnum


class Topic(StrEnum):
    DUTIES = "duties"
    SKILLS = "skills"
    LEVEL = "level"
    SALARY = "salary"
    START_DATE = "start_date"
    WORK_PERMIT = "work_permit"
    PASS_MARK = "pass_mark"


class Level(StrEnum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"


class StartWindow(StrEnum):
    WITHIN_1_MONTH = "within_1_month"
    WITHIN_3_MONTHS = "within_3_months"
    NO_RUSH = "no_rush"


START_WINDOW_DAYS: dict[StartWindow, int | None] = {
    StartWindow.WITHIN_1_MONTH: 30,
    StartWindow.WITHIN_3_MONTHS: 90,
    StartWindow.NO_RUSH: None,
}


@dataclass(frozen=True)
class TopicQuestion:
    question: str
    suggested_answers: tuple[str, ...] = ()


# Used when the LLM asks nothing useful, and by fake LLM mode. Order = order of asking.
TOPIC_QUESTIONS: dict[Topic, TopicQuestion] = {
    Topic.DUTIES: TopicQuestion("What will this person do in a normal week?"),
    Topic.SKILLS: TopicQuestion("Which skills does the job need most?"),
    Topic.LEVEL: TopicQuestion("What level is the job?", ("Junior", "Mid", "Senior")),
    Topic.SALARY: TopicQuestion("What is the monthly salary range?"),
    Topic.START_DATE: TopicQuestion(
        "How soon do they need to start?", ("Within 1 month", "Within 3 months", "No rush")
    ),
    Topic.WORK_PERMIT: TopicQuestion(
        "Must candidates already have the right to work here?",
        ("Yes, they need it already", "No, we can help with a permit"),
    ),
    Topic.PASS_MARK: TopicQuestion(
        "What match should put someone on the shortlist? Everyone stays visible either way.",
        ("50%", "60%", "70%"),
    ),
}


def missing_topics(
    *,
    duties: list[str],
    skills: list[str],
    level: Level | None,
    salary_min: int | None,
    salary_max: int | None,
    start: StartWindow | None,
    work_permit_required: bool | None,
    pass_mark: int | None,
) -> list[Topic]:
    present = {
        Topic.DUTIES: bool(duties),
        Topic.SKILLS: bool(skills),
        Topic.LEVEL: level is not None,
        Topic.SALARY: salary_min is not None and salary_max is not None,
        Topic.START_DATE: start is not None,
        Topic.WORK_PERMIT: work_permit_required is not None,
        Topic.PASS_MARK: pass_mark is not None,
    }
    return [topic for topic in TOPIC_QUESTIONS if not present[topic]]

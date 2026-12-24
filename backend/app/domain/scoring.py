"""Scoring rules. Plain Python only: no database, no LLM.

Skill score = correct answers / questions in that skill x 100.
Match = sum of skill score x weight / 100.
"I am not sure" and unanswered questions count as wrong.
Values stay exact (Fraction) and are rounded only for display.
"""

import uuid
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from app.core.errors import AppError

WEIGHTS_TOTAL = 100

# What a candidate chose for each question: an option index, or None for "I am not sure".
# A question missing from the mapping was not answered.
type Answers = Mapping[uuid.UUID, int | None]


class InvalidWeightsError(AppError):
    code = "invalid_weights"


@dataclass(frozen=True)
class ScoringQuestion:
    question_id: uuid.UUID
    skill: str
    sub_skill: str
    correct_option: int


@dataclass(frozen=True)
class Tally:
    correct: int
    total: int

    @property
    def percent(self) -> Fraction:
        return Fraction(self.correct * 100, self.total)


@dataclass(frozen=True)
class SkillResult:
    skill: str
    weight: int
    tally: Tally
    sub_skills: dict[str, Tally]

    @property
    def score(self) -> Fraction:
        return self.tally.percent


@dataclass(frozen=True)
class MatchResult:
    match: Fraction
    skills: tuple[SkillResult, ...]


def check_weights(weights: Mapping[str, int], tested_skills: Collection[str]) -> None:
    """Weights must be non-negative, total 100, and cover exactly the tested skills."""
    if any(weight < 0 for weight in weights.values()):
        raise InvalidWeightsError("Weights cannot be negative.")
    total = sum(weights.values())
    if total != WEIGHTS_TOTAL:
        raise InvalidWeightsError(f"Weights must add up to 100. They add up to {total}.")
    tested = set(tested_skills)
    if untested := sorted(set(weights) - tested):
        raise InvalidWeightsError(f"These skills have no questions: {', '.join(untested)}.")
    if unweighted := sorted(tested - set(weights)):
        raise InvalidWeightsError(f"These skills have no weight: {', '.join(unweighted)}.")


def is_correct(question: ScoringQuestion, answers: Answers) -> bool:
    return answers.get(question.question_id) == question.correct_option


def score_application(
    questions: Sequence[ScoringQuestion], weights: Mapping[str, int], answers: Answers
) -> MatchResult:
    check_weights(weights, {question.skill for question in questions})
    skills = tuple(
        _score_skill(skill, weight, [q for q in questions if q.skill == skill], answers)
        for skill, weight in weights.items()
    )
    match = sum((result.score * result.weight for result in skills), Fraction(0)) / WEIGHTS_TOTAL
    return MatchResult(match=match, skills=skills)


def _score_skill(
    skill: str, weight: int, questions: Sequence[ScoringQuestion], answers: Answers
) -> SkillResult:
    sub_skills: dict[str, Tally] = {}
    for question in questions:
        before = sub_skills.get(question.sub_skill, Tally(correct=0, total=0))
        sub_skills[question.sub_skill] = Tally(
            correct=before.correct + is_correct(question, answers),
            total=before.total + 1,
        )
    tally = Tally(
        correct=sum(t.correct for t in sub_skills.values()),
        total=sum(t.total for t in sub_skills.values()),
    )
    return SkillResult(skill=skill, weight=weight, tally=tally, sub_skills=sub_skills)


def display_percent(value: Fraction) -> int:
    """Whole percent for display, rounding halves up (62.5 -> 63), unlike round()."""
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def meets_pass_mark(match: Fraction, pass_mark: int | None) -> bool:
    """Decides shortlisted vs scored. Both stay visible to HR; nobody is rejected.

    Without a pass mark nothing counts as a pass, so HR decides on everyone.
    """
    return pass_mark is not None and match >= pass_mark

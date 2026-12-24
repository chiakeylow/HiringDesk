import uuid
from fractions import Fraction

import pytest

from app.domain.scoring import (
    Answers,
    InvalidWeightsError,
    ScoringQuestion,
    Tally,
    check_weights,
    display_percent,
    is_correct,
    meets_pass_mark,
    score_application,
)

WEIGHTS = {"SQL": 40, "Python": 40, "Working with others": 20}


def _questions(skill: str, sub_skills: list[str]) -> list[ScoringQuestion]:
    # Correct option rotates so tests do not rely on it always being 0.
    return [
        ScoringQuestion(uuid.uuid4(), skill, sub_skill, correct_option=i % 4)
        for i, sub_skill in enumerate(sub_skills)
    ]


SQL = _questions("SQL", ["Basic queries"] * 2 + ["Joins"] * 2 + ["Query speed"] * 2)
PYTHON = _questions("Python", ["Syntax"] * 2 + ["Debugging"] * 2 + ["Problem solving"] * 2)
TEAM = _questions("Working with others", ["Communication", "Disagreement", "Asking for help"])
ALL = SQL + PYTHON + TEAM


def _right(question: ScoringQuestion) -> int:
    return question.correct_option


def _wrong(question: ScoringQuestion) -> int:
    return (question.correct_option + 1) % 4


def _answer_first_n_right(questions: list[ScoringQuestion], n: int) -> dict[uuid.UUID, int]:
    return {q.question_id: _right(q) if i < n else _wrong(q) for i, q in enumerate(questions)}


def test_spec_example_gives_exactly_80() -> None:
    answers = {
        **_answer_first_n_right(SQL, 5),
        **_answer_first_n_right(PYTHON, 5),
        **_answer_first_n_right(TEAM, 2),
    }

    result = score_application(ALL, WEIGHTS, answers)

    assert result.match == 80
    assert [display_percent(s.score) for s in result.skills] == [83, 83, 67]


def test_skill_score_is_exact_until_display() -> None:
    answers = _answer_first_n_right(SQL, 5)

    result = score_application(ALL, WEIGHTS, answers)

    sql = result.skills[0]
    assert sql.score == Fraction(500, 6)
    assert sql.tally == Tally(correct=5, total=6)


def test_not_sure_counts_as_wrong() -> None:
    answers: Answers = {q.question_id: None for q in ALL}

    assert score_application(ALL, WEIGHTS, answers).match == 0


def test_unanswered_counts_as_wrong() -> None:
    assert score_application(ALL, WEIGHTS, {}).match == 0


def test_all_correct_is_100() -> None:
    answers = {q.question_id: _right(q) for q in ALL}

    assert score_application(ALL, WEIGHTS, answers).match == 100


def test_sub_skill_tallies_follow_their_questions() -> None:
    joins = [q for q in SQL if q.sub_skill == "Joins"]
    answers: Answers = {joins[0].question_id: _right(joins[0]), joins[1].question_id: None}

    sql = score_application(ALL, WEIGHTS, answers).skills[0]

    assert sql.sub_skills == {
        "Basic queries": Tally(0, 2),
        "Joins": Tally(1, 2),
        "Query speed": Tally(0, 2),
    }


def test_answers_to_unknown_questions_are_ignored() -> None:
    answers = {uuid.uuid4(): 0, uuid.uuid4(): 1}

    assert score_application(ALL, WEIGHTS, answers).match == 0


def test_weights_change_the_match() -> None:
    answers = {q.question_id: _right(q) for q in SQL}

    result = score_application(ALL, {"SQL": 70, "Python": 20, "Working with others": 10}, answers)

    assert result.match == 70


def test_is_correct_needs_the_exact_option() -> None:
    question = SQL[1]

    assert is_correct(question, {question.question_id: _right(question)})
    assert not is_correct(question, {question.question_id: _wrong(question)})
    assert not is_correct(question, {question.question_id: None})
    assert not is_correct(question, {})


@pytest.mark.parametrize(
    ("weights", "message"),
    [
        ({"SQL": 40, "Python": 40, "Working with others": 10}, "add up to 90"),
        ({"SQL": 50, "Python": 50, "Working with others": 10}, "add up to 110"),
        ({"SQL": 120, "Python": -40, "Working with others": 20}, "cannot be negative"),
        ({"SQL": 50, "Python": 50}, "no weight: Working with others"),
        ({"SQL": 40, "Python": 40, "Working with others": 10, "Excel": 10}, "no questions: Excel"),
    ],
)
def test_invalid_weights_are_rejected(weights: dict[str, int], message: str) -> None:
    with pytest.raises(InvalidWeightsError, match=message):
        check_weights(weights, {q.skill for q in ALL})


def test_scoring_refuses_invalid_weights() -> None:
    with pytest.raises(InvalidWeightsError):
        score_application(ALL, {"SQL": 100}, {})


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        (Fraction(500, 6), 83),
        (Fraction(200, 3), 67),
        (Fraction(125, 2), 63),
        (Fraction(0), 0),
        (Fraction(100), 100),
        (Fraction(280, 3), 93),
    ],
)
def test_display_percent_rounds_half_up(value: Fraction, shown: int) -> None:
    assert display_percent(value) == shown


@pytest.mark.parametrize(
    ("match", "pass_mark", "passes"),
    [
        (Fraction(60), 60, True),
        (Fraction(1799, 30), 60, False),  # 59.97 is below 60, even though it shows as 60
        # No pass mark set: nobody is shortlisted automatically; HR decides on everyone.
        (Fraction(100), None, False),
        (Fraction(100), 100, True),
    ],
)
def test_meets_pass_mark(match: Fraction, pass_mark: int | None, passes: bool) -> None:
    assert meets_pass_mark(match, pass_mark) is passes

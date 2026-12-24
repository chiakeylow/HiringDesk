import random

import pytest

from app.domain.questions import (
    allocate_questions,
    default_weights,
    question_problems,
    shuffle_options,
)
from app.llm.schemas import GeneratedQuestion, GeneratedQuestions
from app.modules.assessments.service import check_generated

OPTIONS = ["LEFT JOIN", "INNER JOIN", "CROSS JOIN", "FULL JOIN"]


def test_default_weights_add_up_to_100() -> None:
    assert default_weights(3) == [34, 33, 33]
    assert default_weights(2) == [50, 50]
    assert default_weights(0) == []
    assert all(sum(default_weights(n)) == 100 for n in range(1, 8))


def test_allocate_questions_fills_the_test() -> None:
    assert allocate_questions([3, 3, 3]) == [[2, 2, 1], [2, 2, 1], [2, 2, 1]]
    assert allocate_questions([2, 4]) == [[4, 4], [2, 2, 2, 1]]
    assert sum(map(sum, allocate_questions([1, 2, 3, 4]))) == 15


def test_good_question_has_no_problems() -> None:
    assert question_problems("Which join keeps every customer?", OPTIONS, 0, []) == []


@pytest.mark.parametrize(
    ("text", "options", "correct", "existing", "expected"),
    [
        ("", OPTIONS, 0, [], "empty"),
        ("Which join?", OPTIONS[:3], 0, [], "exactly 4"),
        ("Which join?", [*OPTIONS[:3], " "], 0, [], "needs text"),
        ("Which join?", [*OPTIONS[:3], "left join"], 0, [], "different"),
        ("Which join?", OPTIONS, 4, [], "marked correct"),
        ("Which JOIN?", OPTIONS, 0, ["which join"], "already in the test"),
        ("Which join would a young analyst use?", OPTIONS, 0, [], "cannot mention"),
    ],
)
def test_bad_questions_are_caught(
    text: str, options: list[str], correct: int, existing: list[str], expected: str
) -> None:
    problems = " ".join(question_problems(text, options, correct, existing))

    assert expected in problems


def test_shuffle_keeps_the_correct_answer() -> None:
    for seed in range(20):
        shuffled, correct = shuffle_options(OPTIONS, 0, random.Random(seed))
        assert sorted(shuffled) == sorted(OPTIONS)
        assert shuffled[correct] == "LEFT JOIN"


def _reply(*sub_skills: str) -> GeneratedQuestions:
    return GeneratedQuestions(
        questions=[
            GeneratedQuestion(sub_skill=s, text=f"Question {i}?", options=OPTIONS, correct_index=0)
            for i, s in enumerate(sub_skills)
        ]
    )


def test_check_generated_accepts_the_right_counts() -> None:
    check_generated(_reply("Joins", "Joins", "Speed"), {"Joins": 2, "Speed": 1}, [])


@pytest.mark.parametrize(
    ("reply", "existing", "expected"),
    [
        (_reply("Joins", "Joins"), [], "Wanted"),
        (_reply("Joins", "Speed", "Cooking"), [], "Unknown sub-skill"),
        (_reply("Joins", "Joins", "Speed"), ["Question 1?"], "already in the test"),
    ],
)
def test_check_generated_rejects(
    reply: GeneratedQuestions, existing: list[str], expected: str
) -> None:
    with pytest.raises(ValueError, match=expected):
        check_generated(reply, {"Joins": 2, "Speed": 1}, existing)

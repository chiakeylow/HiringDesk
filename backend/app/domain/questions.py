"""Rules for test questions: how many per sub-skill, what makes one valid, option order."""

import random
import re
from collections.abc import Collection, Sequence

from app.domain.fairness import mentions_protected_trait

QUESTIONS_PER_TEST = 15
OPTIONS_PER_QUESTION = 4


def default_weights(skill_count: int) -> list[int]:
    """Equal weights that add up to exactly 100, e.g. 3 skills -> [34, 33, 33]."""
    if skill_count == 0:
        return []
    base, extra = divmod(100, skill_count)
    return [base + (1 if i < extra else 0) for i in range(skill_count)]


def allocate_questions(
    sub_skills_per_skill: Sequence[int], total: int = QUESTIONS_PER_TEST
) -> list[list[int]]:
    """Spread the test evenly over skills, then over each skill's sub-skills.

    3 skills with 3 sub-skills each -> [[2, 2, 1], [2, 2, 1], [2, 2, 1]].
    """
    per_skill = _spread(total, len(sub_skills_per_skill))
    return [
        _spread(count, subs) for count, subs in zip(per_skill, sub_skills_per_skill, strict=True)
    ]


def _spread(total: int, parts: int) -> list[int]:
    if parts == 0:
        return []
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def question_problems(
    text: str, options: Sequence[str], correct_index: int, existing_texts: Collection[str]
) -> list[str]:
    """Every reason this question cannot be used. Empty means it is fine."""
    problems = []
    if not text.strip():
        problems.append("The question is empty.")
    if len(options) != OPTIONS_PER_QUESTION:
        problems.append(f"A question needs exactly {OPTIONS_PER_QUESTION} options.")
    if any(not option.strip() for option in options):
        problems.append("Every option needs text.")
    if len({normalise(option) for option in options}) != len(options):
        problems.append("Options must all be different.")
    if not 0 <= correct_index < len(options):
        problems.append("Exactly one option must be marked correct.")
    if normalise(text) in {normalise(t) for t in existing_texts}:
        problems.append("This question is already in the test.")
    if any(mentions_protected_trait(part) for part in [text, *options]):
        problems.append(
            "Questions cannot mention age, gender, race, religion, family or disability."
        )
    return problems


def shuffle_options(
    options: Sequence[str], correct_index: int, rng: random.Random | None = None
) -> tuple[list[str], int]:
    """Shuffle once when a question is created; every candidate then sees the same order."""
    correct = options[correct_index]
    shuffled = list(options)
    (rng or random.SystemRandom()).shuffle(shuffled)
    return shuffled, shuffled.index(correct)

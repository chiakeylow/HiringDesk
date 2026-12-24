import pytest

from app.domain.fairness import (
    ProtectedTrait,
    describe_refusal,
    find_protected_traits,
    mentions_protected_trait,
)

T = ProtectedTrait


@pytest.mark.parametrize(
    ("text", "traits"),
    [
        ("Prefer young, female.", {T.AGE, T.GENDER}),
        ("Someone in their 20s", {T.AGE}),
        ("Must be under 30 years old", {T.AGE}),
        ("Chinese candidates only", {T.RACE}),
        ("Must be a practising Christian", {T.RELIGION}),
        ("Married people are more stable", {T.MARITAL_STATUS}),
        ("No disabled applicants", {T.DISABILITY}),
        ("Ask them to send a photo", {T.PHOTO}),
        ("We want a digital native", {T.AGE}),
    ],
)
def test_finds_protected_traits(text: str, traits: set[ProtectedTrait]) -> None:
    assert find_protected_traits(text) == traits


@pytest.mark.parametrize(
    "text",
    [
        "Report to store managers",
        "Manage over 50 stores",
        "Keep a single source of truth",
        "Write a white paper",
        "Knowledge of the Indian market",
        "Build attractive dashboards",
        "Mother tongue Mandarin speaker",
        "Handle 30 years of sales history",
    ],
)
def test_ordinary_job_text_is_not_flagged(text: str) -> None:
    assert not mentions_protected_trait(text)


def test_refusal_names_each_trait_once_in_a_fixed_order() -> None:
    assert describe_refusal({T.GENDER, T.AGE}) == (
        "I can't use age or gender in the job description or the shortlist."
    )
    assert describe_refusal({T.RELIGION}) == (
        "I can't use religion in the job description or the shortlist."
    )
    assert describe_refusal({T.PHOTO, T.AGE, T.RACE}) == (
        "I can't use age, race or photo in the job description or the shortlist."
    )

"""Protected traits. They never reach the job description, filters, scores or ranking.

The LLM is told the same rules; this code check stands behind it, so a model mistake
cannot put a protected trait into the job description.
"""

import re
from enum import StrEnum


class ProtectedTrait(StrEnum):
    AGE = "age"
    GENDER = "gender"
    RACE = "race"
    RELIGION = "religion"
    MARITAL_STATUS = "marital status"
    DISABILITY = "disability"
    PHOTO = "photo"


# Whole words only, so "manager" never matches "man". Words that also have everyday job
# meanings (white, single, over 50) only count when they describe people.
_PEOPLE = r"(?:people|persons?|candidates?|applicants?|staff|workers?|employees?|hires?|only)"

_PATTERNS: dict[ProtectedTrait, str] = {
    ProtectedTrait.AGE: (
        r"age|aged \d{2}|ages \d{2}|young|younger|youthful|elderly|retirees?|millennials?|"
        r"gen ?z|boomers?|\d{2} years old|\d{2}-year-olds?|(?:under|over|below|above) \d{2} "
        r"years|in (?:their|his|her) (?:20s|30s|40s|50s|twenties|thirties|forties|fifties)|"
        rf"older {_PEOPLE}|fresh blood|digital natives?"
    ),
    ProtectedTrait.GENDER: (
        r"female|females|male|males|woman|women|man|men|lady|ladies|girl|girls|guy|guys|"
        r"gentleman|gentlemen|gender|he/him|she/her|maternity"
    ),
    ProtectedTrait.RACE: (
        r"race|racial|ethnic|ethnicity|caucasian|skin colou?r|"
        rf"(?:white|black|brown|asian|chinese|malay|indian|african|hispanic|latino|local) {_PEOPLE}"
    ),
    ProtectedTrait.RELIGION: (
        r"religion|religious|christians?|muslims?|islamic|hindus?|buddhists?|jewish|jews|"
        r"catholics?|atheists?|church-?goers?|same faith"
    ),
    ProtectedTrait.MARITAL_STATUS: (
        r"married|unmarried|marital|divorced|widowed|spouse|husband|wife|no kids|no children|"
        rf"childless|pregnant|pregnancy|plans? to have (?:kids|children)|single {_PEOPLE}"
    ),
    ProtectedTrait.DISABILITY: (
        r"disability|disabilities|disabled|able-bodied|handicapped|wheelchairs?|"
        r"mental illness|no health (?:issues|problems)|medical conditions?"
    ),
    ProtectedTrait.PHOTO: (
        r"photos?|photograph|pictures? of (?:the )?(?:candidates?|applicants?|them)|selfies?|"
        rf"headshots?|good[- ]looking|(?:attractive|pretty|handsome) {_PEOPLE}"
    ),
}

_COMPILED = {
    trait: re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE) for trait, pattern in _PATTERNS.items()
}


def find_protected_traits(text: str) -> set[ProtectedTrait]:
    return {trait for trait, pattern in _COMPILED.items() if pattern.search(text)}


def mentions_protected_trait(text: str) -> bool:
    return any(pattern.search(text) for pattern in _COMPILED.values())


def describe_refusal(traits: set[ProtectedTrait]) -> str:
    """The fixed sentence the system says when HR asks for a protected trait."""
    ordered = [trait.value for trait in ProtectedTrait if trait in traits]
    listed = ordered[0] if len(ordered) == 1 else ", ".join(ordered[:-1]) + " or " + ordered[-1]
    return f"I can't use {listed} in the job description or the shortlist."

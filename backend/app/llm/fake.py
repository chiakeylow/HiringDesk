"""Fake LLM: fixed, rule-based replies so tests and demos run without an API key.

It is deliberately simple. Eval results from this mode measure these rules, not a model.
"""

import re
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

from app.domain.fairness import find_protected_traits
from app.domain.requirements import TOPIC_QUESTIONS, Level, StartWindow, missing_topics
from app.llm.schemas import (
    GeneratedQuestion,
    GeneratedQuestions,
    JobDraft,
    RequirementsReply,
    SkillRequirement,
)

FAKE_MODEL_NAME = "fake"

# keyword pattern -> (skill, sub-skills, duty, need)
_SKILLS: list[tuple[str, str, list[str], str, str]] = [
    (r"\bsql\b", "SQL", ["Basic queries", "Joins", "Query speed"],
     "Write SQL to answer questions from the business", "Good SQL, including joins"),
    (r"\bpython\b", "Python", ["Syntax", "Debugging", "Problem solving"],
     "Use Python to clean and combine data", "Basic Python"),
    (r"\bexcel\b|spreadsheet", "Excel", ["Formulas", "Pivot tables", "Charts"],
     "Build and check reports in Excel", "Confident with Excel"),
    (r"tableau|power ?bi|dashboard", "Dashboards", ["Chart choice", "Filters", "Sharing"],
     "Build dashboards people can use", "Experience building dashboards"),
    (r"get(?:s)? along|work(?:s|ing)? with|team ?work|communicat|stakeholder|people skills",
     "Working with others", ["Communication", "Disagreement", "Asking for help"],
     "Work with people outside your own team", "Able to work well with people outside the team"),
]  # fmt: skip

_TITLE = re.compile(
    r"\b(junior|senior|mid-level|mid)?\s*((?:data|business|marketing|financial|sales)\s+"
    r"(?:analyst|engineer|scientist)|(?:software|backend|frontend)\s+(?:engineer|developer))\b",
    re.IGNORECASE,
)
_SALARY = re.compile(r"\$?\s?(\d[\d,]{2,})\s*(?:to|-|\u2013|and)\s*\$?\s?(\d[\d,]{2,})")
_PERCENT = re.compile(r"\b(\d{1,3})\s*%")


def reply(prompt_name: str, payload: Mapping[str, Any], output: type[BaseModel]) -> BaseModel:
    if prompt_name == "requirements" and output is RequirementsReply:
        return _requirements(payload)
    if prompt_name == "questions" and output is GeneratedQuestions:
        return _questions(payload)
    raise NotImplementedError(f"Fake LLM has no reply for prompt {prompt_name!r}.")


def _questions(payload: Mapping[str, Any]) -> GeneratedQuestions:
    """Clearly labelled sample questions that pass every check."""
    number = len(payload["avoid"])
    questions = []
    for sub_skill in payload["sub_skills"]:
        for _ in range(sub_skill["count"]):
            number += 1
            topic = f"{payload['skill']}, {sub_skill['name'].lower()}"
            questions.append(
                GeneratedQuestion(
                    sub_skill=sub_skill["name"],
                    text=f"Sample question {number} ({topic}): which answer is right?",
                    options=[
                        f"The right answer to sample {number}",
                        f"A wrong answer to sample {number}",
                        f"Another wrong answer to sample {number}",
                        f"A third wrong answer to sample {number}",
                    ],
                    correct_index=0,
                )
            )
    return GeneratedQuestions(questions=questions)


def _requirements(payload: Mapping[str, Any]) -> RequirementsReply:
    draft = JobDraft.model_validate(payload["current_draft"])
    message = str(payload["hr_message"])
    added = _add_skills(draft, message)
    _read_title_and_level(draft, message)
    _read_terms(draft, message)
    missing = missing_topics(
        duties=draft.duties,
        skills=[s.name for s in draft.skills],
        level=draft.level,
        salary_min=draft.salary_min,
        salary_max=draft.salary_max,
        start=draft.start,
        work_permit_required=draft.work_permit_required,
        pass_mark=draft.pass_mark,
    )
    next_topic = missing[0] if missing else None
    question = TOPIC_QUESTIONS[next_topic] if next_topic else None
    added_text = " and ".join(added)
    return RequirementsReply(
        draft=draft,
        acknowledgement=f"I've added {added_text}." if added else "Got it.",
        protected_traits_requested=sorted(find_protected_traits(message)),
        next_topic=next_topic,
        next_question=question.question if question else None,
        suggested_answers=list(question.suggested_answers) if question else [],
    )


def _add_skills(draft: JobDraft, message: str) -> list[str]:
    known = {skill.name for skill in draft.skills}
    added = []
    for pattern, name, sub_skills, duty, need in _SKILLS:
        if name not in known and re.search(pattern, message, re.IGNORECASE):
            draft.skills.append(SkillRequirement(name=name, sub_skills=sub_skills))
            draft.duties.append(duty)
            draft.needs.append(need)
            added.append(name)
    return added


def _read_title_and_level(draft: JobDraft, message: str) -> None:
    match = _TITLE.search(message)
    if match and not draft.title:
        level_word, role = match.group(1), match.group(2)
        draft.title = " ".join(w.capitalize() for w in f"{level_word or ''} {role}".split())
        team = re.search(r"\bfor (?:our|the) ([a-z ]+?) team\b", message, re.IGNORECASE)
        where = f" in the {team.group(1)} team" if team else ""
        draft.summary = f"Turn data into clear answers that people{where} can act on."
    for level in Level:
        if re.search(rf"\b{level.value}\b", message, re.IGNORECASE):
            draft.level = level


def _read_terms(draft: JobDraft, message: str) -> None:
    lowered = message.lower()
    if salary := _SALARY.search(message):
        low, high = (int(v.replace(",", "")) for v in salary.groups())
        draft.salary_min, draft.salary_max = min(low, high), max(low, high)
    if re.search(r"1 month|one month|asap|right away|immediately", lowered):
        draft.start = StartWindow.WITHIN_1_MONTH
    elif re.search(r"3 months|three months", lowered):
        draft.start = StartWindow.WITHIN_3_MONTHS
    elif "no rush" in lowered:
        draft.start = StartWindow.NO_RUSH
    if re.search(r"sponsor|help with a permit|no,? we can help", lowered):
        draft.work_permit_required = False
    elif re.search(r"right to work|work permit|need it already", lowered):
        draft.work_permit_required = True
    if percent := _PERCENT.search(message):
        draft.pass_mark = min(int(percent.group(1)), 100)

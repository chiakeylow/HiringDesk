import hashlib
import secrets
import uuid
from collections.abc import Collection, Mapping, Sequence
from functools import partial
from itertools import groupby

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.domain.questions import question_problems, shuffle_options
from app.llm.gateway import LlmGateway, Prompt
from app.llm.schemas import GeneratedQuestion, GeneratedQuestions
from app.modules.assessments import repo
from app.modules.assessments.models import Question
from app.modules.assessments.schemas import QuestionEdit, QuestionView, SubSkillSpec

QUESTIONS_PROMPT = Prompt("questions", 1)


class InvalidQuestionError(AppError):
    code = "invalid_question"


def new_invite_token() -> tuple[str, str]:
    """Returns (token for the private link, hash to store). Only the hash is saved."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    # The token is long and random, so a plain SHA-256 is enough; no salt or slow hash needed.
    return hashlib.sha256(token.encode()).hexdigest()


def check_generated(
    reply: GeneratedQuestions, wanted: Mapping[str, int], existing_texts: Collection[str]
) -> None:
    """Raises ValueError so the gateway logs the attempt and retries once."""
    counts = {name: 0 for name in wanted}
    seen = list(existing_texts)
    for question in reply.questions:
        if question.sub_skill not in counts:
            raise ValueError(f"Unknown sub-skill {question.sub_skill!r}.")
        counts[question.sub_skill] += 1
        problems = question_problems(question.text, question.options, question.correct_index, seen)
        if problems:
            raise ValueError(f"{question.text!r}: {' '.join(problems)}")
        seen.append(question.text)
    if counts != dict(wanted):
        raise ValueError(f"Wanted {dict(wanted)} questions per sub-skill, got {counts}.")


def generate_questions(
    session: Session,
    gateway: LlmGateway,
    *,
    job_title: str,
    level: str,
    specs: Sequence[SubSkillSpec],
) -> list[QuestionView]:
    """One LLM call per skill. Options are shuffled once, here."""
    questions: list[Question] = []
    for skill, group in groupby(specs, key=lambda spec: spec.skill):
        skill_specs = [spec for spec in group if spec.count > 0]
        wanted = {spec.sub_skill: spec.count for spec in skill_specs}
        existing = [q.text for q in questions]
        reply = gateway.run(
            QUESTIONS_PROMPT,
            {
                "job_title": job_title,
                "level": level,
                "skill": skill,
                "sub_skills": [{"name": n, "count": c} for n, c in wanted.items()],
                "avoid": existing,
            },
            GeneratedQuestions,
            check=partial(check_generated, wanted=wanted, existing_texts=existing),
        )
        ids = {spec.sub_skill: spec.sub_skill_id for spec in skill_specs}
        # Keep the test grouped by sub-skill, in the order HR sees them.
        ordered = sorted(reply.questions, key=lambda q: list(wanted).index(q.sub_skill))
        for generated in ordered:
            questions.append(
                _new_question(generated, ids[generated.sub_skill], level, len(questions))
            )
    repo.add_questions(session, questions)
    session.flush()
    return [_view(q) for q in questions]


def list_questions(session: Session, sub_skill_ids: Collection[uuid.UUID]) -> list[QuestionView]:
    return [_view(q) for q in repo.questions_for(session, sub_skill_ids)]


def edit_question(
    session: Session,
    question_id: uuid.UUID,
    edit: QuestionEdit,
    allowed_sub_skills: Collection[uuid.UUID],
) -> QuestionView:
    question = _load(session, question_id, allowed_sub_skills)
    others = [
        q.text for q in repo.questions_for(session, allowed_sub_skills) if q.id != question.id
    ]
    if problems := question_problems(edit.text, edit.options, edit.correct_option, others):
        raise InvalidQuestionError(" ".join(problems))
    question.text, question.options = edit.text.strip(), [o.strip() for o in edit.options]
    question.correct_option = edit.correct_option
    session.flush()
    return _view(question)


def swap_question(
    session: Session,
    gateway: LlmGateway,
    question_id: uuid.UUID,
    *,
    job_title: str,
    skill: str,
    sub_skill: str,
    allowed_sub_skills: Collection[uuid.UUID],
) -> QuestionView:
    """Same sub-skill and level, never a repeat, same checks. Replaces it in place."""
    question = _load(session, question_id, allowed_sub_skills)
    existing = [q.text for q in repo.questions_for(session, allowed_sub_skills)]
    wanted = {sub_skill: 1}
    reply = gateway.run(
        QUESTIONS_PROMPT,
        {
            "job_title": job_title,
            "level": question.level,
            "skill": skill,
            "sub_skills": [{"name": sub_skill, "count": 1}],
            "avoid": existing,
        },
        GeneratedQuestions,
        check=lambda r: check_generated(r, wanted, existing),
    )
    replacement = _new_question(reply.questions[0], question.sub_skill_id, question.level, 0)
    question.text, question.options = replacement.text, replacement.options
    question.correct_option = replacement.correct_option
    session.flush()
    return _view(question)


def copy_questions(session: Session, sub_skill_map: Mapping[uuid.UUID, uuid.UUID]) -> None:
    """Copies questions to a new job version's sub-skills, keeping text and option order."""
    copies = [
        Question(
            sub_skill_id=sub_skill_map[q.sub_skill_id],
            level=q.level,
            text=q.text,
            options=list(q.options),
            correct_option=q.correct_option,
            position=q.position,
        )
        for q in repo.questions_for(session, sub_skill_map.keys())
    ]
    repo.add_questions(session, copies)
    session.flush()


def _new_question(
    generated: GeneratedQuestion, sub_skill_id: uuid.UUID, level: str, position: int
) -> Question:
    options, correct = shuffle_options(generated.options, generated.correct_index)
    return Question(
        sub_skill_id=sub_skill_id,
        level=level,
        text=generated.text.strip(),
        options=[o.strip() for o in options],
        correct_option=correct,
        position=position,
    )


def _load(
    session: Session, question_id: uuid.UUID, allowed_sub_skills: Collection[uuid.UUID]
) -> Question:
    question = repo.get_question(session, question_id)
    if question is None or question.sub_skill_id not in allowed_sub_skills:
        raise NotFoundError("This question is not part of this job's test.")
    return question


def _view(question: Question) -> QuestionView:
    return QuestionView.model_validate(question, from_attributes=True)

import uuid
from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assessments.models import Answer, Application, Question


def questions_for(session: Session, sub_skill_ids: Collection[uuid.UUID]) -> list[Question]:
    return list(
        session.scalars(
            select(Question)
            .where(Question.sub_skill_id.in_(sub_skill_ids))
            .order_by(Question.position)
        )
    )


def get_question(session: Session, question_id: uuid.UUID) -> Question | None:
    return session.get(Question, question_id)


def add_questions(session: Session, questions: Collection[Question]) -> None:
    session.add_all(questions)


def application_by_token_hash(session: Session, token_hash: str) -> Application | None:
    return session.scalar(select(Application).where(Application.token_hash == token_hash))


def answers_for(session: Session, application_id: uuid.UUID) -> list[Answer]:
    return list(session.scalars(select(Answer).where(Answer.application_id == application_id)))


def get_answer(
    session: Session, application_id: uuid.UUID, question_id: uuid.UUID
) -> Answer | None:
    return session.scalar(
        select(Answer).where(
            Answer.application_id == application_id, Answer.question_id == question_id
        )
    )


def add_answer(session: Session, answer: Answer) -> None:
    session.add(answer)

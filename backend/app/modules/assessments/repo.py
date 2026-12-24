import uuid
from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assessments.models import Question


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

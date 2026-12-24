import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, CreatedAtMixin, IdMixin, string_enum
from app.domain.questions import OPTIONS_PER_QUESTION
from app.domain.statuses import ApplicationStatus


class Question(IdMixin, Base):
    """One multiple choice question. Options are shuffled once, when the question is created."""

    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint(
            f"correct_option BETWEEN 0 AND {OPTIONS_PER_QUESTION - 1}", name="correct_option"
        ),
    )

    sub_skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sub_skills.id"), index=True)
    level: Mapped[str] = mapped_column(String(50))
    text: Mapped[str]
    options: Mapped[list[str]] = mapped_column(JSONB)
    # Server only: never sent to the candidate's browser.
    correct_option: Mapped[int]
    position: Mapped[int]


class Application(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint("salary_wanted >= 0", name="salary_wanted"),
        CheckConstraint("start_in_days >= 0", name="start_in_days"),
    )

    job_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_versions.id"), index=True)
    candidate_name: Mapped[str] = mapped_column(String(200))
    # Only a hash is stored, so a database leak does not expose working links.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[ApplicationStatus] = mapped_column(
        string_enum(ApplicationStatus),
        default=ApplicationStatus.INVITED,
    )
    email: Mapped[str | None] = mapped_column(String(320))
    salary_wanted: Mapped[int | None]
    start_in_days: Mapped[int | None]
    needs_work_permit: Mapped[bool | None]
    test_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    test_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Answer(IdMixin, Base):
    __tablename__ = "answers"
    __table_args__ = (
        UniqueConstraint("application_id", "question_id"),
        CheckConstraint(
            f"chosen_option BETWEEN 0 AND {OPTIONS_PER_QUESTION - 1}", name="chosen_option"
        ),
    )

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"), index=True)
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("questions.id"))
    chosen_option: Mapped[int | None]  # None means "I am not sure".
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

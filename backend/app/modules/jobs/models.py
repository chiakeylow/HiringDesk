import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, CreatedAtMixin, IdMixin, string_enum
from app.domain.statuses import JobStatus


class Job(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "jobs"

    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[JobStatus] = mapped_column(
        string_enum(JobStatus),
        default=JobStatus.DRAFTING,
    )
    # Shown to candidates on the "Answers sent" screen.
    reply_by: Mapped[date | None] = mapped_column(Date)
    # The job description being written in the chat (llm.schemas.JobDraft as JSON).
    draft: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'"))

    versions: Mapped[list[JobVersion]] = relationship(
        back_populates="job", order_by="JobVersion.number"
    )
    messages: Mapped[list[JobMessage]] = relationship(order_by="JobMessage.seq")


class JobMessage(IdMixin, CreatedAtMixin, Base):
    """One chat message on the Describe page."""

    __tablename__ = "job_messages"

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id"), index=True)
    # Messages saved in one transaction share created_at; this keeps their order.
    seq: Mapped[int] = mapped_column(Identity(), unique=True)
    role: Mapped[str] = mapped_column(String(20))  # "hr" or "assistant"
    text: Mapped[str]
    question: Mapped[str | None]
    suggested_answers: Mapped[list[str]] = mapped_column(JSONB, default=list)
    # What the latest answer changed in the job description, for highlighting.
    changed_fields: Mapped[list[str]] = mapped_column(JSONB, default=list)
    changed_items: Mapped[list[str]] = mapped_column(JSONB, default=list)


class JobVersion(IdMixin, CreatedAtMixin, Base):
    """A job description plus how candidates are scored. Locked once approved_at is set."""

    __tablename__ = "job_versions"
    __table_args__ = (
        UniqueConstraint("job_id", "number"),
        CheckConstraint("salary_min <= salary_max", name="salary_range"),
        CheckConstraint("start_within_days >= 0", name="start_within_days"),
        CheckConstraint("pass_mark BETWEEN 0 AND 100", name="pass_mark"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id"), index=True)
    number: Mapped[int]
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str]
    duties: Mapped[list[str]] = mapped_column(JSONB, default=list)
    needs: Mapped[list[str]] = mapped_column(JSONB, default=list)
    level: Mapped[str | None] = mapped_column(String(50))
    # Filters. A candidate outside one is flagged, never removed.
    salary_min: Mapped[int | None]
    salary_max: Mapped[int | None]
    start_within_days: Mapped[int | None]  # None means "no rush".
    work_permit_required: Mapped[bool] = mapped_column(default=False)
    # Scored candidates at or above this match % are shortlisted. Others stay visible.
    pass_mark: Mapped[int | None]
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(String(200))

    job: Mapped[Job] = relationship(back_populates="versions")
    skills: Mapped[list[Skill]] = relationship(
        back_populates="version", order_by="Skill.position", cascade="all, delete-orphan"
    )

    @property
    def is_locked(self) -> bool:
        return self.approved_at is not None


class Skill(IdMixin, Base):
    __tablename__ = "skills"
    __table_args__ = (
        UniqueConstraint("version_id", "name"),
        CheckConstraint("weight BETWEEN 0 AND 100", name="weight_range"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_versions.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(default="")
    weight: Mapped[int]
    position: Mapped[int]

    version: Mapped[JobVersion] = relationship(back_populates="skills")
    sub_skills: Mapped[list[SubSkill]] = relationship(
        back_populates="skill", order_by="SubSkill.position", cascade="all, delete-orphan"
    )


class SubSkill(IdMixin, Base):
    __tablename__ = "sub_skills"
    __table_args__ = (UniqueConstraint("skill_id", "name"),)

    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skills.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[int]

    skill: Mapped[Skill] = relationship(back_populates="sub_skills")

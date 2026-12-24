import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.jobs.models import Job, JobMessage, JobVersion


def get_job(session: Session, job_id: uuid.UUID) -> Job | None:
    return session.get(Job, job_id)


def add_job(session: Session, job: Job) -> None:
    session.add(job)


def add_message(session: Session, message: JobMessage) -> None:
    session.add(message)


def recent_messages(session: Session, job_id: uuid.UUID, limit: int) -> list[JobMessage]:
    newest_first = session.scalars(
        select(JobMessage)
        .where(JobMessage.job_id == job_id)
        .order_by(JobMessage.seq.desc())
        .limit(limit)
    ).all()
    return list(reversed(newest_first))


def list_jobs(session: Session) -> list[Job]:
    return list(session.scalars(select(Job).order_by(Job.created_at.desc())).all())


def get_version(session: Session, version_id: uuid.UUID) -> JobVersion | None:
    return session.get(JobVersion, version_id)

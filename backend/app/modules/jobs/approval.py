"""From chat draft to an approved, locked job version: weights, filters and the test."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.events import record_event
from app.domain.scoring import check_weights
from app.domain.statuses import JobStatus, check_job_transition
from app.llm.gateway import LlmGateway
from app.llm.schemas import JobDraft
from app.modules.assessments import service as assessments
from app.modules.assessments.schemas import QuestionEdit
from app.modules.jobs import repo, versions
from app.modules.jobs.models import Job, JobVersion
from app.modules.jobs.schemas import (
    ApprovalQuestion,
    ApprovalSettings,
    ApprovalView,
    Filters,
    JobSummary,
    SkillView,
    SubSkillView,
)


class InvalidSettingsError(AppError):
    code = "invalid_settings"


def list_jobs(session: Session) -> list[JobSummary]:
    return [
        JobSummary(
            id=job.id,
            title=job.title,
            status=job.status,
            version=job.versions[-1].number if job.versions else None,
            created_at=job.created_at,
        )
        for job in repo.list_jobs(session)
    ]


def finish_describing(
    session: Session, gateway: LlmGateway, job_id: uuid.UUID, *, actor: str
) -> ApprovalView:
    """Creates the first, unlocked version with equal weights and a generated test."""
    job = _load(session, job_id)
    check_job_transition(job.status, JobStatus.AWAITING_APPROVAL)
    draft = JobDraft.model_validate(job.draft)
    versions.check_complete(draft)
    version = versions.version_from_draft(job, draft)
    job.versions.append(version)
    session.flush()
    level = draft.level.value if draft.level else ""
    assessments.generate_questions(
        session,
        gateway,
        job_title=version.title,
        level=level,
        specs=versions.question_specs(version),
    )
    job.status = JobStatus.AWAITING_APPROVAL
    record_event(
        session, actor=actor, action="job.test_generated", subject_type="job", subject_id=job.id
    )
    session.commit()
    return approval_view(session, job_id)


def approval_view(session: Session, job_id: uuid.UUID) -> ApprovalView:
    job = _load(session, job_id)
    version = _latest(job)
    names = {sub.id: (skill.name, sub.name) for skill in version.skills for sub in skill.sub_skills}
    questions = [
        ApprovalQuestion(
            **q.model_dump(), skill=names[q.sub_skill_id][0], sub_skill=names[q.sub_skill_id][1]
        )
        for q in assessments.list_questions(session, names.keys())
    ]
    return ApprovalView(
        job_id=job.id,
        title=version.title,
        status=job.status,
        version_id=version.id,
        version=version.number,
        locked=version.is_locked,
        approved_at=version.approved_at,
        summary=version.summary,
        duties=version.duties,
        needs=version.needs,
        level=version.level,
        skills=[
            SkillView(
                id=skill.id,
                name=skill.name,
                weight=skill.weight,
                sub_skills=[SubSkillView(id=s.id, name=s.name) for s in skill.sub_skills],
            )
            for skill in version.skills
        ],
        weights_total=sum(skill.weight for skill in version.skills),
        filters=Filters(
            salary_min=version.salary_min,
            salary_max=version.salary_max,
            start_within_days=version.start_within_days,
            work_permit_required=version.work_permit_required,
        ),
        pass_mark=version.pass_mark,
        reply_by=job.reply_by,
        questions=questions,
    )


def save_settings(
    session: Session, job_id: uuid.UUID, settings: ApprovalSettings, *, actor: str
) -> ApprovalView:
    job, version = _editable(session, job_id)
    skills = {skill.id: skill for skill in version.skills}
    if set(settings.weights) != set(skills):
        raise InvalidSettingsError("Give a weight for every skill in this job, and no others.")
    filters = settings.filters
    low, high = filters.salary_min, filters.salary_max
    if low is not None and high is not None and low > high:
        raise InvalidSettingsError("The lowest salary cannot be above the highest salary.")
    for skill_id, weight in settings.weights.items():
        skills[skill_id].weight = weight
    version.salary_min, version.salary_max = filters.salary_min, filters.salary_max
    version.start_within_days = filters.start_within_days
    version.work_permit_required = filters.work_permit_required
    version.pass_mark = settings.pass_mark
    job.reply_by = settings.reply_by
    record_event(
        session,
        actor=actor,
        action="job.settings_saved",
        subject_type="job_version",
        subject_id=version.id,
        details={"weights": {skills[k].name: w for k, w in settings.weights.items()}},
    )
    session.commit()
    return approval_view(session, job_id)


def edit_question(
    session: Session, job_id: uuid.UUID, question_id: uuid.UUID, edit: QuestionEdit, *, actor: str
) -> ApprovalView:
    _, version = _editable(session, job_id)
    assessments.edit_question(session, question_id, edit, versions.sub_skill_ids(version))
    record_event(
        session, actor=actor, action="question.edited", subject_type="question",
        subject_id=question_id,
    )  # fmt: skip
    session.commit()
    return approval_view(session, job_id)


def swap_question(
    session: Session, gateway: LlmGateway, job_id: uuid.UUID, question_id: uuid.UUID, *, actor: str
) -> ApprovalView:
    _, version = _editable(session, job_id)
    current = next(
        (q for q in approval_view(session, job_id).questions if q.id == question_id), None
    )
    if current is None:
        raise NotFoundError("This question is not part of this job's test.")
    assessments.swap_question(
        session,
        gateway,
        question_id,
        job_title=version.title,
        skill=current.skill,
        sub_skill=current.sub_skill,
        allowed_sub_skills=versions.sub_skill_ids(version),
    )
    record_event(
        session, actor=actor, action="question.swapped", subject_type="question",
        subject_id=question_id,
    )  # fmt: skip
    session.commit()
    return approval_view(session, job_id)


def approve(session: Session, job_id: uuid.UUID, *, actor: str) -> ApprovalView:
    """Locks the version. From now on every candidate gets exactly this test and scoring."""
    job, version = _editable(session, job_id)
    view = approval_view(session, job_id)
    check_weights({s.name: s.weight for s in version.skills}, {q.skill for q in view.questions})
    if job.status != JobStatus.OPEN:
        check_job_transition(job.status, JobStatus.OPEN)
        job.status = JobStatus.OPEN
    version.approved_at = datetime.now(UTC)
    version.approved_by = actor
    job.title = version.title
    record_event(
        session, actor=actor, action="job.approved", subject_type="job_version",
        subject_id=version.id, details={"version": version.number},
    )  # fmt: skip
    session.commit()
    return approval_view(session, job_id)


def new_version(session: Session, job_id: uuid.UUID, *, actor: str) -> ApprovalView:
    """Changes after approval go into a copy. The locked version stays as it was."""
    job = _load(session, job_id)
    locked = _latest(job)
    if job.status != JobStatus.OPEN or not locked.is_locked:
        raise ConflictError("Only an open job with an approved version can get a new version.")
    copy = versions.copy_version(locked)
    job.versions.append(copy)
    session.flush()
    sub_skill_map = {
        old.id: new.id
        for old_skill, new_skill in zip(locked.skills, copy.skills, strict=True)
        for old, new in zip(old_skill.sub_skills, new_skill.sub_skills, strict=True)
    }
    assessments.copy_questions(session, sub_skill_map)
    record_event(
        session, actor=actor, action="job.version_created", subject_type="job_version",
        subject_id=copy.id, details={"version": copy.number},
    )  # fmt: skip
    session.commit()
    return approval_view(session, job_id)


def _load(session: Session, job_id: uuid.UUID) -> Job:
    job = repo.get_job(session, job_id)
    if job is None:
        raise NotFoundError("This job does not exist.")
    return job


def _latest(job: Job) -> JobVersion:
    if not job.versions:
        raise ConflictError("This job has no scoring or test yet. Finish describing it first.")
    return job.versions[-1]


def _editable(session: Session, job_id: uuid.UUID) -> tuple[Job, JobVersion]:
    job = _load(session, job_id)
    version = _latest(job)
    if version.is_locked:
        raise ConflictError("This version is approved and locked. Make a new version to change it.")
    return job, version

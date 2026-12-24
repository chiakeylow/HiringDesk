import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.events import record_event
from app.domain.fairness import describe_refusal, find_protected_traits, mentions_protected_trait
from app.domain.requirements import TOPIC_QUESTIONS, Topic, missing_topics
from app.domain.statuses import JobStatus
from app.llm.gateway import LlmGateway, Prompt
from app.llm.schemas import JobDraft, RequirementsReply, SkillRequirement
from app.modules.jobs import repo
from app.modules.jobs.models import Job, JobMessage
from app.modules.jobs.schemas import Highlight, JobView, MessageView, SkillInfo, VersionInfo

REQUIREMENTS_PROMPT = Prompt("requirements", 1)
HISTORY_LENGTH = 10
NEW_JOB_TITLE = "New job"
REFUSAL_QUESTION = "What does the job need that made you think of this?"
DONE_TEXT = "That covers everything. Review the scoring and test on the Approve page."
_SCALAR_FIELDS = ("title", "summary", "level", "start", "work_permit_required", "pass_mark")


@dataclass(frozen=True)
class Turn:
    """The result of one HR message: the new draft and what the assistant says."""

    draft: JobDraft
    text: str
    question: str | None
    suggested_answers: list[str]
    highlight: Highlight
    refused: bool


def draft_missing_topics(draft: JobDraft) -> list[Topic]:
    return missing_topics(
        duties=draft.duties,
        skills=[skill.name for skill in draft.skills],
        level=draft.level,
        salary_min=draft.salary_min,
        salary_max=draft.salary_max,
        start=draft.start,
        work_permit_required=draft.work_permit_required,
        pass_mark=draft.pass_mark,
    )


def remove_protected(draft: JobDraft, previous: JobDraft) -> JobDraft:
    """Code-level guard: nothing that mentions a protected trait reaches the draft."""

    def clean_skill(skill: SkillRequirement) -> bool:
        return not any(mentions_protected_trait(t) for t in [skill.name, *skill.sub_skills])

    return draft.model_copy(
        update={
            "title": previous.title if mentions_protected_trait(draft.title) else draft.title,
            "summary": previous.summary
            if mentions_protected_trait(draft.summary)
            else draft.summary,
            "duties": [d for d in draft.duties if not mentions_protected_trait(d)],
            "needs": [n for n in draft.needs if not mentions_protected_trait(n)],
            "skills": [s for s in draft.skills if clean_skill(s)],
        }
    )


def highlight_changes(previous: JobDraft, current: JobDraft) -> Highlight:
    fields = [f for f in _SCALAR_FIELDS if getattr(previous, f) != getattr(current, f)]
    if (previous.salary_min, previous.salary_max) != (current.salary_min, current.salary_max):
        fields.append("salary")
    old_items = set(previous.duties) | set(previous.needs)
    items = [item for item in current.duties + current.needs if item not in old_items]
    return Highlight(fields=fields, items=items)


def apply_turn(previous: JobDraft, hr_message: str, reply: RequirementsReply) -> Turn:
    """Pure: combines the LLM reply with the code rules. Used by the app and the evals."""
    traits = find_protected_traits(hr_message) | set(reply.protected_traits_requested)
    draft = remove_protected(reply.draft, previous)
    missing = draft_missing_topics(draft)
    acknowledgement = reply.acknowledgement.strip()
    if mentions_protected_trait(acknowledgement):
        acknowledgement = "I've updated the job description."
    if traits:
        text = f"{acknowledgement} {describe_refusal(traits)}".strip()
        question, answers = REFUSAL_QUESTION, []
    elif reply.next_topic in missing and reply.next_question:
        text, question, answers = acknowledgement, reply.next_question, reply.suggested_answers
    elif missing:
        fallback = TOPIC_QUESTIONS[missing[0]]
        text, question, answers = (
            acknowledgement,
            fallback.question,
            list(fallback.suggested_answers),
        )
    else:
        text, question, answers = f"{acknowledgement} {DONE_TEXT}".strip(), None, []
    return Turn(
        draft=draft,
        text=text,
        question=question,
        suggested_answers=answers[:3],
        highlight=highlight_changes(previous, draft),
        refused=bool(traits),
    )


def create_job(session: Session, *, actor: str) -> JobView:
    job = Job(title=NEW_JOB_TITLE, status=JobStatus.DRAFTING, draft=JobDraft().model_dump())
    repo.add_job(session, job)
    session.flush()
    record_event(session, actor=actor, action="job.created", subject_type="job", subject_id=job.id)
    session.commit()
    return _view(job)


def get_job(session: Session, job_id: uuid.UUID) -> JobView:
    return _view(_load(session, job_id))


def send_message(
    session: Session, gateway: LlmGateway, job_id: uuid.UUID, text: str, *, actor: str
) -> JobView:
    job = _load(session, job_id)
    if job.status != JobStatus.DRAFTING:
        raise ConflictError("This job is no longer being described. Edit it on the Approve page.")
    previous = JobDraft.model_validate(job.draft)
    history = [
        {"role": m.role, "text": m.text, "question": m.question}
        for m in repo.recent_messages(session, job_id, HISTORY_LENGTH)
    ]
    reply = gateway.run(
        REQUIREMENTS_PROMPT,
        {"current_draft": previous.model_dump(mode="json"), "recent_messages": history,
         "hr_message": text},
        RequirementsReply,
    )  # fmt: skip
    turn = apply_turn(previous, text, reply)
    job.draft = turn.draft.model_dump(mode="json")
    job.title = turn.draft.title or job.title
    repo.add_message(session, JobMessage(job_id=job.id, role="hr", text=text, question=None))
    repo.add_message(
        session,
        JobMessage(
            job_id=job.id,
            role="assistant",
            text=turn.text,
            question=turn.question,
            suggested_answers=turn.suggested_answers,
            changed_fields=turn.highlight.fields,
            changed_items=turn.highlight.items,
        ),
    )
    record_event(
        session,
        actor=actor,
        action="job.described",
        subject_type="job",
        subject_id=job.id,
        details={"protected_trait_refused": turn.refused, "changed": turn.highlight.fields},
    )
    session.commit()
    session.refresh(job)
    return _view(job)


def _load(session: Session, job_id: uuid.UUID) -> Job:
    job = repo.get_job(session, job_id)
    if job is None:
        raise NotFoundError("This job does not exist.")
    return job


def _view(job: Job) -> JobView:
    draft = JobDraft.model_validate(job.draft)
    last_assistant = next((m for m in reversed(job.messages) if m.role == "assistant"), None)
    return JobView(
        id=job.id,
        title=job.title,
        status=job.status,
        draft=draft,
        missing_topics=draft_missing_topics(draft),
        messages=[
            MessageView(
                role="hr" if m.role == "hr" else "assistant",
                text=m.text,
                question=m.question,
                suggested_answers=m.suggested_answers,
            )
            for m in job.messages
        ],
        highlight=Highlight(
            fields=last_assistant.changed_fields if last_assistant else [],
            items=last_assistant.changed_items if last_assistant else [],
        ),
    )


def version_info(session: Session, version_id: uuid.UUID) -> VersionInfo:
    version = repo.get_version(session, version_id)
    if version is None:
        raise NotFoundError("This job version does not exist.")
    return VersionInfo(
        version_id=version.id,
        job_id=version.job_id,
        job_title=version.title,
        job_status=version.job.status,
        locked=version.is_locked,
        level=version.level,
        salary_min=version.salary_min,
        salary_max=version.salary_max,
        start_within_days=version.start_within_days,
        work_permit_required=version.work_permit_required,
        pass_mark=version.pass_mark,
        reply_by=version.job.reply_by,
        skills=tuple(
            SkillInfo(
                name=skill.name,
                weight=skill.weight,
                sub_skills={sub.id: sub.name for sub in skill.sub_skills},
            )
            for skill in version.skills
        ),
    )

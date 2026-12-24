"""Building job versions: from the chat draft, or as a copy of a locked version."""

import uuid

from app.core.errors import AppError
from app.domain.questions import allocate_questions, default_weights
from app.domain.requirements import START_WINDOW_DAYS
from app.llm.schemas import JobDraft, SkillRequirement
from app.modules.assessments.schemas import SubSkillSpec
from app.modules.jobs.models import Job, JobVersion, Skill, SubSkill

MAX_SKILLS = 5


class IncompleteJobError(AppError):
    code = "incomplete_job"


def check_complete(draft: JobDraft) -> None:
    missing = [
        label
        for label, value in [
            ("a job title", draft.title),
            ("what the person will do", draft.duties),
            ("the skills", draft.skills),
            ("the level", draft.level),
        ]
        if not value
    ]
    if missing:
        raise IncompleteJobError(f"Before the test can be made, tell me {', '.join(missing)}.")
    if len(unique_skills(draft.skills)) > MAX_SKILLS:
        raise IncompleteJobError(f"A test can cover at most {MAX_SKILLS} skills.")


def unique_skills(skills: list[SkillRequirement]) -> dict[str, list[str]]:
    """Skill name -> its distinct sub-skills. A skill without sub-skills is tested as a whole."""
    unique: dict[str, list[str]] = {}
    for skill in skills:
        subs = unique.setdefault(skill.name.strip(), [])
        for sub in skill.sub_skills or [skill.name]:
            if sub.strip() and sub.strip() not in subs:
                subs.append(sub.strip())
    return unique


def version_from_draft(job: Job, draft: JobDraft) -> JobVersion:
    skills = unique_skills(draft.skills)
    weights = default_weights(len(skills))
    return JobVersion(
        job_id=job.id,
        number=len(job.versions) + 1,
        title=draft.title,
        summary=draft.summary,
        duties=draft.duties,
        needs=draft.needs,
        level=draft.level.value if draft.level else None,
        salary_min=draft.salary_min,
        salary_max=draft.salary_max,
        start_within_days=START_WINDOW_DAYS[draft.start] if draft.start else None,
        work_permit_required=bool(draft.work_permit_required),
        pass_mark=draft.pass_mark,
        skills=[
            Skill(
                name=name,
                weight=weight,
                position=i,
                sub_skills=[SubSkill(name=sub, position=j) for j, sub in enumerate(subs)],
            )
            for i, ((name, subs), weight) in enumerate(zip(skills.items(), weights, strict=True))
        ],
    )


def copy_version(version: JobVersion) -> JobVersion:
    return JobVersion(
        job_id=version.job_id,
        number=version.number + 1,
        title=version.title,
        summary=version.summary,
        duties=list(version.duties),
        needs=list(version.needs),
        level=version.level,
        salary_min=version.salary_min,
        salary_max=version.salary_max,
        start_within_days=version.start_within_days,
        work_permit_required=version.work_permit_required,
        pass_mark=version.pass_mark,
        skills=[
            Skill(
                name=skill.name,
                description=skill.description,
                weight=skill.weight,
                position=skill.position,
                sub_skills=[SubSkill(name=s.name, position=s.position) for s in skill.sub_skills],
            )
            for skill in version.skills
        ],
    )


def question_specs(version: JobVersion) -> list[SubSkillSpec]:
    counts = allocate_questions([len(skill.sub_skills) for skill in version.skills])
    return [
        SubSkillSpec(sub_skill_id=sub.id, skill=skill.name, sub_skill=sub.name, count=count)
        for skill, skill_counts in zip(version.skills, counts, strict=True)
        for sub, count in zip(skill.sub_skills, skill_counts, strict=True)
    ]


def sub_skill_ids(version: JobVersion) -> set[uuid.UUID]:
    return {sub.id for skill in version.skills for sub in skill.sub_skills}

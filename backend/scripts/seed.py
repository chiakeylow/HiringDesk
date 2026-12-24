"""Load the sample job and candidates into an empty database. Safe to run again: it skips."""

import random
import sys
import uuid
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import new_session
from app.core.events import SYSTEM_ACTOR, record_event
from app.domain.scoring import (
    ScoringQuestion,
    check_weights,
    meets_pass_mark,
    score_application,
)
from app.domain.statuses import ApplicationStatus, JobStatus
from app.modules.assessments.models import Answer, Application, Question
from app.modules.assessments.service import hash_token, new_invite_token
from app.modules.jobs.models import Job, JobVersion, Skill, SubSkill
from scripts.seed_data import (
    CANDIDATES,
    DEMO_INVITE_NAME,
    DEMO_INVITE_TOKEN,
    JOB,
    SKILLS,
    Miss,
    SeedCandidate,
    SeedQuestion,
)

REPLY_WITHIN_DAYS = 14


def shuffled_options(question: SeedQuestion) -> tuple[list[str], int]:
    """Shuffle once, seeded by the text, so every run gives the same order."""
    options = [question.correct, *question.wrong]
    random.Random(question.text).shuffle(options)
    return options, options.index(question.correct)


def seed_job(session: Session, now: datetime) -> tuple[JobVersion, list[Question]]:
    check_weights({s.name: s.weight for s in SKILLS}, {s.name for s in SKILLS if s.questions})
    job = Job(
        title=JOB.title,
        status=JobStatus.OPEN,
        reply_by=date.today() + timedelta(days=REPLY_WITHIN_DAYS),
    )
    version = JobVersion(
        job=job, number=1, approved_at=now, approved_by=SYSTEM_ACTOR, **asdict(JOB)
    )
    for position, seed_skill in enumerate(SKILLS):
        sub_skill_names = dict.fromkeys(q.sub_skill for q in seed_skill.questions)
        skill = Skill(
            name=seed_skill.name,
            description=seed_skill.description,
            weight=seed_skill.weight,
            position=position,
            sub_skills=[SubSkill(name=n, position=i) for i, n in enumerate(sub_skill_names)],
        )
        version.skills.append(skill)
    session.add(job)
    session.flush()

    sub_skills = {(s.name, sub.name): sub for s in version.skills for sub in s.sub_skills}
    questions: list[Question] = []
    for seed_skill in SKILLS:
        for seed_question in seed_skill.questions:
            options, correct = shuffled_options(seed_question)
            question = Question(
                sub_skill_id=sub_skills[(seed_skill.name, seed_question.sub_skill)].id,
                level=JOB.level,
                text=seed_question.text,
                options=options,
                correct_option=correct,
                position=len(questions),
            )
            questions.append(question)
    session.add_all(questions)
    session.flush()
    record_event(
        session,
        actor=SYSTEM_ACTOR,
        action="job.approved",
        subject_type="job",
        subject_id=job.id,
        details={"version": version.number, "source": "seed"},
    )
    return version, questions


def answer_for(question: Question, miss: Miss | None) -> Answer | None:
    if miss is Miss.UNANSWERED:
        return None
    if miss is Miss.NOT_SURE:
        return Answer(question_id=question.id, chosen_option=None)
    if miss is Miss.WRONG:
        wrong = (question.correct_option + 1) % len(question.options)
        return Answer(question_id=question.id, chosen_option=wrong)
    return Answer(question_id=question.id, chosen_option=question.correct_option)


def seed_candidate(
    session: Session,
    version: JobVersion,
    questions: list[Question],
    skill_of: dict[uuid.UUID, str],
    candidate: SeedCandidate,
    now: datetime,
) -> None:
    answers = {q.id: answer_for(q, candidate.misses.get(i)) for i, q in enumerate(questions)}
    result = score_application(
        [ScoringQuestion(q.id, skill_of[q.id], "", q.correct_option) for q in questions],
        {skill.name: skill.weight for skill in version.skills},
        {qid: a.chosen_option for qid, a in answers.items() if a is not None},
    )
    passed = meets_pass_mark(result.match, version.pass_mark)
    _token, token_hash = new_invite_token()
    first_name = candidate.name.split()[0].lower()
    application = Application(
        job_version_id=version.id,
        candidate_name=candidate.name,
        token_hash=token_hash,
        status=ApplicationStatus.SHORTLISTED if passed else ApplicationStatus.SCORED,
        email=f"{first_name}@example.com",
        salary_wanted=candidate.salary_wanted,
        start_in_days=candidate.start_in_days,
        needs_work_permit=candidate.needs_work_permit,
        test_started_at=now - timedelta(minutes=candidate.test_minutes),
        test_finished_at=now,
    )
    session.add(application)
    session.flush()
    for answer in answers.values():
        if answer is not None:
            answer.application_id = application.id
            session.add(answer)


def seed(session: Session) -> bool:
    """Returns False when the database already has data."""
    if session.scalar(select(func.count()).select_from(Job)):
        return False
    now = datetime.now(UTC)
    version, questions = seed_job(session, now)
    skill_of = {
        q.id: skill.name
        for skill in version.skills
        for sub in skill.sub_skills
        for q in questions
        if q.sub_skill_id == sub.id
    }
    for candidate in CANDIDATES:
        seed_candidate(session, version, questions, skill_of, candidate, now)
    session.commit()
    return True


def seed_demo_invite(session: Session) -> bool:
    """Adds the invited demo candidate to the sample job. Returns False if already there."""
    token_hash = hash_token(DEMO_INVITE_TOKEN)
    if session.scalar(select(Application).where(Application.token_hash == token_hash)):
        return False
    version = session.scalar(
        select(JobVersion)
        .where(JobVersion.title == JOB.title, JobVersion.approved_by == SYSTEM_ACTOR)
        .order_by(JobVersion.number)
    )
    if version is None:
        return False
    session.add(
        Application(
            job_version_id=version.id,
            candidate_name=DEMO_INVITE_NAME,
            token_hash=token_hash,
            status=ApplicationStatus.INVITED,
        )
    )
    session.commit()
    return True


if __name__ == "__main__":
    with new_session() as db_session:
        created = seed(db_session)
        seed_demo_invite(db_session)
    sys.stdout.write("Seeded sample data.\n" if created else "Data exists; seed skipped.\n")
    sys.stdout.write(f"Demo candidate link: http://localhost:3000/apply/{DEMO_INVITE_TOKEN}\n")

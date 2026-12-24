"""The candidate's side: invitation, details, the test and finishing it.

The private link's token is the only key. Correct answers, weights and scores stay here.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.events import record_event
from app.domain.scoring import ScoringQuestion, meets_pass_mark, score_application
from app.domain.statuses import ApplicationStatus, JobStatus, check_application_transition
from app.modules.assessments import repo
from app.modules.assessments.models import Answer, Application, Question
from app.modules.assessments.schemas import (
    CandidateDetails,
    CandidateView,
    Progress,
    TestQuestion,
    TestView,
)
from app.modules.assessments.service import hash_token
from app.modules.jobs import service as jobs
from app.modules.jobs.schemas import VersionInfo

BAD_LINK = "This link does not work. Check that you opened the whole link from your invitation."
_FINISHED = frozenset(ApplicationStatus) - {ApplicationStatus.INVITED, ApplicationStatus.TESTING}


def view(session: Session, token: str) -> CandidateView:
    application = _load(session, token)
    info = jobs.version_info(session, application.job_version_id)
    return _view(session, application, info)


def save_details(session: Session, token: str, details: CandidateDetails) -> CandidateView:
    application = _load(session, token)
    if application.status != ApplicationStatus.INVITED:
        raise ConflictError("Your details are saved and the test has started.")
    application.salary_wanted = details.salary_wanted
    application.start_in_days = details.start_in_days
    application.needs_work_permit = details.needs_work_permit
    application.email = str(details.email)
    # Personal details stay out of the event log.
    _event(session, application, "application.details_saved")
    session.commit()
    return view(session, token)


def change_email(session: Session, token: str, email: str) -> CandidateView:
    application = _load(session, token)
    if application.email is None:
        raise ConflictError("Fill in your details first.")
    application.email = email
    _event(session, application, "application.email_changed")
    session.commit()
    return view(session, token)


def start_test(session: Session, token: str) -> TestView:
    """Safe to call again: coming back to the test resumes it."""
    application = _load(session, token)
    info = jobs.version_info(session, application.job_version_id)
    if application.email is None:
        raise ConflictError("Fill in your details first.")
    if application.status in _FINISHED:
        raise ConflictError("You have already sent your answers.")
    if application.status == ApplicationStatus.INVITED:
        if info.job_status != JobStatus.OPEN:
            raise ConflictError("This job is no longer taking applications.")
        check_application_transition(application.status, ApplicationStatus.TESTING)
        application.status = ApplicationStatus.TESTING
        application.test_started_at = datetime.now(UTC)
        _event(session, application, "application.test_started")
        session.commit()
    skill_of = _skill_names(info)
    return TestView(
        questions=[
            TestQuestion(
                id=q.id,
                number=i + 1,
                skill=skill_of[q.sub_skill_id],
                text=q.text,
                options=q.options,
            )
            for i, q in enumerate(_questions(session, info))
        ],
        answered=[a.question_id for a in repo.answers_for(session, application.id)],
    )


def save_answer(
    session: Session, token: str, question_id: uuid.UUID, choice: int | None
) -> Progress:
    """Saved one at a time, so a candidate can stop and come back. Saving again overwrites."""
    application = _load(session, token)
    if application.status != ApplicationStatus.TESTING:
        raise ConflictError("The test is not open. Start it from your invitation link.")
    info = jobs.version_info(session, application.job_version_id)
    questions = _questions(session, info)
    if question_id not in {q.id for q in questions}:
        raise NotFoundError("This question is not part of your test.")
    answer = repo.get_answer(session, application.id, question_id)
    if answer is None:
        answer = Answer(application_id=application.id, question_id=question_id)
        repo.add_answer(session, answer)
    answer.chosen_option = choice
    answer.answered_at = datetime.now(UTC)
    session.commit()
    answered = len(repo.answers_for(session, application.id))
    return Progress(answered_count=answered, question_count=len(questions))


def finish_test(session: Session, token: str) -> CandidateView:
    """Scores on the server. Unanswered questions count as wrong."""
    application = _load(session, token)
    if application.status in _FINISHED:
        return view(session, token)
    check_application_transition(application.status, ApplicationStatus.SCORED)
    info = jobs.version_info(session, application.job_version_id)
    result = score_application(
        _scoring_questions(session, info),
        {skill.name: skill.weight for skill in info.skills},
        {a.question_id: a.chosen_option for a in repo.answers_for(session, application.id)},
    )
    application.status = ApplicationStatus.SCORED
    application.test_finished_at = datetime.now(UTC)
    _event(session, application, "application.scored")
    if meets_pass_mark(result.match, info.pass_mark):
        check_application_transition(application.status, ApplicationStatus.SHORTLISTED)
        application.status = ApplicationStatus.SHORTLISTED
        _event(session, application, "application.shortlisted", by_pass_mark=info.pass_mark)
    session.commit()
    return view(session, token)


def _load(session: Session, token: str) -> Application:
    application = repo.application_by_token_hash(session, hash_token(token))
    if application is None:
        raise NotFoundError(BAD_LINK)
    return application


def _questions(session: Session, info: VersionInfo) -> list[Question]:
    return repo.questions_for(session, _skill_names(info).keys())


def _skill_names(info: VersionInfo) -> dict[uuid.UUID, str]:
    return {sub_id: skill.name for skill in info.skills for sub_id in skill.sub_skills}


def _scoring_questions(session: Session, info: VersionInfo) -> list[ScoringQuestion]:
    subs = {sub_id: (s.name, name) for s in info.skills for sub_id, name in s.sub_skills.items()}
    return [
        ScoringQuestion(q.id, subs[q.sub_skill_id][0], subs[q.sub_skill_id][1], q.correct_option)
        for q in _questions(session, info)
    ]


def _view(session: Session, application: Application, info: VersionInfo) -> CandidateView:
    details = None
    if application.email is not None:
        details = CandidateDetails(
            salary_wanted=application.salary_wanted or 0,
            start_in_days=application.start_in_days or 0,
            needs_work_permit=bool(application.needs_work_permit),
            email=application.email,
        )
    return CandidateView(
        first_name=application.candidate_name.split()[0],
        job_title=info.job_title,
        level=info.level,
        salary_min=info.salary_min,
        salary_max=info.salary_max,
        skills=[skill.name for skill in info.skills],
        question_count=len(_questions(session, info)),
        job_open=info.job_status == JobStatus.OPEN,
        details=details,
        started=application.status != ApplicationStatus.INVITED,
        finished=application.status in _FINISHED,
        answered_count=len(repo.answers_for(session, application.id)),
        reply_by=info.reply_by,
    )


def _event(session: Session, application: Application, action: str, **details: int | None) -> None:
    record_event(
        session,
        actor=f"candidate:{application.id}",
        action=action,
        subject_type="application",
        subject_id=application.id,
        details=details or None,
    )

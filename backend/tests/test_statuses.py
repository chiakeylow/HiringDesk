import pytest

from app.core.errors import InvalidStatusChangeError
from app.domain.statuses import (
    ApplicationStatus,
    JobStatus,
    check_application_transition,
    check_job_transition,
)

A = ApplicationStatus
J = JobStatus


@pytest.mark.parametrize(
    ("current", "new"),
    [
        (J.DRAFTING, J.AWAITING_APPROVAL),
        (J.AWAITING_APPROVAL, J.DRAFTING),
        (J.AWAITING_APPROVAL, J.OPEN),
        (J.OPEN, J.CLOSED),
    ],
)
def test_allowed_job_changes(current: JobStatus, new: JobStatus) -> None:
    check_job_transition(current, new)


@pytest.mark.parametrize(
    ("current", "new"),
    [
        (J.DRAFTING, J.OPEN),
        (J.OPEN, J.DRAFTING),
        (J.CLOSED, J.OPEN),
        (J.OPEN, J.OPEN),
    ],
)
def test_forbidden_job_changes(current: JobStatus, new: JobStatus) -> None:
    with pytest.raises(InvalidStatusChangeError):
        check_job_transition(current, new)


@pytest.mark.parametrize(
    ("current", "new"),
    [
        (A.INVITED, A.TESTING),
        (A.TESTING, A.SCORED),
        (A.SCORED, A.SHORTLISTED),
        (A.SCORED, A.INTERVIEW_ARRANGED),
        (A.SHORTLISTED, A.KEPT),
        (A.KEPT, A.INTERVIEW_ARRANGED),
        (A.NOT_SELECTED, A.KEPT),
    ],
)
def test_allowed_application_changes(current: ApplicationStatus, new: ApplicationStatus) -> None:
    check_application_transition(current, new)


@pytest.mark.parametrize(
    ("current", "new"),
    [
        # Nobody can be decided on before their test is scored.
        (A.INVITED, A.NOT_SELECTED),
        (A.TESTING, A.NOT_SELECTED),
        (A.INVITED, A.SCORED),
        (A.SCORED, A.TESTING),
        (A.KEPT, A.KEPT),
        (A.KEPT, A.INVITED),
    ],
)
def test_forbidden_application_changes(current: ApplicationStatus, new: ApplicationStatus) -> None:
    with pytest.raises(InvalidStatusChangeError):
        check_application_transition(current, new)


def test_every_status_has_a_rule() -> None:
    from app.domain.statuses import APPLICATION_TRANSITIONS, JOB_TRANSITIONS

    assert set(JOB_TRANSITIONS) == set(JobStatus)
    assert set(APPLICATION_TRANSITIONS) == set(ApplicationStatus)

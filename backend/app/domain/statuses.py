"""Allowed status changes for jobs and applications. Services call these before saving."""

from enum import StrEnum

from app.core.errors import InvalidStatusChangeError


class JobStatus(StrEnum):
    DRAFTING = "drafting"
    AWAITING_APPROVAL = "awaiting_approval"
    OPEN = "open"
    CLOSED = "closed"


class ApplicationStatus(StrEnum):
    INVITED = "invited"
    TESTING = "testing"
    SCORED = "scored"
    SHORTLISTED = "shortlisted"
    KEPT = "kept"
    NOT_SELECTED = "not_selected"
    INTERVIEW_ARRANGED = "interview_arranged"


JOB_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.DRAFTING: frozenset({JobStatus.AWAITING_APPROVAL}),
    # HR can go back to the chat before approving.
    JobStatus.AWAITING_APPROVAL: frozenset({JobStatus.DRAFTING, JobStatus.OPEN}),
    JobStatus.OPEN: frozenset({JobStatus.CLOSED}),
    JobStatus.CLOSED: frozenset(),
}

_HR_DECISIONS = frozenset(
    {
        ApplicationStatus.KEPT,
        ApplicationStatus.NOT_SELECTED,
        ApplicationStatus.INTERVIEW_ARRANGED,
    }
)

APPLICATION_TRANSITIONS: dict[ApplicationStatus, frozenset[ApplicationStatus]] = {
    ApplicationStatus.INVITED: frozenset({ApplicationStatus.TESTING}),
    ApplicationStatus.TESTING: frozenset({ApplicationStatus.SCORED}),
    ApplicationStatus.SCORED: frozenset({ApplicationStatus.SHORTLISTED}) | _HR_DECISIONS,
    ApplicationStatus.SHORTLISTED: _HR_DECISIONS,
    # A person may change their mind; the system never decides on its own.
    ApplicationStatus.KEPT: _HR_DECISIONS - {ApplicationStatus.KEPT},
    ApplicationStatus.NOT_SELECTED: _HR_DECISIONS - {ApplicationStatus.NOT_SELECTED},
    ApplicationStatus.INTERVIEW_ARRANGED: _HR_DECISIONS - {ApplicationStatus.INTERVIEW_ARRANGED},
}


def check_job_transition(current: JobStatus, new: JobStatus) -> None:
    if new not in JOB_TRANSITIONS[current]:
        raise InvalidStatusChangeError(f"A job cannot go from {current} to {new}.")


def check_application_transition(current: ApplicationStatus, new: ApplicationStatus) -> None:
    if new not in APPLICATION_TRANSITIONS[current]:
        raise InvalidStatusChangeError(f"An application cannot go from {current} to {new}.")

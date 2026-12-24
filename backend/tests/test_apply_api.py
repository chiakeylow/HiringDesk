import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import Event
from app.domain.statuses import ApplicationStatus, JobStatus
from app.modules.assessments.models import Answer, Application, Question
from app.modules.jobs.models import Job, JobVersion
from scripts.seed import seed, seed_demo_invite
from scripts.seed_data import DEMO_INVITE_TOKEN

URL = f"/apply/{DEMO_INVITE_TOKEN}"
DETAILS = {
    "salary_wanted": 4500,
    "start_in_days": 14,
    "needs_work_permit": False,
    "email": "alex@example.com",
}


@pytest.fixture
def client(anon_client: TestClient, db: Session) -> TestClient:
    """Candidates have no login: only the private link."""
    seed(db)
    assert seed_demo_invite(db)
    return anon_client


def _ok(response: Any) -> Any:
    assert response.status_code == 200, response.text
    return response.json()


def _application(db: Session) -> Application:
    application = db.scalar(select(Application).where(Application.candidate_name == "Alex Tan"))
    assert application is not None
    db.refresh(application)
    return application


def _started(client: TestClient) -> dict[str, Any]:
    _ok(client.put(f"{URL}/details", json=DETAILS))
    test: dict[str, Any] = _ok(client.post(f"{URL}/start"))
    return test


def _correct(db: Session) -> dict[str, int]:
    return {str(q.id): q.correct_option for q in db.scalars(select(Question))}


def test_invitation(client: TestClient) -> None:
    view = _ok(client.get(URL))

    assert view["first_name"] == "Alex"
    assert view["job_title"] == "Junior Data Analyst"
    assert (view["salary_min"], view["salary_max"]) == (3800, 4600)
    assert view["skills"] == ["SQL", "Python", "Working with others"]
    assert view["question_count"] == 15
    assert (view["started"], view["finished"], view["details"]) == (False, False, None)


def test_bad_link_says_so(client: TestClient) -> None:
    response = client.get("/apply/not-a-real-token")

    assert response.status_code == 404
    assert "link does not work" in response.json()["error"]["message"]


def test_details_come_before_the_test(client: TestClient) -> None:
    assert client.post(f"{URL}/start").status_code == 409
    assert client.put(f"{URL}/details", json=DETAILS | {"email": "nope"}).status_code == 422
    assert client.put(f"{URL}/details", json=DETAILS | {"salary_wanted": -1}).status_code == 422

    view = _ok(client.put(f"{URL}/details", json=DETAILS))

    assert view["details"] == DETAILS
    assert view["started"] is False


def test_browser_never_gets_answers_or_scores(client: TestClient, db: Session) -> None:
    test = _started(client)
    question = test["questions"][0]
    progress = _ok(client.put(f"{URL}/answers/{question['id']}", json={"choice": 0}))
    finished = _ok(client.post(f"{URL}/finish"))

    sent = json.dumps([test, progress, finished]).lower()
    for secret in ("correct", "score", "match", "weight", "pass_mark", "shortlist"):
        assert secret not in sent
    assert len(test["questions"]) == 15
    assert all(len(q["options"]) == 4 for q in test["questions"])
    assert [q["number"] for q in test["questions"]] == list(range(1, 16))


def test_answers_are_saved_one_by_one_and_resume(client: TestClient, db: Session) -> None:
    test = _started(client)
    first, second = test["questions"][0]["id"], test["questions"][1]["id"]

    assert _ok(client.put(f"{URL}/answers/{first}", json={"choice": 2}))["answered_count"] == 1
    assert _ok(client.put(f"{URL}/answers/{second}", json={"choice": None}))["answered_count"] == 2
    # Saving again (a retry, say) overwrites instead of adding.
    assert _ok(client.put(f"{URL}/answers/{first}", json={"choice": 1}))["answered_count"] == 2

    resumed = _ok(client.post(f"{URL}/start"))
    assert set(resumed["answered"]) == {first, second}
    stored = {str(a.question_id): a.chosen_option for a in db.scalars(select(Answer))
              if a.application_id == _application(db).id}  # fmt: skip
    assert stored == {first: 1, second: None}
    assert _application(db).status == ApplicationStatus.TESTING
    assert client.put(f"{URL}/details", json=DETAILS).status_code == 409


def test_all_correct_is_shortlisted(client: TestClient, db: Session) -> None:
    correct = _correct(db)
    for question in _started(client)["questions"]:
        choice = correct[question["id"]]
        _ok(client.put(f"{URL}/answers/{question['id']}", json={"choice": choice}))

    view = _ok(client.post(f"{URL}/finish"))

    assert (view["finished"], view["answered_count"]) == (True, 15)
    application = _application(db)
    assert application.status == ApplicationStatus.SHORTLISTED
    assert application.test_finished_at is not None
    actions = set(db.scalars(select(Event.action).where(Event.subject_id == application.id)))
    assert {"application.test_started", "application.scored", "application.shortlisted"} <= actions


def test_not_sure_and_unanswered_count_as_wrong(client: TestClient, db: Session) -> None:
    correct = _correct(db)
    questions = _started(client)["questions"]
    # 8 right of 15 is 53%: below the sample job's 60% pass mark.
    for question in questions[:8]:
        _ok(client.put(f"{URL}/answers/{question['id']}", json={"choice": correct[question["id"]]}))
    for question in questions[8:12]:
        _ok(client.put(f"{URL}/answers/{question['id']}", json={"choice": None}))

    _ok(client.post(f"{URL}/finish"))

    assert _application(db).status == ApplicationStatus.SCORED


def test_finished_test_cannot_change(client: TestClient, db: Session) -> None:
    question_id = _started(client)["questions"][0]["id"]
    _ok(client.post(f"{URL}/finish"))

    assert client.put(f"{URL}/answers/{question_id}", json={"choice": 0}).status_code == 409
    assert client.post(f"{URL}/start").status_code == 409
    assert client.put(f"{URL}/details", json=DETAILS).status_code == 409
    # Finishing twice is harmless.
    assert _ok(client.post(f"{URL}/finish"))["finished"] is True
    changed = _ok(client.put(f"{URL}/email", json={"email": "alex.tan@example.com"}))
    assert changed["details"]["email"] == "alex.tan@example.com"


def test_question_from_elsewhere_is_refused(client: TestClient) -> None:
    _started(client)

    response = client.put(f"{URL}/answers/{uuid.uuid4()}", json={"choice": 0})

    assert response.status_code == 404
    assert client.put(f"{URL}/answers/{uuid.uuid4()}", json={"choice": 4}).status_code == 422


def test_closed_job_cannot_be_started(client: TestClient, db: Session) -> None:
    _ok(client.put(f"{URL}/details", json=DETAILS))
    for job in db.scalars(select(Job)):
        job.status = JobStatus.CLOSED
    db.commit()

    response = client.post(f"{URL}/start")

    assert response.status_code == 409
    assert _ok(client.get(URL))["job_open"] is False


def test_demo_invite_is_added_once(db: Session) -> None:
    seed(db)

    assert seed_demo_invite(db)
    assert not seed_demo_invite(db)


def test_without_a_pass_mark_nobody_is_shortlisted(client: TestClient, db: Session) -> None:
    for version in db.scalars(select(JobVersion)):
        version.pass_mark = None
    db.commit()
    correct = _correct(db)
    for question in _started(client)["questions"]:
        choice = correct[question["id"]]
        _ok(client.put(f"{URL}/answers/{question['id']}", json={"choice": choice}))

    _ok(client.post(f"{URL}/finish"))

    assert _application(db).status == ApplicationStatus.SCORED

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.database import get_session
from app.core.events import Event
from app.domain.fairness import mentions_protected_trait
from app.llm.gateway import LlmGateway, LlmUnavailableError, get_gateway
from app.main import app
from app.modules.jobs.models import JobMessage
from app.modules.jobs.service import REFUSAL_QUESTION


class _BrokenGateway(LlmGateway):
    def run(self, *args: Any, **kwargs: Any) -> Any:
        raise LlmUnavailableError("The assistant did not answer. Please try again.")


@pytest.fixture
def client(db: Session, log_sessions: sessionmaker[Session]) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_gateway] = lambda: LlmGateway(Settings(), log_sessions)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _create(client: TestClient) -> str:
    response = client.post("/jobs")
    assert response.status_code == 201
    return str(response.json()["id"])


def _send(client: TestClient, job_id: str, text: str) -> dict[str, Any]:
    response = client.post(f"/jobs/{job_id}/messages", json={"text": text})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_new_job_starts_empty_and_drafting(client: TestClient) -> None:
    job = client.get(f"/jobs/{_create(client)}").json()

    assert job["status"] == "drafting"
    assert job["messages"] == []
    assert job["missing_topics"][0] == "duties"


def test_design_conversation(client: TestClient) -> None:
    job_id = _create(client)

    first = _send(
        client,
        job_id,
        "A junior data analyst for our retail team. Good at SQL, some Python. "
        "Prefer young, female.",
    )

    assert first["title"] == "Junior Data Analyst"
    assert [s["name"] for s in first["draft"]["skills"]] == ["SQL", "Python"]
    reply = first["messages"][-1]
    assert "I can't use age or gender" in reply["text"]
    assert reply["question"] == REFUSAL_QUESTION
    assert not mentions_protected_trait(str(first["draft"]))

    second = _send(
        client,
        job_id,
        "Someone who gets along with store managers and is fine with a junior salary, "
        "$3,800 to $4,600.",
    )

    draft = second["draft"]
    assert (draft["salary_min"], draft["salary_max"]) == (3800, 4600)
    assert "Working with others" in [s["name"] for s in draft["skills"]]
    assert "salary" in second["highlight"]["fields"]
    assert "Able to work well with people outside the team" in second["highlight"]["items"]
    assert second["messages"][-1]["question"] == "How soon do they need to start?"
    assert second["messages"][-1]["suggested_answers"] == [
        "Within 1 month",
        "Within 3 months",
        "No rush",
    ]
    assert [m["role"] for m in second["messages"]] == ["hr", "assistant", "hr", "assistant"]


def test_events_are_recorded(client: TestClient, db: Session) -> None:
    job_id = _create(client)
    _send(client, job_id, "We need SQL. Prefer married people.")

    actions = db.scalars(select(Event.action).order_by(Event.occurred_at)).all()
    refused = db.scalar(select(Event.details).where(Event.action == "job.described"))

    assert list(actions)[-2:] == ["job.created", "job.described"]
    assert refused is not None
    assert refused["protected_trait_refused"] is True


def test_llm_failure_saves_nothing_and_says_so(client: TestClient, db: Session) -> None:
    job_id = _create(client)
    app.dependency_overrides[get_gateway] = lambda: _BrokenGateway(Settings(), lambda: db)

    response = client.post(f"/jobs/{job_id}/messages", json={"text": "SQL"})

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "llm_unavailable",
            "message": "The assistant did not answer. Please try again.",
        }
    }
    assert db.scalar(select(func.count()).select_from(JobMessage)) == 0


def test_unknown_job_is_404(client: TestClient) -> None:
    response = client.get("/jobs/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_empty_message_is_rejected(client: TestClient) -> None:
    response = client.post(f"/jobs/{_create(client)}/messages", json={"text": ""})

    assert response.status_code == 422

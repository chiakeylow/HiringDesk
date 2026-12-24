from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.events import Event
from app.llm.gateway import LlmGateway, LlmUnavailableError, get_gateway
from app.main import app
from app.modules.jobs.models import JobVersion

DESCRIPTION = (
    "A junior data analyst for our retail team. Good at SQL, some Python. "
    "Gets along with store managers. $3,800 to $4,600."
)


def _ok(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json()


def _described_job(client: TestClient) -> str:
    job_id = str(_ok(client.post("/jobs"), 201)["id"])
    _ok(client.post(f"/jobs/{job_id}/messages", json={"text": DESCRIPTION}))
    return job_id


def _ready(client: TestClient) -> tuple[str, dict[str, Any]]:
    job_id = _described_job(client)
    return job_id, _ok(client.post(f"/jobs/{job_id}/finish-describing"))


def _settings(view: dict[str, Any], weights: list[int], **changes: Any) -> dict[str, Any]:
    return {
        "weights": {s["id"]: w for s, w in zip(view["skills"], weights, strict=True)},
        "filters": view["filters"],
        "pass_mark": view["pass_mark"],
        "reply_by": view["reply_by"],
    } | changes


def test_finish_describing_makes_a_draft_version_and_test(client: TestClient) -> None:
    _, view = _ready(client)

    assert view["status"] == "awaiting_approval"
    assert view["version"] == 1
    assert view["locked"] is False
    assert [s["name"] for s in view["skills"]] == ["SQL", "Python", "Working with others"]
    assert [s["weight"] for s in view["skills"]] == [34, 33, 33]
    assert view["filters"]["salary_min"] == 3800
    assert len(view["questions"]) == 15
    assert len({q["text"] for q in view["questions"]}) == 15
    for question in view["questions"]:
        assert len(question["options"]) == 4
        # Fake replies put the right answer first; the app must have shuffled them.
        assert question["options"][question["correct_option"]].startswith("The right answer")
    per_skill = {s: sum(q["skill"] == s for q in view["questions"]) for s in ("SQL", "Python")}
    assert per_skill == {"SQL": 5, "Python": 5}


def test_incomplete_job_cannot_finish(client: TestClient) -> None:
    job_id = str(_ok(client.post("/jobs"), 201)["id"])
    response = client.post(f"/jobs/{job_id}/finish-describing")

    assert response.status_code == 400
    assert "job title" in response.json()["error"]["message"]


def test_llm_failure_keeps_the_job_drafting(client: TestClient, db: Session) -> None:
    job_id = _described_job(client)

    class Broken(LlmGateway):
        def run(self, *args: Any, **kwargs: Any) -> Any:
            raise LlmUnavailableError("The assistant did not answer. Please try again.")

    app.dependency_overrides[get_gateway] = lambda: Broken(Settings(), lambda: db)
    response = client.post(f"/jobs/{job_id}/finish-describing")

    assert response.status_code == 503
    db.rollback()
    assert _ok(client.get(f"/jobs/{job_id}"))["status"] == "drafting"
    assert db.scalars(select(JobVersion)).all() == []


def test_save_settings(client: TestClient) -> None:
    job_id, view = _ready(client)
    filters = view["filters"] | {"start_within_days": 30, "work_permit_required": True}

    saved = _ok(
        client.put(
            f"/jobs/{job_id}/approval",
            json=_settings(
                view, [40, 40, 20], filters=filters, pass_mark=60, reply_by="2027-01-15"
            ),
        )
    )

    assert [s["weight"] for s in saved["skills"]] == [40, 40, 20]
    assert saved["weights_total"] == 100
    assert saved["filters"] == filters
    assert (saved["pass_mark"], saved["reply_by"]) == (60, "2027-01-15")


def test_settings_are_checked(client: TestClient) -> None:
    job_id, view = _ready(client)
    url = f"/jobs/{job_id}/approval"
    bad_salary = view["filters"] | {"salary_min": 5000, "salary_max": 4000}

    assert (
        client.put(url, json=_settings(view, [40, 40, 20], filters=bad_salary)).status_code == 400
    )
    assert client.put(url, json=_settings(view, [40, 40, 120])).status_code == 422
    missing = _settings(view, [40, 40, 20])
    missing["weights"].popitem()
    assert client.put(url, json=missing).status_code == 400


def test_edit_question(client: TestClient) -> None:
    job_id, view = _ready(client)
    question = view["questions"][0]
    edit = {"text": "Which join keeps every customer?", "options": ["A", "B", "C", "D"],
            "correct_option": 2}  # fmt: skip

    edited = _ok(client.put(f"/jobs/{job_id}/questions/{question['id']}", json=edit))

    first = edited["questions"][0]
    assert (first["text"], first["options"], first["correct_option"]) == (
        edit["text"], edit["options"], 2,
    )  # fmt: skip
    duplicate = edit | {"text": view["questions"][1]["text"]}
    response = client.put(f"/jobs/{job_id}/questions/{question['id']}", json=duplicate)
    assert response.status_code == 400
    assert "already in the test" in response.json()["error"]["message"]


def test_swap_question_keeps_sub_skill_and_level(client: TestClient) -> None:
    job_id, view = _ready(client)
    old = view["questions"][3]

    swapped = _ok(client.post(f"/jobs/{job_id}/questions/{old['id']}/swap"))

    new = next(q for q in swapped["questions"] if q["id"] == old["id"])
    assert new["text"] != old["text"]
    assert (new["sub_skill"], new["level"]) == (old["sub_skill"], old["level"])
    assert len({q["text"] for q in swapped["questions"]}) == 15


def test_approve_locks_and_new_version_copies(client: TestClient, db: Session) -> None:
    job_id, view = _ready(client)
    url = f"/jobs/{job_id}"
    _ok(client.put(f"{url}/approval", json=_settings(view, [50, 50, 10])))
    refused = client.post(f"{url}/approve")
    assert refused.status_code == 400
    assert "add up to 110" in refused.json()["error"]["message"]

    _ok(client.put(f"{url}/approval", json=_settings(view, [40, 40, 20])))
    approved = _ok(client.post(f"{url}/approve"))
    assert (approved["status"], approved["locked"]) == ("open", True)
    question_id = approved["questions"][0]["id"]
    assert client.post(f"{url}/questions/{question_id}/swap").status_code == 409
    assert client.put(f"{url}/approval", json=_settings(view, [40, 40, 20])).status_code == 409

    second = _ok(client.post(f"{url}/versions"), 201)
    assert (second["version"], second["locked"], second["status"]) == (2, False, "open")
    assert [q["text"] for q in second["questions"]] == [q["text"] for q in approved["questions"]]
    assert [q["options"] for q in second["questions"]] == [
        q["options"] for q in approved["questions"]
    ]
    assert [s["weight"] for s in second["skills"]] == [40, 40, 20]
    actions = set(db.scalars(select(Event.action)).all())
    assert {"job.test_generated", "job.settings_saved", "job.approved"} <= actions
    assert "job.version_created" in actions


def test_jobs_list(client: TestClient) -> None:
    job_id, _ = _ready(client)

    jobs = _ok(client.get("/jobs"))

    assert any(j["id"] == job_id and j["version"] == 1 for j in jobs)

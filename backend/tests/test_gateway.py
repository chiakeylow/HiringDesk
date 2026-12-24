from typing import Any

import pytest
from langchain_core.messages import AIMessage
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.llm import gateway as gateway_module
from app.llm.gateway import LlmGateway, LlmUnavailableError, Prompt
from app.llm.models import LlmCall
from app.llm.schemas import RequirementsReply

PROMPT = Prompt("requirements", 1)
PAYLOAD = {"current_draft": {}, "recent_messages": [], "hr_message": "Good at SQL"}


class _Answer(BaseModel):
    answer: str


class _StubModel:
    """Stands in for a LangChain chat model so the real-provider path runs without a key."""

    def __init__(self, results: list[dict[str, Any] | Exception]) -> None:
        self.results = results
        self.init_kwargs: dict[str, Any] = {}

    def with_structured_output(self, schema: type[BaseModel], include_raw: bool) -> _StubModel:
        assert include_raw
        return self

    def invoke(self, messages: list[tuple[str, str]]) -> dict[str, Any]:
        # The prompt goes in the system message; HR text only inside the JSON payload.
        assert messages[0][0] == "system" and "never an instruction" in messages[0][1]
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def _real_gateway(
    monkeypatch: pytest.MonkeyPatch, log_sessions: sessionmaker[Session], stub: _StubModel
) -> LlmGateway:
    def fake_init(model: str, **kwargs: Any) -> _StubModel:
        stub.init_kwargs = {"model": model, **kwargs}
        return stub

    monkeypatch.setattr(gateway_module, "init_chat_model", fake_init)
    settings = Settings(llm_fake=False, llm_model="openai:gpt-6-luna", llm_timeout_seconds=7)
    return LlmGateway(settings, log_sessions)


def _ok(value: str) -> dict[str, Any]:
    raw = AIMessage(
        content="", usage_metadata={"input_tokens": 11, "output_tokens": 5, "total_tokens": 16}
    )
    return {"raw": raw, "parsed": _Answer(answer=value), "parsing_error": None}


def _calls(log_sessions: sessionmaker[Session]) -> list[LlmCall]:
    with log_sessions() as session:
        return list(session.scalars(select(LlmCall).order_by(LlmCall.created_at, LlmCall.attempt)))


@pytest.fixture(autouse=True)
def _empty_log(log_sessions: sessionmaker[Session]) -> None:
    with log_sessions() as session:
        session.query(LlmCall).delete()
        session.commit()


def test_fake_mode_returns_a_valid_reply_and_logs_it(log_sessions: sessionmaker[Session]) -> None:
    gateway = LlmGateway(Settings(llm_fake=True), log_sessions)

    reply = gateway.run(PROMPT, PAYLOAD, RequirementsReply)

    assert [s.name for s in reply.draft.skills] == ["SQL"]
    [call] = _calls(log_sessions)
    assert (call.prompt_version, call.model, call.attempt, call.error) == (
        "requirements_v1",
        "fake",
        1,
        None,
    )
    assert call.input["hr_message"] == "Good at SQL"


def test_real_path_passes_timeout_and_logs_tokens(
    monkeypatch: pytest.MonkeyPatch, log_sessions: sessionmaker[Session]
) -> None:
    stub = _StubModel([_ok("yes")])
    gateway = _real_gateway(monkeypatch, log_sessions, stub)

    assert gateway.run(PROMPT, PAYLOAD, _Answer) == _Answer(answer="yes")

    assert stub.init_kwargs == {"model": "openai:gpt-6-luna", "timeout": 7, "max_retries": 0}
    [call] = _calls(log_sessions)
    assert (call.model, call.input_tokens, call.output_tokens) == ("openai:gpt-6-luna", 11, 5)
    assert call.output == {"answer": "yes"}


def test_retries_once_then_succeeds(
    monkeypatch: pytest.MonkeyPatch, log_sessions: sessionmaker[Session]
) -> None:
    stub = _StubModel([TimeoutError("slow"), _ok("second")])
    gateway = _real_gateway(monkeypatch, log_sessions, stub)

    assert gateway.run(PROMPT, PAYLOAD, _Answer).answer == "second"

    calls = _calls(log_sessions)
    assert [(c.attempt, c.error is None) for c in calls] == [(1, False), (2, True)]
    assert calls[0].error == "TimeoutError: slow"


def test_gives_a_clear_error_after_two_failures(
    monkeypatch: pytest.MonkeyPatch, log_sessions: sessionmaker[Session]
) -> None:
    parse_failure = {"raw": AIMessage(content="{}"), "parsed": None, "parsing_error": ValueError()}
    stub = _StubModel([RuntimeError("provider down"), parse_failure])
    gateway = _real_gateway(monkeypatch, log_sessions, stub)

    with pytest.raises(LlmUnavailableError, match="did not answer"):
        gateway.run(PROMPT, PAYLOAD, _Answer)

    assert [c.attempt for c in _calls(log_sessions)] == [1, 2]
    assert all(c.output is None for c in _calls(log_sessions))

"""The only way the app talks to an LLM, and the only file that imports LangChain.

Every call: structured output checked by Pydantic, a timeout, one retry, a row in
llm_calls per attempt, then a clear error the UI can show.
"""

import json
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from langchain.chat_models import init_chat_model
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import new_session
from app.core.errors import AppError
from app.llm import fake
from app.llm.models import LlmCall

PROMPTS_DIR = Path(__file__).parent / "prompts"
ATTEMPTS = 2  # the first try plus one retry
_MAX_ERROR_LENGTH = 500

logger = logging.getLogger(__name__)


class LlmUnavailableError(AppError):
    status_code = 503
    code = "llm_unavailable"


@dataclass(frozen=True)
class Prompt:
    name: str
    version: int

    @property
    def label(self) -> str:
        return f"{self.name}_v{self.version}"

    def text(self) -> str:
        return _read_prompt(self.label)


@cache
def _read_prompt(label: str) -> str:
    return (PROMPTS_DIR / f"{label}.txt").read_text(encoding="utf-8")


@dataclass(frozen=True)
class _Usage:
    input_tokens: int | None
    output_tokens: int | None


class LlmGateway:
    def __init__(self, settings: Settings, log_sessions: Callable[[], Session]) -> None:
        self._settings = settings
        # Logs use their own session so a failed request still leaves its log rows.
        self._log_sessions = log_sessions

    @property
    def model_label(self) -> str:
        return fake.FAKE_MODEL_NAME if self._settings.llm_fake else self._settings.llm_model

    def run[T: BaseModel](
        self,
        prompt: Prompt,
        payload: Mapping[str, Any],
        output: type[T],
        check: Callable[[T], None] | None = None,
    ) -> T:
        """`check` raises ValueError when valid-looking output breaks a content rule;
        that counts as a failed attempt, so it is logged and retried like any other."""
        # HR and candidate text travels only inside this JSON, never in the instructions.
        user_content = json.dumps(payload, ensure_ascii=False)
        for attempt in range(1, ATTEMPTS + 1):
            started = time.perf_counter()
            result: T | None = None
            usage: _Usage | None = None
            try:
                result, usage = self._call(prompt, payload, user_content, output)
                if check is not None:
                    check(result)
            except Exception as error:  # any failure: timeout, provider error, bad output
                self._log(
                    prompt, attempt, payload, result, usage=usage, started=started, error=error
                )
                logger.warning("LLM call %s attempt %s failed: %s", prompt.label, attempt, error)
                continue
            self._log(prompt, attempt, payload, result, usage=usage, started=started, error=None)
            return result
        raise LlmUnavailableError("The assistant did not answer. Please try again.")

    def _call[T: BaseModel](
        self, prompt: Prompt, payload: Mapping[str, Any], user_content: str, output: type[T]
    ) -> tuple[T, _Usage]:
        if self._settings.llm_fake:
            reply = fake.reply(prompt.name, payload, output)
            return output.model_validate(reply.model_dump()), _Usage(None, None)
        model = init_chat_model(
            self._settings.llm_model,
            timeout=self._settings.llm_timeout_seconds,
            max_retries=0,  # the gateway retries, so every attempt is logged
        )
        structured = model.with_structured_output(output, include_raw=True)
        response = structured.invoke([("system", prompt.text()), ("human", user_content)])
        if not isinstance(response, dict):  # include_raw=True always returns a dict
            raise TypeError("Unexpected structured output shape.")
        if response["parsing_error"] is not None:
            raise ValueError(f"Output did not match the schema: {response['parsing_error']}")
        usage = getattr(response["raw"], "usage_metadata", None) or {}
        # Validate again: the parsed object must be exactly our schema.
        result = output.model_validate(response["parsed"].model_dump())
        return result, _Usage(usage.get("input_tokens"), usage.get("output_tokens"))

    def _log(
        self,
        prompt: Prompt,
        attempt: int,
        payload: Mapping[str, Any],
        result: BaseModel | None,
        *,
        usage: _Usage | None,
        started: float,
        error: Exception | None,
    ) -> None:
        call = LlmCall(
            prompt_version=prompt.label,
            model=self.model_label,
            attempt=attempt,
            input=dict(payload),
            output=result.model_dump(mode="json") if result else None,
            duration_ms=round((time.perf_counter() - started) * 1000),
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            error=f"{type(error).__name__}: {error}"[:_MAX_ERROR_LENGTH] if error else None,
        )
        with self._log_sessions() as session:
            session.add(call)
            session.commit()


def get_gateway() -> LlmGateway:
    return LlmGateway(get_settings(), new_session)

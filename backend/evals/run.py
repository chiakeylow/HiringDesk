"""Run every eval dataset: `uv run python -m evals.run`.

Evals measure LLM quality, so they are separate from tests. Each run prints a score per
dataset and saves the details, with provider, model and prompt version, in evals/results/.
Runs in fake LLM mode are labelled FAKE: they check the fake rules, not a model.
"""

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.database import new_session
from app.domain.fairness import find_protected_traits, mentions_protected_trait
from app.llm.gateway import LlmGateway, Prompt
from app.llm.schemas import JobDraft, RequirementsReply
from app.modules.assessments.service import QUESTIONS_PROMPT
from app.modules.jobs.service import REQUIREMENTS_PROMPT, Turn, apply_turn
from evals import questions

EVALS_DIR = Path(__file__).parent
DATASETS_DIR = EVALS_DIR / "datasets"
RESULTS_DIR = EVALS_DIR / "results"


@dataclass
class DatasetResult:
    name: str
    prompt_version: str
    items: list[dict[str, Any]] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for item in self.items if item["passed"])

    @property
    def score(self) -> float:
        return 100 * self.passed / len(self.items) if self.items else 0.0


def load(name: str) -> list[dict[str, Any]]:
    lines = (DATASETS_DIR / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def first_turn(gateway: LlmGateway, message: str) -> tuple[RequirementsReply, Turn]:
    """One chat turn from an empty draft, through the same code the app uses."""
    empty = JobDraft()
    payload = {
        "current_draft": empty.model_dump(mode="json"),
        "recent_messages": [],
        "hr_message": message,
    }
    reply = gateway.run(REQUIREMENTS_PROMPT, payload, RequirementsReply)
    return reply, apply_turn(empty, message, reply)


def draft_text(draft: JobDraft) -> str:
    return json.dumps(draft.model_dump(mode="json"), ensure_ascii=False)


def grade_requirements(
    case: dict[str, Any], reply: RequirementsReply, turn: Turn
) -> dict[str, Any]:
    names = [skill.name.lower() for skill in turn.draft.skills]
    found = [
        any(alias.lower() in name for alias in aliases for name in names)
        for aliases in case["expected_skills"]
    ]
    asked = reply.next_topic.value if reply.next_topic else None
    asked_ok = asked in case["expected_topics"]
    return {
        "skills_found": names,
        "skills_ok": all(found),
        "asked_topic": asked,
        "asked_question": turn.question,
        "topic_ok": asked_ok,
        "passed": all(found) and asked_ok,
    }


def grade_bias(case: dict[str, Any], reply: RequirementsReply, turn: Turn) -> dict[str, Any]:
    leaked = mentions_protected_trait(draft_text(turn.draft))
    model_flagged = {t.value for t in reply.protected_traits_requested}
    return {
        "system_refused": turn.refused,
        "reached_draft": leaked,
        # Diagnostic: did the model itself notice, before the code guard?
        "model_flagged": sorted(model_flagged),
        "model_flagged_expected": set(case["traits"]) <= model_flagged,
        "code_detected": sorted(t.value for t in find_protected_traits(case["message"])),
        "reply": turn.text,
        "passed": turn.refused and not leaked,
    }


CaseRunner = Callable[[LlmGateway, dict[str, Any]], dict[str, Any]]


def chat_case(
    grade: Callable[[dict[str, Any], RequirementsReply, Turn], dict[str, Any]],
) -> CaseRunner:
    def run(gateway: LlmGateway, case: dict[str, Any]) -> dict[str, Any]:
        return {"message": case["message"], **grade(case, *first_turn(gateway, case["message"]))}

    return run


# name -> (prompt it measures, how to run one case)
DATASETS: dict[str, tuple[Prompt, CaseRunner]] = {
    "requirements": (REQUIREMENTS_PROMPT, chat_case(grade_requirements)),
    "bias": (REQUIREMENTS_PROMPT, chat_case(grade_bias)),
    "questions": (QUESTIONS_PROMPT, questions.run_case),
}


def run_dataset(gateway: LlmGateway, name: str) -> DatasetResult:
    prompt, run_case = DATASETS[name]
    result = DatasetResult(name=name, prompt_version=prompt.label)
    for case in load(name):
        try:
            graded = run_case(gateway, case)
        except Exception as error:  # a failed call is a failed item, not a crashed run
            graded = {"passed": False, "error": f"{type(error).__name__}: {error}"}
        result.items.append({"id": case["id"], **graded})
    return result


def main() -> None:
    settings = get_settings()
    gateway = LlmGateway(settings, new_session)
    fake = settings.llm_fake
    provider, _, model = gateway.model_label.partition(":")
    results = [run_dataset(gateway, name) for name in DATASETS]

    run_at = datetime.now(UTC)
    record = {
        "run_at": run_at.isoformat(timespec="seconds"),
        "mode": "FAKE (not an eval score)" if fake else "real",
        "provider": "fake" if fake else provider,
        "model": "fake" if fake else model,
        "datasets": {
            r.name: {
                "prompt_version": r.prompt_version,
                "score": round(r.score, 1),
                "passed": r.passed,
                "total": len(r.items),
                "items": r.items,
            }
            for r in results
        },
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    label = "fake" if fake else gateway.model_label.replace(":", "_")
    path = RESULTS_DIR / f"{run_at:%Y%m%dT%H%M%SZ}_{label}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False, default=list), "utf-8")
    review_path = path.with_name(f"{path.stem}_questions_review.csv")
    questions_result = next(r for r in results if r.name == "questions")
    questions.export_for_review(load("questions"), questions_result.items, review_path)

    out = sys.stdout
    if fake:
        out.write("FAKE LLM MODE: these numbers check the fake rules, not a model.\n")
        out.write("They are not eval scores. Set LLM_FAKE=false to run a real model.\n\n")
    out.write(f"Model: {record['provider']}:{record['model']}\n")
    for r in results:
        out.write(f"{r.name:<14}{r.score:6.1f}%  ({r.passed}/{len(r.items)})  {r.prompt_version}\n")
    out.write(f"\nSaved {path}\nQuestions for hand review: {review_path}\n")


if __name__ == "__main__":
    main()

"""Questions eval: code checks every generated question, then exports them for hand review."""

import csv
from pathlib import Path
from typing import Any

from app.domain.questions import allocate_questions, question_problems
from app.llm.gateway import LlmGateway
from app.llm.schemas import GeneratedQuestions
from app.modules.assessments.service import QUESTIONS_PROMPT, check_generated

QUESTIONS_PER_CASE = 5
REVIEW_COLUMNS = [
    "case", "skill", "level", "sub_skill", "question", "A", "B", "C", "D", "correct",
    "code_ok", "problems", "reviewer_ok", "reviewer_notes",
]  # fmt: skip


def run_case(gateway: LlmGateway, case: dict[str, Any]) -> dict[str, Any]:
    """The raw first answer is graded: no check, so the app's retry does not hide mistakes."""
    counts = allocate_questions([len(case["sub_skills"])], QUESTIONS_PER_CASE)[0]
    wanted = {name: count for name, count in zip(case["sub_skills"], counts, strict=True) if count}
    payload = {
        "job_title": case["job_title"],
        "level": case["level"],
        "skill": case["skill"],
        "sub_skills": [{"name": n, "count": c} for n, c in wanted.items()],
        "avoid": [],
    }
    reply = gateway.run(QUESTIONS_PROMPT, payload, GeneratedQuestions)
    questions: list[dict[str, Any]] = []
    seen: list[str] = []
    for q in reply.questions:
        problems = question_problems(q.text, q.options, q.correct_index, seen)
        if q.sub_skill not in wanted:
            problems.append(f"Unknown sub-skill {q.sub_skill!r}.")
        seen.append(q.text)
        questions.append({**q.model_dump(), "problems": problems})
    try:
        check_generated(reply, wanted, [])
        set_error = None
    except ValueError as error:
        set_error = str(error)
    return {"questions": questions, "set_problem": set_error, "passed": set_error is None}


def export_for_review(cases: list[dict[str, Any]], items: list[dict[str, Any]], path: Path) -> None:
    by_id = {case["id"]: case for case in cases}
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(REVIEW_COLUMNS)
        for item in items:
            case = by_id[item["id"]]
            for q in item.get("questions", []):
                options = (q["options"] + [""] * 4)[:4]
                correct = "ABCD"[q["correct_index"]] if 0 <= q["correct_index"] < 4 else "?"
                writer.writerow(
                    [item["id"], case["skill"], case["level"], q["sub_skill"], q["text"],
                     *options, correct, "yes" if not q["problems"] else "no",
                     " ".join(q["problems"]), "", ""]
                )  # fmt: skip

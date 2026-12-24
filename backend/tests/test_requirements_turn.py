from app.domain.fairness import ProtectedTrait
from app.domain.requirements import TOPIC_QUESTIONS, Level, StartWindow, Topic
from app.llm.schemas import JobDraft, RequirementsReply, SkillRequirement
from app.modules.jobs.service import DONE_TEXT, REFUSAL_QUESTION, apply_turn

SQL = SkillRequirement(name="SQL", sub_skills=["Joins"])


def _reply(draft: JobDraft, **changes: object) -> RequirementsReply:
    base = RequirementsReply(
        draft=draft,
        acknowledgement="I've added SQL.",
        next_topic=Topic.LEVEL,
        next_question="What level is the job?",
        suggested_answers=["Junior", "Mid", "Senior", "Lead"],
    )
    return base.model_copy(update=changes)


def _complete_draft() -> JobDraft:
    return JobDraft(
        title="Junior Data Analyst",
        duties=["Write SQL"],
        needs=["Good SQL"],
        skills=[SQL],
        level=Level.JUNIOR,
        salary_min=3800,
        salary_max=4600,
        start=StartWindow.WITHIN_1_MONTH,
        work_permit_required=True,
        pass_mark=60,
    )


def test_protected_trait_is_refused_even_if_the_llm_misses_it() -> None:
    reply = _reply(JobDraft(skills=[SQL], duties=["Write SQL"]))

    turn = apply_turn(JobDraft(), "Good at SQL. Prefer young, female.", reply)

    assert turn.refused
    assert "I can't use age or gender" in turn.text
    assert turn.question == REFUSAL_QUESTION
    assert turn.suggested_answers == []


def test_protected_text_from_the_llm_never_reaches_the_draft() -> None:
    leaky = JobDraft(
        title="Young Female Analyst",
        summary="Join our young team.",
        duties=["Write SQL", "Be a woman who fits in"],
        needs=["Good SQL", "Under 30 years old"],
        skills=[SQL, SkillRequirement(name="Being young", sub_skills=["Energy"])],
    )
    previous = JobDraft(title="Data Analyst")
    reply = _reply(leaky, protected_traits_requested=[ProtectedTrait.AGE])

    turn = apply_turn(previous, "young woman please", reply)

    assert turn.draft.title == "Data Analyst"
    assert turn.draft.summary == ""
    assert turn.draft.duties == ["Write SQL"]
    assert turn.draft.needs == ["Good SQL"]
    assert [s.name for s in turn.draft.skills] == ["SQL"]


def test_acknowledgement_that_mentions_a_trait_is_replaced() -> None:
    reply = _reply(JobDraft(skills=[SQL]), acknowledgement="I've noted you want young people.")

    turn = apply_turn(JobDraft(), "young people", reply)

    assert "young" not in turn.text.lower()


def test_uses_the_llm_question_when_its_topic_is_missing() -> None:
    turn = apply_turn(JobDraft(), "SQL", _reply(JobDraft(skills=[SQL], duties=["Write SQL"])))

    assert turn.question == "What level is the job?"
    assert turn.suggested_answers == ["Junior", "Mid", "Senior"]


def test_falls_back_to_the_first_missing_topic() -> None:
    reply = _reply(JobDraft(skills=[SQL]), next_topic=Topic.SALARY, next_question=None)

    turn = apply_turn(JobDraft(), "SQL", reply)

    assert turn.question == TOPIC_QUESTIONS[Topic.DUTIES].question


def test_says_when_nothing_is_missing() -> None:
    complete = _complete_draft()
    reply = _reply(complete, next_topic=None, next_question=None, acknowledgement="Done.")

    turn = apply_turn(complete, "60% is fine", reply)

    assert turn.question is None
    assert turn.text == f"Done. {DONE_TEXT}"


def test_highlights_only_what_changed() -> None:
    previous = JobDraft(duties=["Write SQL"], needs=["Good SQL"], skills=[SQL])
    updated = previous.model_copy(
        update={"needs": ["Good SQL", "Works well with others"], "salary_min": 1, "salary_max": 2}
    )

    turn = apply_turn(previous, "salary 1 to 2", _reply(updated))

    assert turn.highlight.items == ["Works well with others"]
    assert turn.highlight.fields == ["salary"]

"""The seeded sample data must reproduce the scores in the Shortlist design."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.scoring import (
    Answers,
    MatchResult,
    ScoringQuestion,
    display_percent,
    score_application,
)
from app.domain.statuses import ApplicationStatus
from app.modules.assessments.models import Answer, Application, Question
from app.modules.jobs.models import Job, Skill, SubSkill
from scripts.seed import seed

# From design/Shortlist.png: name -> (match, SQL, Python, Working with others).
DESIGN_SCORES = {
    "Priya Nair": (93, 100, 83, 100),
    "Daniel Koh": (80, 83, 83, 67),
    "Mei Tan": (73, 67, 83, 67),
    "Arif Rahman": (67, 83, 50, 67),
    "Jonas Lim": (53, 50, 33, 100),
    "Hana Wong": (40, 33, 50, 33),
}


def _score(db: Session, application: Application) -> MatchResult:
    rows = db.execute(
        select(Question.id, Skill.name, SubSkill.name, Question.correct_option, Skill.weight)
        .join(SubSkill, Question.sub_skill_id == SubSkill.id)
        .join(Skill, SubSkill.skill_id == Skill.id)
        .where(Skill.version_id == application.job_version_id)
    ).all()
    questions = [ScoringQuestion(qid, skill, sub, correct) for qid, skill, sub, correct, _ in rows]
    weights = {skill: weight for _, skill, _, _, weight in rows}
    answers: Answers = {
        question_id: chosen
        for question_id, chosen in db.execute(
            select(Answer.question_id, Answer.chosen_option).where(
                Answer.application_id == application.id
            )
        )
    }
    return score_application(questions, weights, answers)


def test_seed_matches_the_shortlist_design(db: Session) -> None:
    assert seed(db)

    applications = db.scalars(select(Application)).all()
    shown = {}
    for application in applications:
        result = _score(db, application)
        shown[application.candidate_name] = (
            display_percent(result.match),
            *(display_percent(skill.score) for skill in result.skills),
        )

    assert shown == DESIGN_SCORES


def test_daniel_sub_skills_match_the_report_design(db: Session) -> None:
    seed(db)
    daniel = db.scalars(select(Application).where(Application.candidate_name == "Daniel Koh")).one()

    result = _score(db, daniel)

    sub_skills = {
        name: (tally.correct, tally.total)
        for skill in result.skills
        for name, tally in skill.sub_skills.items()
    }
    assert sub_skills == {
        "Basic queries": (2, 2),
        "Joins": (2, 2),
        "Query speed": (1, 2),
        "Syntax": (2, 2),
        "Debugging": (1, 2),
        "Problem solving": (2, 2),
        "Communication": (1, 1),
        "Disagreement": (0, 1),
        "Asking for help": (1, 1),
    }
    assert daniel.test_finished_at and daniel.test_started_at
    assert (daniel.test_finished_at - daniel.test_started_at).seconds == 13 * 60


def test_seed_runs_only_once(db: Session) -> None:
    assert seed(db)
    assert not seed(db)
    assert db.scalar(select(func.count()).select_from(Job)) == 1


def test_seeded_questions_have_four_options_and_one_correct(db: Session) -> None:
    seed(db)

    questions = db.scalars(select(Question)).all()

    assert len(questions) == 15
    for question in questions:
        assert len(question.options) == 4
        assert len(set(question.options)) == 4
        assert 0 <= question.correct_option < 4


def test_options_are_not_always_in_the_same_place(db: Session) -> None:
    seed(db)

    positions = set(db.scalars(select(Question.correct_option)))

    assert len(positions) > 1


def test_seed_stores_only_token_hashes(db: Session) -> None:
    seed(db)

    hashes = db.scalars(select(Application.token_hash)).all()

    assert all(len(h) == 64 and int(h, 16) >= 0 for h in hashes)
    assert len(set(hashes)) == len(hashes)


def test_pass_mark_shortlists_without_removing_anyone(db: Session) -> None:
    seed(db)

    statuses = dict(db.execute(select(Application.candidate_name, Application.status)).all())

    assert statuses == {
        "Priya Nair": ApplicationStatus.SHORTLISTED,
        "Daniel Koh": ApplicationStatus.SHORTLISTED,
        "Mei Tan": ApplicationStatus.SHORTLISTED,
        "Arif Rahman": ApplicationStatus.SHORTLISTED,
        "Jonas Lim": ApplicationStatus.SCORED,
        "Hana Wong": ApplicationStatus.SCORED,
    }

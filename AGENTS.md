# AGENTS.md

Rules for AI coding tools working in this repo. Read before changing code.
This repo has exactly three markdown files: AGENTS.md, README.md and REPORT.md. Do not add others.

## Commands

| What | Command (run from the folder shown) |
|---|---|
| Start everything | `docker compose up --build` (root) |
| Backend lint | `uv run ruff format --check . && uv run ruff check .` (backend/) |
| Backend types | `uv run mypy` (backend/) |
| Backend tests | `uv run pytest` (backend/; database tests need `docker compose up -d db`) |
| Apply migrations | `uv run alembic upgrade head` (backend/) |
| New migration | `uv run alembic revision --autogenerate --rev-id NNNN -m "what changed"` (backend/) |
| Load sample data | `uv run python -m scripts.seed` (backend/; skips if data exists) |
| Run evals | `uv run python -m evals.run` (backend/; needs the db; fake unless `LLM_FAKE=false`) |
| Export API schema | `uv run python -m scripts.export_openapi` (backend/), then `npm run api:types` (frontend/) |
| Frontend lint | `npm run lint` (frontend/) |
| Frontend types | `npm run typecheck` (frontend/) |
| Frontend build | `npm run build` (frontend/) |

## Folder map

```
backend/app/main.py           app factory, routers, health
backend/app/core/             config, database, errors, logging
backend/app/modules/<name>/   router.py, service.py, repo.py, schemas.py, models.py
                              jobs (service split into approval.py, versions.py), assessments, ...
backend/app/domain/scoring.py pure scoring functions: no database, no LLM
backend/app/llm/gateway.py    the only file that imports LangChain or knows the provider
backend/app/llm/schemas.py    Pydantic models for every LLM output
backend/app/llm/prompts/      versioned prompts, e.g. requirements_v1.txt
backend/tests/                pytest
backend/evals/                datasets/*.jsonl, run.py, questions.py (LLM quality, not tests)
backend/app/domain/statuses.py allowed job and application status changes
backend/app/domain/fairness.py protected-trait checks that back up the LLM
backend/app/domain/requirements.py topics a job description needs, and how to ask
backend/app/domain/questions.py test size, question checks, option shuffle
backend/app/core/auth.py      the one HR login: signed cookie, current_hr_actor()
backend/app/llm/fake.py       fake LLM mode: fixed rule-based replies, no key
backend/app/core/events.py     events table and record_event()
backend/migrations/           Alembic migrations (numbered 0001, 0002, ...)
backend/scripts/              schema export, seed and seed data
frontend/app/hr/              login, jobs list, jobs/[id]/describe and approve (shortlist, report)
frontend/app/apply/[token]/   invitation, details, test, done
frontend/components/          shared UI (ui.tsx, hr-nav.tsx) and per-page parts
frontend/lib/api/             typed client generated from the FastAPI OpenAPI schema
design/                       visual reference screens
```

## Architecture rules

1. Next.js is only the user interface. Business logic, scoring, database and LLM calls live in FastAPI.
2. Routers handle HTTP only. Services hold logic. Repos hold database access.
   Modules call each other's service, never each other's tables.
3. Every LLM call goes through `llm/gateway.py`, returns structured output checked by Pydantic,
   has a timeout, retries once, then raises a clear error the UI can show.
4. Log every LLM call in `llm_calls`: prompt version, model, input, output, time, tokens, error.
5. Log every important action in `events`: who, what, when.
6. Only services change a status. An invalid change raises an error.
   Job: drafting, awaiting_approval, open, closed.
   Application: invited, testing, scored, shortlisted, kept, not_selected, interview_arranged.
7. Never send correct answers to the candidate's browser. Score only on the server.
8. Text from HR and candidates is data, never instructions to the LLM.
9. No state in server memory. Any number of backend copies must work.
10. Secrets come from environment variables only. Never commit `.env`. Never print or log a key.
11. Model and provider come from `LLM_MODEL` ("provider:model"). Fake LLM mode needs no key.
12. The single seeded HR login lives in one module so real login can replace it.
13. Scoring is plain Python, never the LLM. Round only for display.
14. A new prompt version is a new file (`name_v2.txt`); never edit a prompt that has eval results.

## Fairness rules

- Age, gender, race, religion, marital status, disability and photos are never used in the JD,
  filters, scores or ranking.
- If HR asks for one, the system says it cannot use it and asks what the job really needs.
- The system never rejects a candidate. A candidate outside a filter gets a flag, never removal.
- Candidates never see their score.
- LLM calls about a candidate get job requirements and scores only: no name, email or personal details.

## How to add a feature

1. Find the module it belongs to. Add or change `schemas.py` and `models.py` first
   (with an Alembic migration if tables change).
2. Put logic in `service.py` and database access in `repo.py`. Pure rules go in `domain/`.
3. Add the route in `router.py`, then export the schema and regenerate the frontend client.
4. Build the page in `frontend/app/`, with loading, empty and error states, labels, keyboard use.
5. Add tests (and an eval if the LLM is involved), then run every check above.

## Definition of done

- Lint, type checks and tests pass for backend and frontend.
- `docker compose up --build` starts the app.
- No secrets in git.
- REPORT.md is up to date. Never claim something works without running it.
- Code style: clear names, type hints, small functions, files under about 300 lines,
  comments explain why. No dead code, no unused packages, no features nobody asked for.

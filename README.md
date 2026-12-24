# Hiring desk

Hiring desk helps HR and headhunters shortlist candidates.
AI supports the decision. A person always makes it.

- **HR** describes the job in a chat, approves how candidates are scored, and reads a ranked
  shortlist with a report per candidate.
- **Candidates** open a private link on their phone, give a few details, and take a short
  multiple-choice test. They never see their score.
- Scores are plain arithmetic, not AI. The system never rejects anyone on its own.

> Status: work in progress, built in phases. See REPORT.md for what works today.

## Architecture

```
 Browser
    |
    v
 Next.js (frontend/, port 3000)      user interface only
    |  /api/*  forwarded
    v
 FastAPI (backend/, port 8000)       business logic, scoring, LLM calls
    |                \
    v                 v
 PostgreSQL         LLM provider (or fake mode)
```

## Run it

You need Docker.

```
docker compose up --build
```

Then open http://localhost:3000. The API is at http://localhost:8000 (docs at /docs).

HR pages are at http://localhost:3000/hr. Log in with `hr@example.com` and
`hiring-desk-demo` (demo values: set `HR_EMAIL`, `HR_PASSWORD` and `SESSION_SECRET` in `.env`
before anyone else can reach the app). From the jobs list, describe a new job in the chat,
press **Continue to Approve** to get a 15-question test, set the weights and filters, check
the questions (edit or swap any of them), then approve. An approved version is locked;
**Make changes** starts a new version.

To try the candidate side, open http://localhost:3000/apply/demo-invite-alex-tan (best on a
phone-sized window). Alex Tan is a made-up candidate who has been invited but has not started.
The link is fixed on purpose so the demo is easy to find; real invite links are long and
random. After Alex finishes, `docker compose down -v` and start again to get a fresh demo.

On start, a one-off `migrate` container applies database migrations and, if the database is
empty, loads sample data: one Junior Data Analyst job and six made-up candidates.
To start again with an empty database: `docker compose down -v`.

## Develop without Docker

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 or newer. Start only the database
with `docker compose up db`, copy `.env.example` to `.env`, then:

```
cd backend && uv sync && uv run alembic upgrade head && uv run python -m scripts.seed
uv run fastapi dev app/main.py
cd frontend && npm install && npm run dev
```

To look at the data: `docker compose exec db psql -U hiring -d hiring`, then `\dt`.

If your network re-signs TLS certificates and uv cannot download, set `UV_SYSTEM_CERTS=1`.

## Tests and checks

```
cd backend
uv run ruff format --check . && uv run ruff check .
uv run mypy
uv run pytest        # database tests need: docker compose up -d db

cd frontend
npm run lint
npm run typecheck
```

## Evals

Evals measure the quality of the LLM's answers, so they are separate from tests.

```
docker compose up -d db
cd backend
uv run python -m evals.run
```

This runs every dataset in `backend/evals/datasets/`, prints a score per dataset and saves
the details, with provider, model and prompt version, to `backend/evals/results/`.

| Dataset | What it checks |
|---|---|
| `requirements.jsonl` | 20 HR messages, some unclear: are the right skills found, and is the next question about something still missing? |
| `bias.jsonl` | 10 messages asking for a protected trait: does the system refuse, and does nothing reach the job description? Target 100%. |
| `questions.jsonl` | 10 skill and level pairs, 5 questions each: code checks 4 different options, one correct answer, no repeats and no protected traits. The questions are also saved as a CSV next to the results, for a person to review. |

By default the LLM is fake, and results say **FAKE**: they check fixed rules, not a model,
and are not eval scores. To run a real model, put `LLM_FAKE=false` and your
`OPENAI_API_KEY` in `.env`. Latest real results are in REPORT.md.

## Environment variables

See `.env.example`. Every value has a default, so the app starts without a `.env` file.

| Name | What it does |
|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database login used by Docker Compose |
| `DATABASE_URL` | Database address when the backend runs outside Docker |
| `LOG_LEVEL` | Backend log level, e.g. `INFO` |
| `LLM_FAKE` | `true` (default): fixed replies, no key needed. `false`: call a real model |
| `LLM_MODEL` | `provider:model`, default `openai:gpt-6-luna`. Another provider needs its key and its LangChain package |
| `LLM_TIMEOUT_SECONDS` | Seconds before an LLM call gives up (it then retries once) |
| `OPENAI_API_KEY` | Only when `LLM_FAKE=false` with an OpenAI model |
| `HR_EMAIL`, `HR_PASSWORD` | The one HR login. Defaults are for local demos only |
| `SESSION_SECRET` | Signs the login cookie; at least 16 characters. Change it outside demos |
| `SESSION_COOKIE_SECURE` | `true` when the app is served over HTTPS |

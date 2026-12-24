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

Not built yet (phase 2).

## Environment variables

See `.env.example`. Every value has a default, so the app starts without a `.env` file.

| Name | What it does |
|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database login used by Docker Compose |
| `DATABASE_URL` | Database address when the backend runs outside Docker |
| `LOG_LEVEL` | Backend log level, e.g. `INFO` |

# AI Job Hunter

[![CI](https://github.com/Sarthakj23/job-hunter/actions/workflows/ci.yml/badge.svg)](https://github.com/Sarthakj23/job-hunter/actions/workflows/ci.yml)
[![CD](https://github.com/Sarthakj23/job-hunter/actions/workflows/cd.yml/badge.svg)](https://github.com/Sarthakj23/job-hunter/actions/workflows/cd.yml)

Upload a resume, and a LangGraph agent finds matching roles, scores them with
Google Gemini, and **pauses for your approval**. Then it fills the application
forms with Playwright. Nothing is applied to without you choosing it.

A full-stack app in five Docker containers, with CI/CD on GitHub Actions.

```
             ┌────────────── docker compose ───────────────────────────────────────┐
 browser ──▶ │ frontend  nginx :8080 ──/api──▶ backend  FastAPI :8000 ──▶ postgres │
             │ (React + Vite)                     │ enqueue                    ▲     │
             │                                    ▼                            │     │
             │                                  redis ──▶ worker  Celery ──────┘     │
             │                                            LangGraph + Gemini         │
             │                                            + Playwright (Chromium)    │
             └──────────────────────────────────────────────────────────────────────┘
```

| Service | What it does | Code |
|---|---|---|
| **frontend** | React UI: start a run, review the shortlist, approve, track applications | [`frontend/`](frontend) |
| **backend** | REST API, resume uploads, serves screenshots, keeps run state in Postgres | [`backend/app/`](backend/app) |
| **worker** | Runs the LangGraph agent from a queue; one browser session at a time | [`backend/worker/`](backend/worker), [`backend/agent/`](backend/agent) |
| **postgres** | Runs, shortlisted jobs, applications, and LangGraph checkpoints | — |
| **redis** | Task queue between the API and the worker | — |

## Quick start (Docker)

```bash
cp .env.example .env        # add GEMINI_API_KEY (and TAVILY_API_KEY if you have one)
make up                     # = docker compose up --build -d --wait
```

- App: http://localhost:8080
- API docs (OpenAPI): http://localhost:8000/api/docs

`make logs` follows every container, `make ps` shows health, `make down` stops,
`make clean` also deletes the volumes.

To run the images CI published instead of building them: `make pull`.

## How a run flows

1. **Upload**: `POST /api/runs` saves the PDF, inserts a `queued` run, and enqueues `start_run`.
2. **Worker**: parses the resume, searches, and scores, updating the run's status after each
   step (`parsing → searching → scoring`). It stops at the graph's `interrupt()`,
   saves the shortlist, and marks the run `awaiting_approval`.
3. **You approve** jobs in the UI (`POST /api/runs/{id}/approve`) and pick *fill and stop* or
   *fill and submit*.
4. **Worker** resumes the same LangGraph thread from its Postgres checkpoint, fills each form,
   screenshots it, and records one `applications` row per job.

## CI/CD

| Workflow | Trigger | What it does |
|---|---|---|
| [`ci.yml`](.github/workflows/ci.yml) | every push / PR | **Backend:** ruff lint + format check, pytest with coverage against a real Postgres service. **Frontend:** ESLint, type-check, and production build. **Docker:** builds all three images, with layer caching. **Compose smoke test:** boots the stack, checks health through nginx, checks the SPA's deep links, and uploads a resume to confirm it reaches Postgres and the Redis queue. |
| [`cd.yml`](.github/workflows/cd.yml) | after CI passes on `main`, or a `v*.*.*` tag | Builds and pushes `job-hunter-{backend,worker,frontend}` to GitHub Container Registry, tagged `latest` + `sha-<commit>` (+ semver on tags) |
| [`dependabot.yml`](.github/dependabot.yml) | weekly | Update PRs for pip, npm, Docker base images and Actions |

Run the same checks locally with `make ci`.

## Local development (without Docker)

**Backend** (Python 3.12):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements/worker.txt -r requirements/dev.txt
playwright install chromium

pytest                      # SQLite by default; CI uses Postgres
uvicorn app.main:app --reload
# separately, with Redis running:
PYTHONPATH=. celery -A worker.tasks:celery_app worker -Q runs --concurrency=1
```

**Frontend:**

```bash
cd frontend && npm install
npm run dev                                 # http://localhost:5173, uses the built-in mock API
VITE_USE_MOCKS=false npm run dev            # talks to the backend on :8000
```

The agent also still runs on its own from the terminal:
`cd backend && python -m agent.graph resume.pdf --location Mumbai`.

## Project layout

```
backend/
  app/            FastAPI: config, SQLAlchemy models, schemas, routes, Celery client
  worker/         Celery tasks + runner that drives the graph and mirrors it into Postgres
  agent/          LangGraph graph (graph.py) and the Playwright apply tool
  tests/          pytest: API, runner, and a real-graph pause → approve → resume test
  requirements/   api.txt (API image), worker.txt (+ agent), dev.txt (+ test tools)
  Dockerfile, Dockerfile.worker
frontend/         React 19 + Vite + TypeScript, nginx Dockerfile
.github/          CI, CD, Dependabot
docker-compose.yml, Makefile
ARCHITECTURE.md   design decisions and why
```

## Configuration

| Variable | Used by | Default |
|---|---|---|
| `GEMINI_API_KEY` | worker | — (required for real runs) |
| `TAVILY_API_KEY` | worker | — (falls back to DuckDuckGo) |
| `GEMINI_MODEL` / `GEMINI_FAST_MODEL` | worker | `gemini-3.7-flash` / `gemini-3.5-flash-lite` |
| `GEMINI_REQUESTS_PER_MINUTE` | worker | `12` (raise it on a paid key) |
| `GEMINI_TIMEOUT_SECONDS` / `GEMINI_SCORING_BUDGET_SECONDS` | worker | `45` / `300` |
| `POSTGRES_PASSWORD` | compose | `jobhunter` |
| `DATABASE_URL`, `REDIS_URL` | backend, worker | set by compose |
| `MAX_UPLOAD_MB` | backend | `10` |

## First run

Leave the mode on **"Fill the form and stop"**. The worker completes each form and
screenshots it without submitting; the screenshots show up on the Applications page.
Switch to "Fill and submit" only once you've checked the selectors work for that board.
See [ARCHITECTURE.md](ARCHITECTURE.md) for what the agent does not handle (Workday,
LinkedIn, custom questions) and why.

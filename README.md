# TAVORA AI

A bilingual AI operations workspace for the TAVORA home-fragrance brand.

## Project structure
- `frontend/`: responsive bilingual dashboard (static HTML/CSS/JS).
- `backend/app/main.py`: FastAPI service, specialist-agent registry, task and approval API, SQLite persistence, and optional OpenAI-powered planning.

## Run locally

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

Open `frontend/index.html` or serve the frontend:

```bash
python -m http.server 5500 --directory frontend
```

In dashboard Settings, set the API URL to `http://localhost:8000`.

## Enable AI planning
Set these variables in the backend host's secret/environment settings:

- `OPENAI_API_KEY`: your private API key (never commit it).
- `OPENAI_MODEL`: optional; defaults to `gpt-4o-mini`.
- `DATABASE_PATH`: optional; defaults to `./data/tavora.db`.
- `CORS_ORIGINS`: comma-separated allowed frontend origins. Replace `*` with your deployed dashboard domain in production.

The `/api/orchestrate` endpoint generates a plan when an API key is configured. Without a key, it clearly returns a demo plan. It does not publish content, send messages, spend money, or perform external account actions.

## Persistence and deployment
Tasks and approvals are stored in SQLite. For hosted deployment, attach a persistent disk and set `DATABASE_PATH` to a path on that disk. Without a persistent disk, data may be lost when the service is redeployed or restarted.

Deploy the backend separately as a Python web service. GitHub Pages hosts only the static dashboard; it cannot run FastAPI. Set the backend URL in dashboard Settings and configure `CORS_ORIGINS` to the exact Pages origin.

## Current limitations
- The dashboard can be published on GitHub Pages, but the backend still needs a separate host.
- AI-generated planning requires a paid/active model API account and a server-side API key.
- Agents currently generate plans and manage task records; they do not yet autonomously operate Gmail, social accounts, payment systems, or the website.
- Add authentication and role-based access before exposing the backend publicly.

## Security
- Never put API keys or passwords in frontend code or Git.
- Keep CORS restricted to the deployed dashboard domain.
- Require human approval for publishing, messaging, spending, and account changes.
- Demo mode does not execute external actions.

# TAVORA AI

A bilingual AI operations workspace for the TAVORA brand.

## Architecture
- `frontend/`: responsive dashboard (vanilla HTML/CSS/JS; no build step).
- `backend/`: FastAPI service with agent registry, task orchestration, approvals, and health endpoints.
- The initial agent runtime is provider-neutral. Connect an LLM by setting `AI_PROVIDER` and `OPENAI_API_KEY` on the server. Never place secrets in frontend code.

## Run locally
### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

### Frontend
Open `frontend/index.html` in a browser, or serve the folder:
```bash
python -m http.server 5500 --directory frontend
```
Set the API base URL in Settings (stored in this browser only) to `http://localhost:8000`.

## Deployment
Deploy the backend as a Python web service (Render, Railway, Fly.io, etc.) and the frontend as a static site (Vercel, Netlify, GitHub Pages). Configure CORS to allow the frontend domain. Add secrets only in the backend host's environment settings.

## Current capability
The dashboard includes a functional local demo mode, task creation, agent directory, activity feed, and approval queue. The API provides a safe orchestration scaffold and deterministic demo responses. Real model execution, persistent database storage, authentication, and external integrations must be configured before production use.

## Safety
- Never commit API keys, passwords, tokens, or customer data.
- Human approval is required for actions marked as sensitive.
- Demo mode does not execute external actions.

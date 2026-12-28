from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

APP_VERSION = "0.2.0"
DB_PATH = Path(os.getenv("DATABASE_PATH", "./data/tavora.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="TAVORA AI API",
    version=APP_VERSION,
    description="Bilingual AI operations and agent planning API.",
)

origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


class TaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    awaiting_approval = "awaiting_approval"
    completed = "completed"
    failed = "failed"


class Agent(BaseModel):
    id: str
    name: str
    role: str
    description: str
    status: str = "standby"


class TaskCreate(BaseModel):
    title: str = Field(min_length=4, max_length=500)
    description: str = Field(default="", max_length=5000)
    agent_id: str = "ceo"
    requires_approval: bool = False


class Task(BaseModel):
    id: str
    title: str
    description: str
    agent_id: str
    status: TaskStatus
    requires_approval: bool
    created_at: str


class ApprovalDecision(BaseModel):
    approved: bool
    note: str = Field(default="", max_length=1000)


AGENTS = [
    Agent(id="ceo", name="CEO Orchestrator", role="Strategy & coordination", description="Understands goals, breaks work into tasks, and coordinates specialist agents."),
    Agent(id="marketing", name="Marketing Agent", role="Growth strategy", description="Positioning, campaigns, launches, and go-to-market planning."),
    Agent(id="social", name="Social Media Agent", role="Content & community", description="Content calendars, captions, channel planning, and community workflows."),
    Agent(id="creative", name="Creative Agent", role="Brand & visual direction", description="Creative briefs, brand consistency, and campaign concepts."),
    Agent(id="sales", name="Sales Agent", role="Revenue operations", description="Lead workflows, sales enablement, and conversion improvement."),
    Agent(id="support", name="Customer Support Agent", role="Arabic & English support", description="Customer response drafts, FAQs, and escalation workflows."),
    Agent(id="research", name="Research Agent", role="Market intelligence", description="Competitor research, audience insights, and evidence-backed summaries."),
    Agent(id="analytics", name="Analytics Agent", role="Data & performance", description="KPI reporting, trend analysis, and experiment measurement."),
    Agent(id="website", name="Website Agent", role="Digital experience", description="Website audits, content planning, and implementation task breakdowns."),
]


@contextmanager
def db():
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize_database():
    with db() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                agent_id TEXT NOT NULL,
                status TEXT NOT NULL,
                requires_approval INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS approvals (
                task_id TEXT PRIMARY KEY REFERENCES tasks(id),
                status TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                decided_at TEXT
            )
        """)


@app.on_event("startup")
def startup():
    initialize_database()


def task_from_row(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        agent_id=row["agent_id"],
        status=row["status"],
        requires_approval=bool(row["requires_approval"]),
        created_at=row["created_at"],
    )


@app.get("/")
def root():
    return {"name": "TAVORA AI API", "version": APP_VERSION, "docs": "/docs", "status": "operational"}


@app.get("/health")
def health():
    try:
        with db() as connection:
            connection.execute("SELECT 1")
        return {"status": "ok", "database": "connected", "version": APP_VERSION, "timestamp": datetime.now(timezone.utc).isoformat()}
    except sqlite3.Error:
        raise HTTPException(status_code=503, detail="Database unavailable")


@app.get("/api/agents", response_model=list[Agent])
def list_agents():
    return AGENTS


@app.get("/api/tasks", response_model=list[Task])
def list_tasks():
    with db() as connection:
        rows = connection.execute("SELECT * FROM tasks ORDER BY created_at DESC").fetchall()
    return [task_from_row(row) for row in rows]


@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(payload: TaskCreate):
    if payload.agent_id not in {agent.id for agent in AGENTS}:
        raise HTTPException(status_code=404, detail="Unknown agent_id")
    task_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    status = TaskStatus.awaiting_approval if payload.requires_approval else TaskStatus.queued
    with db() as connection:
        connection.execute(
            "INSERT INTO tasks (id,title,description,agent_id,status,requires_approval,created_at) VALUES (?,?,?,?,?,?,?)",
            (task_id, payload.title, payload.description, payload.agent_id, status.value, int(payload.requires_approval), created_at),
        )
        if payload.requires_approval:
            connection.execute(
                "INSERT INTO approvals (task_id,status,created_at) VALUES (?,?,?)",
                (task_id, "pending", created_at),
            )
    return Task(id=task_id, title=payload.title, description=payload.description, agent_id=payload.agent_id, status=status, requires_approval=payload.requires_approval, created_at=created_at)


@app.get("/api/approvals")
def list_approvals():
    with db() as connection:
        rows = connection.execute(
            """SELECT a.task_id,a.status,a.note,a.created_at,a.decided_at,t.title,t.agent_id
               FROM approvals a JOIN tasks t ON t.id=a.task_id ORDER BY a.created_at DESC"""
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/approvals/{task_id}")
def decide_approval(task_id: str, decision: ApprovalDecision):
    with db() as connection:
        approval = connection.execute("SELECT * FROM approvals WHERE task_id=?", (task_id,)).fetchone()
        if approval is None:
            raise HTTPException(status_code=404, detail="Approval not found")
        if approval["status"] != "pending":
            raise HTTPException(status_code=409, detail="This approval has already been decided")
        status = "approved" if decision.approved else "rejected"
        decided_at = datetime.now(timezone.utc).isoformat()
        connection.execute(
            "UPDATE approvals SET status=?,note=?,decided_at=? WHERE task_id=?",
            (status, decision.note, decided_at, task_id),
        )
        connection.execute(
            "UPDATE tasks SET status=? WHERE id=?",
            (TaskStatus.queued.value if decision.approved else TaskStatus.failed.value, task_id),
        )
        task_row = connection.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        updated_approval = connection.execute("SELECT * FROM approvals WHERE task_id=?", (task_id,)).fetchone()
    return {"approval": dict(updated_approval), "task": task_from_row(task_row)}


@app.post("/api/orchestrate")
async def orchestrate(payload: TaskCreate):
    """Generate a work plan. This endpoint does not execute external actions."""
    matching = next((agent for agent in AGENTS if agent.id == payload.agent_id), None)
    if matching is None:
        raise HTTPException(status_code=404, detail="Unknown agent_id")

    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=api_key)
            response = await client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are TAVORA's operations planning assistant. "
                            "Create a concise, practical plan for the selected specialist. "
                            "TAVORA is a home-fragrance brand starting with wax melts. "
                            "Do not claim to have performed actions, accessed accounts, or contacted anyone. "
                            "Flag any spending, publishing, messaging, or account changes for human approval. "
                            "Reply in the language used by the user."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Lead agent: {matching.name} ({matching.role})\nGoal: {payload.title}\nContext: {payload.description}",
                    },
                ],
                temperature=0.4,
                max_tokens=700,
            )
            plan = response.choices[0].message.content or "No plan was returned."
            return {"mode": "ai", "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"), "goal": payload.title, "lead_agent": matching, "plan": plan, "requires_human_confirmation": True}
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"AI provider request failed: {type(exc).__name__}")

    return {
        "mode": "demo",
        "message": "AI is not connected yet. Add OPENAI_API_KEY to the backend environment to enable generated plans.",
        "goal": payload.title,
        "lead_agent": matching,
        "suggested_steps": [
            {"step": 1, "action": "Clarify the desired outcome and success metric"},
            {"step": 2, "action": "Break the goal into specialist work packages"},
            {"step": 3, "action": "Review dependencies and flag sensitive actions for approval"},
            {"step": 4, "action": "Present the execution plan for confirmation"},
        ],
        "requires_human_confirmation": True,
    }

from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

APP_VERSION = "0.1.0"
app = FastAPI(title="TAVORA AI API", version=APP_VERSION, description="Bilingual AI operations and agent orchestration API.")

origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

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
tasks: dict[str, Task] = {}
approvals: dict[str, dict] = {}

@app.get("/")
def root():
    return {"name": "TAVORA AI API", "version": APP_VERSION, "docs": "/docs", "status": "operational"}

@app.get("/health")
def health():
    return {"status": "ok", "version": APP_VERSION, "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/api/agents", response_model=list[Agent])
def list_agents():
    return AGENTS

@app.get("/api/tasks", response_model=list[Task])
def list_tasks():
    return sorted(tasks.values(), key=lambda item: item.created_at, reverse=True)

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(payload: TaskCreate):
    valid_ids = {agent.id for agent in AGENTS}
    if payload.agent_id not in valid_ids:
        raise HTTPException(status_code=404, detail="Unknown agent_id")
    task_id = str(uuid4())
    status = TaskStatus.awaiting_approval if payload.requires_approval else TaskStatus.queued
    task = Task(id=task_id, title=payload.title, description=payload.description, agent_id=payload.agent_id, status=status, requires_approval=payload.requires_approval, created_at=datetime.now(timezone.utc).isoformat())
    tasks[task_id] = task
    if payload.requires_approval:
        approvals[task_id] = {"task_id": task_id, "status": "pending", "created_at": task.created_at}
    return task

@app.get("/api/approvals")
def list_approvals():
    return list(approvals.values())

@app.post("/api/approvals/{task_id}")
def decide_approval(task_id: str, decision: ApprovalDecision):
    if task_id not in approvals:
        raise HTTPException(status_code=404, detail="Approval not found")
    approvals[task_id]["status"] = "approved" if decision.approved else "rejected"
    approvals[task_id]["note"] = decision.note
    task = tasks[task_id]
    tasks[task_id] = task.model_copy(update={"status": TaskStatus.queued if decision.approved else TaskStatus.failed})
    return {"approval": approvals[task_id], "task": tasks[task_id]}

@app.post("/api/orchestrate")
def orchestrate(payload: TaskCreate):
    """Safe orchestration placeholder: returns a proposed plan; it does not call tools or external services."""
    matching = next((agent for agent in AGENTS if agent.id == payload.agent_id), None)
    if matching is None:
        raise HTTPException(status_code=404, detail="Unknown agent_id")
    return {
        "mode": "demo",
        "message": "A real language-model provider is not configured. This is a proposed plan only.",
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

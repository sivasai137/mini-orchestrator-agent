"""
Pydantic models shared across the application.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Plan models – output of the Planner
# ---------------------------------------------------------------------------
class TaskStep(BaseModel):
    """A single actionable step produced by the planner."""

    id: int = Field(description="Unique sequential step id (1-based)")
    tool: str = Field(description="Name of the tool to invoke")
    args: dict[str, Any] = Field(description="Keyword arguments for the tool")
    depends_on: list[int] = Field(
        default_factory=list,
        description="List of step ids that must succeed before this step runs",
    )


class Plan(BaseModel):
    """An ordered plan (simple DAG) of steps to execute."""

    steps: list[TaskStep]


# ---------------------------------------------------------------------------
# Execution result models
# ---------------------------------------------------------------------------
class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class StepResult(BaseModel):
    step_id: int
    tool: str
    status: StepStatus
    detail: str


class AgentResponse(BaseModel):
    """Top-level response returned to the caller."""

    status: str  # "success" | "partial_failure" | "failure"
    plan: Plan
    results: list[StepResult]
    summary: str

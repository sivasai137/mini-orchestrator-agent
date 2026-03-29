"""
FastAPI application – single endpoint for the Mini Agent Orchestrator.
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.models import AgentResponse, StepStatus
from app.orchestrator import execute_plan
from app.planner import generate_plan

load_dotenv()  # load .env if present

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Mini Agent Orchestrator",
    description="A lightweight, event-driven order processing agent.",
    version="1.0.0",
)


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------

class UserRequest(BaseModel):
    """Payload accepted by the /agent endpoint."""
    message: str = Field(
        ...,
        min_length=1,
        description="Natural-language instruction for the agent.",
        examples=["Cancel my order #9921 and email me the confirmation at user@example.com."],
    )


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@app.post("/agent", response_model=AgentResponse)
async def handle_request(req: UserRequest):
    """
    Receive a natural-language request, plan it, execute the plan, and
    return the full result with per-step status.
    """
    logger.info("Received request: %s", req.message)

    # ---- 1. Planning ----
    try:
        plan = await generate_plan(req.message)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.exception("Planning failed")
        raise HTTPException(status_code=502, detail=f"LLM planning error: {exc}")

    logger.info("Plan generated: %s", [s.tool for s in plan.steps])

    # ---- 2. Execution ----
    results = await execute_plan(plan)

    # ---- 3. Determine overall status ----
    statuses = {r.status for r in results}
    if all(s == StepStatus.SUCCESS for s in statuses):
        overall = "success"
    elif StepStatus.SUCCESS in statuses:
        overall = "partial_failure"
    else:
        overall = "failure"

    # ---- 4. Build human-readable summary ----
    summary_parts: list[str] = []
    for r in results:
        summary_parts.append(f"Step {r.step_id} ({r.tool}): {r.status.value} – {r.detail}")
    summary = "\n".join(summary_parts)

    logger.info("Execution complete – overall: %s", overall)

    return AgentResponse(
        status=overall,
        plan=plan,
        results=results,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "llm_provider": os.getenv("LLM_PROVIDER", "mock")}

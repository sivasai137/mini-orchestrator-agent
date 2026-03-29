"""
Orchestrator – executes a Plan by walking the step DAG asynchronously.

Key behaviours:
  • Steps whose dependencies all succeeded are launched concurrently.
  • If any dependency failed, the dependent step is marked SKIPPED.
  • Execution state is tracked per-request in an in-memory dict.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.models import Plan, StepResult, StepStatus, TaskStep
from app.tools import TOOL_REGISTRY, ToolResult, ToolStatus

logger = logging.getLogger(__name__)


async def _run_step(step: TaskStep) -> StepResult:
    """Invoke the tool referenced by *step* and return a StepResult."""
    tool_fn = TOOL_REGISTRY.get(step.tool)
    if tool_fn is None:
        return StepResult(
            step_id=step.id,
            tool=step.tool,
            status=StepStatus.FAILED,
            detail=f"Unknown tool: {step.tool}",
        )

    try:
        result: ToolResult = await tool_fn(**step.args)
    except Exception as exc:
        logger.exception("Tool %s raised an exception", step.tool)
        return StepResult(
            step_id=step.id,
            tool=step.tool,
            status=StepStatus.FAILED,
            detail=f"Tool raised an exception: {exc}",
        )

    return StepResult(
        step_id=step.id,
        tool=step.tool,
        status=StepStatus.SUCCESS if result.status == ToolStatus.SUCCESS else StepStatus.FAILED,
        detail=result.detail,
    )


async def execute_plan(plan: Plan) -> list[StepResult]:
    """
    Walk the Plan DAG and execute steps respecting dependency ordering.

    Algorithm (simple topological-level execution):
      1. Build a lookup of step results keyed by step id.
      2. Repeatedly find all steps whose dependencies are resolved.
      3. Run those steps concurrently.
      4. Repeat until all steps are resolved.
    """
    results: dict[int, StepResult] = {}
    steps_by_id: dict[int, TaskStep] = {s.id: s for s in plan.steps}
    remaining: set[int] = {s.id for s in plan.steps}

    while remaining:
        # Collect steps that are ready to execute this round
        ready: list[TaskStep] = []
        for sid in list(remaining):
            step = steps_by_id[sid]
            dep_statuses = [results[d].status for d in step.depends_on if d in results]

            # All dependencies must be resolved before we can decide
            if len(dep_statuses) < len(step.depends_on):
                continue  # some dependencies haven't run yet

            # If any dependency failed → skip this step
            if any(s != StepStatus.SUCCESS for s in dep_statuses):
                results[sid] = StepResult(
                    step_id=sid,
                    tool=step.tool,
                    status=StepStatus.SKIPPED,
                    detail="Skipped because a dependency failed.",
                )
                remaining.discard(sid)
                continue

            ready.append(step)

        if not ready:
            # Safety valve: if nothing is ready and we still have remaining
            # steps, they must have unresolvable deps – mark them skipped.
            for sid in list(remaining):
                results[sid] = StepResult(
                    step_id=sid,
                    tool=steps_by_id[sid].tool,
                    status=StepStatus.SKIPPED,
                    detail="Skipped: unresolvable dependency.",
                )
                remaining.discard(sid)
            break

        # Execute ready steps concurrently
        completed = await asyncio.gather(*[_run_step(s) for s in ready])
        for res in completed:
            results[res.step_id] = res
            remaining.discard(res.step_id)

    # Return results ordered by step id
    return [results[s.id] for s in plan.steps]

"""
Mock asynchronous tools that the orchestrator can invoke.

Each tool follows a consistent interface:
    async def tool_name(**kwargs) -> ToolResult
"""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from enum import Enum


class ToolStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"


@dataclass
class ToolResult:
    tool: str
    status: ToolStatus
    detail: str


# ---------------------------------------------------------------------------
# cancel_order  –  simulates a 20 % random failure rate
# ---------------------------------------------------------------------------
async def cancel_order(order_id: str) -> ToolResult:
    """Attempt to cancel an order. Fails ~20 % of the time."""
    await asyncio.sleep(0.3)  # simulate I/O latency
    if random.random() < 0.2:
        return ToolResult(
            tool="cancel_order",
            status=ToolStatus.FAILURE,
            detail=f"Failed to cancel order {order_id}: upstream service error.",
        )
    return ToolResult(
        tool="cancel_order",
        status=ToolStatus.SUCCESS,
        detail=f"Order {order_id} cancelled successfully.",
    )


# ---------------------------------------------------------------------------
# send_email  –  always succeeds after a 1-second simulated delay
# ---------------------------------------------------------------------------
async def send_email(email: str, message: str) -> ToolResult:
    """Simulate sending an email (async sleep for 1 second)."""
    await asyncio.sleep(1)
    return ToolResult(
        tool="send_email",
        status=ToolStatus.SUCCESS,
        detail=f"Email sent to {email}.",
    )


# ---------------------------------------------------------------------------
# Tool registry – maps tool names to callables
# ---------------------------------------------------------------------------
TOOL_REGISTRY: dict[str, callable] = {
    "cancel_order": cancel_order,
    "send_email": send_email,
}

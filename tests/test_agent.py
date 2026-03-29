"""
Tests for the Mini Agent Orchestrator.
"""

import asyncio
from unittest.mock import patch, AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.models import Plan, TaskStep, StepStatus
from app.orchestrator import execute_plan
from app.tools import cancel_order, send_email, ToolResult, ToolStatus


# ---------------------------------------------------------------------------
# Tool unit tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cancel_order_returns_tool_result():
    result = await cancel_order("1234")
    assert isinstance(result, ToolResult)
    assert result.tool == "cancel_order"
    assert result.status in (ToolStatus.SUCCESS, ToolStatus.FAILURE)


@pytest.mark.asyncio
async def test_send_email_always_succeeds():
    result = await send_email("a@b.com", "hello")
    assert result.status == ToolStatus.SUCCESS
    assert "a@b.com" in result.detail


# ---------------------------------------------------------------------------
# Orchestrator tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_orchestrator_success_flow():
    """When cancel_order succeeds, send_email should execute."""
    plan = Plan(steps=[
        TaskStep(id=1, tool="cancel_order", args={"order_id": "42"}, depends_on=[]),
        TaskStep(id=2, tool="send_email", args={"email": "x@y.com", "message": "done"}, depends_on=[1]),
    ])

    with patch("app.orchestrator.TOOL_REGISTRY", {
        "cancel_order": AsyncMock(return_value=ToolResult("cancel_order", ToolStatus.SUCCESS, "ok")),
        "send_email": AsyncMock(return_value=ToolResult("send_email", ToolStatus.SUCCESS, "sent")),
    }):
        results = await execute_plan(plan)

    assert results[0].status == StepStatus.SUCCESS
    assert results[1].status == StepStatus.SUCCESS


@pytest.mark.asyncio
async def test_orchestrator_skips_on_dependency_failure():
    """When cancel_order fails, send_email must be SKIPPED."""
    plan = Plan(steps=[
        TaskStep(id=1, tool="cancel_order", args={"order_id": "42"}, depends_on=[]),
        TaskStep(id=2, tool="send_email", args={"email": "x@y.com", "message": "done"}, depends_on=[1]),
    ])

    with patch("app.orchestrator.TOOL_REGISTRY", {
        "cancel_order": AsyncMock(return_value=ToolResult("cancel_order", ToolStatus.FAILURE, "err")),
        "send_email": AsyncMock(return_value=ToolResult("send_email", ToolStatus.SUCCESS, "sent")),
    }) as mocked:
        results = await execute_plan(plan)

    assert results[0].status == StepStatus.FAILED
    assert results[1].status == StepStatus.SKIPPED


# ---------------------------------------------------------------------------
# API integration tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_agent_endpoint_success():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/agent", json={
            "message": "Cancel my order #9921 and email me at user@example.com"
        })
    data = resp.json()
    assert resp.status_code == 200
    assert data["status"] in ("success", "failure", "partial_failure")
    assert len(data["plan"]["steps"]) == 2
    assert len(data["results"]) == 2


@pytest.mark.asyncio
async def test_agent_endpoint_bad_request():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/agent", json={"message": "hello"})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

"""
Planner module – translates a natural-language request into an executable Plan.

Supports two providers (configured via LLM_PROVIDER env var):
  • "openai"  – calls the OpenAI ChatCompletion API
  • "mock"    – deterministic regex-based parser (no API key needed)
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from app.models import Plan, TaskStep

# ---------------------------------------------------------------------------
# Provider: OpenAI
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a planning engine for an order-processing agent.
Given a user request, output ONLY a valid JSON object with key "steps".
Each step has:
  - "id": sequential integer starting at 1
  - "tool": one of "cancel_order", "send_email"
  - "args": dict of keyword arguments for that tool
  - "depends_on": list of step ids that must succeed first (empty list if none)

Rules:
  • send_email must depend on cancel_order when both appear.
  • Only use tools that exist: cancel_order, send_email.
  • Do NOT include any text outside the JSON object.

Example output:
{"steps":[{"id":1,"tool":"cancel_order","args":{"order_id":"1234"},"depends_on":[]},{"id":2,"tool":"send_email","args":{"email":"a@b.com","message":"Your order #1234 has been cancelled."},"depends_on":[1]}]}
"""


async def _plan_with_openai(user_request: str) -> Plan:
    """Call the OpenAI API to generate a plan."""
    # Import here so the dependency is only required when actually used.
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = await client.chat.completions.create(
        model="gpt-3.5-turbo",
        temperature=0,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_request},
        ],
    )
    raw = response.choices[0].message.content.strip()

    # Robustly extract JSON even if the model wraps it in markdown fences
    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not json_match:
        raise ValueError(f"LLM did not return valid JSON: {raw!r}")
    data = json.loads(json_match.group())
    return Plan(steps=[TaskStep(**s) for s in data["steps"]])


# ---------------------------------------------------------------------------
# Provider: Mock (regex-based, deterministic)
# ---------------------------------------------------------------------------

def _extract_order_id(text: str) -> str | None:
    m = re.search(r"#(\d+)", text)
    return m.group(1) if m else None


def _extract_email(text: str) -> str | None:
    m = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    return m.group(0) if m else None


async def _plan_with_mock(user_request: str) -> Plan:
    """Deterministic planner that parses well-known patterns."""
    text = user_request.lower()
    steps: list[dict[str, Any]] = []
    step_id = 0

    # Detect cancel intent
    order_id = _extract_order_id(user_request)
    if "cancel" in text and order_id:
        step_id += 1
        steps.append({
            "id": step_id,
            "tool": "cancel_order",
            "args": {"order_id": order_id},
            "depends_on": [],
        })

    # Detect email intent
    email = _extract_email(user_request)
    if ("email" in text or "mail" in text or "send" in text or "confirm" in text) and email:
        cancel_step_ids = [s["id"] for s in steps if s["tool"] == "cancel_order"]
        step_id += 1
        message = f"Your order #{order_id} has been cancelled." if order_id else "Your request has been processed."
        steps.append({
            "id": step_id,
            "tool": "send_email",
            "args": {"email": email, "message": message},
            "depends_on": cancel_step_ids,
        })

    if not steps:
        raise ValueError(
            "Could not understand the request. Please include an action "
            "(e.g. 'cancel order #1234') and/or an email address."
        )

    return Plan(steps=[TaskStep(**s) for s in steps])


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def generate_plan(user_request: str) -> Plan:
    """Generate an execution plan from a natural-language request."""
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    if provider == "openai":
        return await _plan_with_openai(user_request)
    return await _plan_with_mock(user_request)

# Mini Agent Orchestrator

An event-driven order processing agent that accepts a plain-English instruction, turns it into a dependency-aware execution plan, and runs that plan asynchronously — with built-in guardrails that stop downstream steps from running when something upstream goes wrong.

---

## Getting Started

**Step 1 — Install dependencies**
```
pip install -r requirements.txt
```

**Step 2 — Initialize venv**
```
python -m venv venv
.\venv\Scripts\activate
```

**Step 3 — Start the server** (Terminal 1)
```
python run_server.py
```

**Step 4 — Send requests interactively** (Terminal 2)
```
python run_tests.py
```

Type any instruction at the prompt, for example:
```
You: Cancel my order #9921 and email me the confirmation at user@example.com.
```

API docs available at `http://127.0.0.1:8000/docs`

---

## Project Structure

```
app/
  main.py          → FastAPI app and the /agent endpoint
  planner.py       → Converts natural language into a step plan (DAG)
  orchestrator.py  → Walks the DAG and runs steps asynchronously
  tools.py         → cancel_order and send_email mock tools
  models.py        → Shared Pydantic schemas
tests/
  test_agent.py    → Unit and integration tests
run_server.py      → Starts the API server
run_tests.py       → Interactive client
.env               → Configuration (LLM_PROVIDER)
```

---

## Architectural Choices

### How state is handled

Every request is completely self-contained. When a request arrives at `/agent`, the orchestrator builds a fresh in-memory dictionary keyed by step ID to track each step's status — `pending`, `running`, `success`, `failed`, or `skipped`. Nothing is shared between requests. This makes concurrent requests safe without any locking, and it means a failure in one request has zero effect on another.

### How async tasks work

The orchestrator uses a topological-level loop. On each iteration it inspects the remaining steps and picks out every step whose dependencies are all resolved. Those ready steps are fired off together using `asyncio.gather`, so independent steps run in parallel rather than one at a time. The loop continues until every step reaches a terminal state. This design naturally handles both simple linear chains (cancel → email) and wider fan-out graphs without any special-casing.

### How LLM unreliability is handled

The planner supports two modes, switchable via `LLM_PROVIDER` in `.env`:

- **`mock` (default)** — a regex-based parser that pulls order IDs and email addresses straight out of the input text. It produces the same result every time, needs no API key, and is the right choice for demos and CI.
- **`openai`** — sends the user's message to `gpt-3.5-turbo` with a strict system prompt that demands raw JSON output. Because language models occasionally wrap their output in markdown fences or add surrounding prose, the response is scanned with a regex before being parsed rather than passed straight to `json.loads`. If the model returns something completely unparseable, the endpoint responds with HTTP 502 and a clear error message rather than crashing silently.

The guardrail for tool failures is separate from LLM reliability: if `cancel_order` returns a failure (which happens randomly 20% of the time to simulate a flaky upstream service), any step that depends on it is immediately marked `skipped` and the overall response status is set to `failure`. The email is never sent unless the cancellation actually succeeded.

---



"""
Interactive client for the Mini Agent Orchestrator.

Usage:
    1. Start the server in another terminal:  python run_server.py
    2. Run this script:                       python run_tests.py
    3. Type any natural-language instruction and press Enter.

Examples:
    Cancel my order #9921 and email me the confirmation at user@example.com.
    Cancel order #4421 and send confirmation to alice@gmail.com.
"""

import json
import urllib.request
import urllib.error

SERVER_URL = "http://127.0.0.1:8000/agent"

def send_request(message: str) -> dict:
    payload = json.dumps({"message": message}).encode()
    req = urllib.request.Request(
        SERVER_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def print_response(data: dict) -> None:
    overall = data["status"].upper()
    border = "=" * 55

    print(f"\n{border}")
    print(f"  OVERALL STATUS : {overall}")
    print(border)

    print("\n  PLAN:")
    for step in data["plan"]["steps"]:
        deps = step["depends_on"] or "none"
        print(f"    Step {step['id']}  {step['tool']}  args={step['args']}  depends_on={deps}")

    print("\n  EXECUTION RESULTS:")
    for r in data["results"]:
        status_icon = "✓" if r["status"] == "success" else ("✗" if r["status"] == "failed" else "⊘")
        print(f"    [{status_icon}] Step {r['step_id']} ({r['tool']})  →  {r['status'].upper()}")
        print(f"         {r['detail']}")

    print(f"\n{border}\n")


def main():
    print("Mini Agent Orchestrator — Interactive Client")
    print("Server:", SERVER_URL)
    print("Type your instruction and press Enter. Ctrl+C to quit.\n")

    while True:
        try:
            message = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBye!")
            break

        if not message:
            continue

        try:
            data = send_request(message)
            print_response(data)
        except urllib.error.URLError:
            print("\n  ERROR: Cannot reach the server. Is 'python run_server.py' running?\n")
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            print(f"\n  ERROR {e.code}: {body}\n")


if __name__ == "__main__":
    main()


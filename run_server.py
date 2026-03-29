"""Start the Mini Agent Orchestrator server."""

import subprocess
import sys

subprocess.run(
    [sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "-q"],
    check=True,
)

subprocess.run(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--reload"],
    check=True,
)

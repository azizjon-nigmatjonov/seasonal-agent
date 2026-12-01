"""Write .env from .env.example, taking the two shared tokens from the backend."""

import os
from pathlib import Path

root = Path(__file__).resolve().parents[1]
backend = root.parent / "seasonal-backend" / ".env"
wanted = ("INTERNAL_TOKEN", "AGENT_TOKEN")
shared = dict(
    line.split("=", 1) for line in backend.read_text().splitlines() if line.startswith(wanted)
)
lines = []
for line in (root / ".env.example").read_text().splitlines():
    key = line.split("=", 1)[0]
    lines.append(f"{key}={shared[key]}" if key in shared else line)
fd = os.open(root / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write("\n".join(lines) + "\n")
print("Wrote .env. Put your ANTHROPIC_API_KEY in it and set MOCK_LLM=false.")

"""Write .env.production: the server's tokens, from the backend's .env.production.

The Claude key stays in .env only; both files are read and this one wins.
"""

import os
from pathlib import Path

root = Path(__file__).resolve().parents[1]
backend = root.parent / "seasonal-backend" / ".env.production"
wanted = ("INTERNAL_TOKEN=", "AGENT_TOKEN=")
shared = [line for line in backend.read_text().splitlines() if line.startswith(wanted)]
data = Path.home() / "Library/Application Support/Seasonal/agent"
lines = ["ENV=production", "PORT=9430", "GATEWAY_URL=http://127.0.0.1:9420", "MOCK_LLM=false"]
lines += [f'DATA_DIR="{data}"', *shared]
fd = os.open(root / ".env.production", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write("\n".join(lines) + "\n")
print("Wrote .env.production.")

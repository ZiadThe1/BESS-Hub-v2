"""Decide which pipeline mode GitHub Actions should execute."""
import json
import os
from pathlib import Path

from dedupe import BESS_SIGNAL_RE, NOISE_RE, norm_title

data = Path(__file__).resolve().parent.parent / "docs/data"

def load(name):
    path = data / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

backlog = load("backlog.json")
seen_norm = {norm_title(t) for t in load("seen.json")}
unfinished = (not backlog) or any(
    norm_title(i.get("title", "")) not in seen_norm
    and not NOISE_RE.search(i.get("title", ""))
    and BESS_SIGNAL_RE.search(i.get("title", ""))
    for i in backlog
)

event = os.environ.get("EVENT", "workflow_dispatch")
cron = os.environ.get("CRON", "")

if event == "push":
    mode = "none"
elif event == "schedule" and cron != "0 9 * * *":
    mode = "backfill" if unfinished else "none"
else:
    mode = "daily"

print(f"mode={mode}")

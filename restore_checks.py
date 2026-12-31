"""One-time: bring back AI cross-check labels that a merge erased."""
import json, subprocess
from pathlib import Path

path = Path("docs/data/projects.json")
rows = json.loads(path.read_text(encoding="utf-8"))
keys = ["verify_status", "verified_by", "disputed", "verified_on"]
found = {}
commits = subprocess.run(["git", "log", "--format=%H", "--", str(path)], capture_output=True, text=True).stdout.split()
for commit in commits:  # newest first
    old = subprocess.run(["git", "show", f"{commit}:docs/data/projects.json"], capture_output=True, encoding="utf-8").stdout
    try:
        for p in json.loads(old):
            if p.get("verified_on"):
                found.setdefault((p.get("source_url"), p.get("headline")), p)
    except json.JSONDecodeError:
        continue
done = 0
for p in rows:
    old = found.get((p.get("source_url"), p.get("headline")))
    if old and not p.get("verified_on"):
        p.update({k: old.get(k) for k in keys})
        done += 1
path.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"Restored checks on {done} records")

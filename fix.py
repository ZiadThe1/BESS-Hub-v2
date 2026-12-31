import json, shutil
from pathlib import Path

for path in Path("docs/data").glob("*.json"):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not any(l.startswith("<<<<<<< ") for l in lines):
        continue
    ours, theirs, state = [], [], "both"
    for line in lines:
        if line.startswith("<<<<<<< "): state = "ours"
        elif line.startswith("||||||| "): state = "base"
        elif line == "=======" and state in ("ours", "base"): state = "theirs"
        elif line.startswith(">>>>>>> "): state = "both"
        else:
            if state in ("both", "ours"): ours.append(line)
            if state in ("both", "theirs"): theirs.append(line)
    a, b = json.loads("\n".join(ours)), json.loads("\n".join(theirs))
    if isinstance(a, dict):
        result = {**b, **a}
    else:
        result = list({json.dumps(x, sort_keys=True): x for x in a + b}.values())
    shutil.copy(path, path.name + ".broken")
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Fixed", path.name, len(result))

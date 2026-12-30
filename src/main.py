"""Daily BESS scan entrypoint: collect -> extract -> sanitize/merge -> save JSON/Excel/Word."""
import datetime as dt
import json
import os
from pathlib import Path

from docx import Document
from openpyxl import Workbook

from collect import collect
from dedupe import SCHEMA_KEYS, merge, norm_title
from extract import extract

ROOT = Path(__file__).resolve().parent.parent / "docs"
COLS = [
    "date_added", "announced", "type", "record_scope", "region", "country",
    "developer", "offtaker", "project_name", "mw", "mwh", "duration_hrs",
    "grid_zone", "revenue_model", "status", "capex", "auction_name",
    "award_price", "battery_supplier", "chemistry", "integrator",
    "pcs_supplier", "modeling_constraints", "headline", "verify_status", "verified_by", "disputed", "extracted_by", "source_url", "extra_sources",
]

def load(name):
    path = ROOT / "data" / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

def save(name, value):
    path = ROOT / "data" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)

def _safe_cell(val):
    if isinstance(val, list):
        val = "; ".join(str(x) for x in val)
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@"):
        return "'" + val
    return val

def excel(rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "Projects"
    ws.append(COLS)
    for r in rows:
        ws.append([_safe_cell(r.get(c)) for c in COLS])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for cell in ws[1]:
        ws.column_dimensions[cell.column_letter].width = 18
    out_path = ROOT / "files" / "BESS_Tracker.xlsx"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)

def word(new_rows, today):
    doc = Document()
    doc.add_heading(f"BESS Update — {today}", 0)
    for p in new_rows:
        heading = p.get("project_name") or p.get("headline") or "Untitled BESS Entry"
        doc.add_heading(heading, 2)
        lines = [
            f"{c.replace('_', ' ').title()}: {_safe_cell(p[c])}"
            for c in COLS[2:]
            if p.get(c) is not None
        ]
        doc.add_paragraph("\n".join(lines))
    out_path = ROOT / "files" / "BESS_Brief_latest.docx"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)

def print_summary(rows, stats):
    single = sum(1 for r in rows if r.get("record_scope") == "Single Project")
    port = len(rows) - single
    unass = sum(1 for r in rows if r.get("region") == "Unassigned")
    print(f"Quality summary: total={len(rows)} | single={single} | portfolio={port} | unassigned={unass} | stats={stats}")

def main():
    today = dt.date.today().isoformat()
    seen_raw = set(load("seen.json"))
    seen_norm = {norm_title(t) for t in seen_raw}
    items = [i for i in collect() if norm_title(i["title"]) not in seen_norm]
    if not items:
        return print("No new BESS articles.")
    for n, item in enumerate(items):
        item["id"] = n
    found, done = extract(items)
    for p in found:
        p["date_added"] = today
        p.setdefault("announced", today)
    stats = {"dropped_noise": 0, "unit_fixes": 0, "merged": 0}
    rows = merge(load("projects.json"), stats=stats)
    old_count = len(rows)
    rows = merge(rows + found, stats=stats)
    new_rows = rows[old_count:]
    save("projects.json", rows)
    save("seen.json", sorted(seen_raw | {i["title"] for i in done}))
    excel(rows)
    if new_rows:
        word(new_rows, today)
    print(f"{len(items)} new articles, {len(new_rows)} new projects added")
    print_summary(rows, stats)

if __name__ == "__main__":
    main()

"""Load up to the last 3 years, newest first. Safe to re-run: continues where it stopped."""
import datetime as dt
import os
import re
import sys
import time

from collect import QUERIES, REGIONS, google_news
from dedupe import BESS_SIGNAL_RE, NOISE_RE, merge, norm_title
from extract import extract
from llm import fetch_feed
from main import excel, load, save

SIZE_OR_AWARD_RE = re.compile(r"\d\s?[GM]Wh?\b|auction|tender|award|toll", re.I)

def history(months: int = 36):
    end, items, seen_keys = dt.date.today(), [], set()
    for _ in range(months):
        start = end - dt.timedelta(days=30)
        window = f"after:{start} before:{end}"
        for q in QUERIES[:2]:
            for region, places in REGIONS.items():
                url = google_news(q.format(places), window=window)
                parsed = fetch_feed(url, timeout=20)
                for e in parsed.entries[:40]:
                    title = (e.get("title") or "").strip()
                    key = norm_title(title)
                    if not title or key in seen_keys:
                        continue
                    # Require BOTH a BESS signal AND a size/award marker, and reject obvious noise
                    if NOISE_RE.search(title) or not BESS_SIGNAL_RE.search(title) or not SIZE_OR_AWARD_RE.search(title):
                        continue
                    seen_keys.add(key)
                    day = time.strftime("%Y-%m-%d", e.published_parsed) if e.get("published_parsed") else None
                    items.append({
                        "title": title,
                        "url": e.get("link", ""),
                        "region": region,
                        "date": day,
                        "summary": re.sub(r"<[^>]+>", " ", e.get("summary", ""))[:500],
                    })
        end = start
    return items

def main(max_batches: int = 2, size: int = 25):
    seen_raw = set(load("seen.json"))
    seen_norm = {norm_title(t) for t in seen_raw}
    backlog = load("backlog.json")
    if not backlog:
        backlog = history()
        save("backlog.json", backlog)
    # Filter out both already-seen titles AND legacy solar-only noise sitting in backlog.json
    todo = [
        i for i in backlog
        if norm_title(i.get("title", "")) not in seen_norm
        and not NOISE_RE.search(i.get("title", ""))
        and BESS_SIGNAL_RE.search(i.get("title", ""))
    ]
    print(f"{len(todo)} BESS articles left to read (max_batches={max_batches}, size={size})")
    for n in range(min(max_batches, -(-len(todo) // size))):
        batch = [dict(i, id=idx) for idx, i in enumerate(todo[n * size : (n + 1) * size])]
        try:
            found, done = extract(batch, size=size)
        except SystemExit as stop:
            print(stop, "Will continue on next run.")
            break
        dates = {i["url"]: i.get("date") for i in batch}
        for p in found:
            p["announced"] = dates.get(p["source_url"])
            p["date_added"] = p["announced"] or dt.date.today().isoformat()
        rows = merge(load("projects.json") + found)
        seen_raw |= {i["title"] for i in done}
        seen_norm |= {norm_title(i["title"]) for i in done}
        save("projects.json", rows)
        save("seen.json", sorted(seen_raw))
        excel(rows)
        print(f"Batch {n + 1}: {len(rows)} projects in total")

if __name__ == "__main__":
    default_batches = int(os.environ.get("BACKFILL_BATCHES", "2"))
    default_size = int(os.environ.get("BACKFILL_SIZE", "25"))
    main(int(sys.argv[1]) if len(sys.argv) > 1 else default_batches, size=default_size)

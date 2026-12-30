"""Regulation and grid-code headlines. Zero AI calls, zero API quota used."""
import json
from pathlib import Path
from urllib.parse import quote_plus

from dedupe import norm_title
from llm import fetch_feed

TOPICS = {
    "Grid codes": '"grid-forming" OR "grid code" battery storage',
    "Capacity auctions": '"capacity auction" OR "capacity market" battery storage',
    "Ancillary and inertia": '"inertia market" OR "ancillary services" battery storage',
    "Tenders": 'tender "battery energy storage"',
    "Spreads and curtailment": 'curtailment OR "price spread" battery storage',
    "Cost reports": '"battery storage" (cost OR price) (BNEF OR NREL OR Ember OR IEA) survey',
    "Grid connection queues": '"interconnection queue" OR "grid connection queue" battery storage GW',
}

def main():
    out, seen = [], set()
    for topic, query in TOPICS.items():
        url = f"https://news.google.com/rss/search?q={quote_plus(query + ' when:14d')}&hl=en-US&gl=US&ceid=US:en"
        parsed = fetch_feed(url, timeout=20)
        for e in parsed.entries[:15]:
            title = (e.get("title") or "").strip()
            key = norm_title(title)
            if not title or key in seen:
                continue
            seen.add(key)
            out.append({
                "topic": topic,
                "title": title,
                "url": e.get("link", ""),
                "date": (e.get("published") or "")[:16],
            })

    path = Path(__file__).resolve().parent.parent / "docs/data/news.json"
    if out:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    print(len(out), "radar headlines")

if __name__ == "__main__":
    main()

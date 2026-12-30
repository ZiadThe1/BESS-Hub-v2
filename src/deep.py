"""Deeper search: reads full articles across trade feeds and Bing News RSS."""
import datetime as dt
import sys
from urllib.parse import parse_qs, quote_plus, urlparse

import trafilatura

from collect import TRADE_FEEDS
from dedupe import BESS_SIGNAL_RE, NOISE_RE, merge
from extract import extract
from llm import fetch_feed
from main import excel, load, save

QUERIES = [
    "battery energy storage MWh project awarded",
    "BESS auction winners MWh",
    "battery storage tolling agreement MW",
    "battery supplier agreement GWh storage",
    "ERCOT battery storage project MWh",
    "Saudi Egypt battery storage MWh",
    "accumulo batterie MWh Italia",
    "Batteriespeicher MWh Projekt",
    "almacenamiento baterías MWh Chile",
    "armazenamento baterias leilão MWh",
]

def direct(link: str) -> str:
    return parse_qs(urlparse(link).query).get("url", [link])[0]

def candidates():
    urls = TRADE_FEEDS + [
        f"https://www.bing.com/news/search?q={quote_plus(q)}&format=rss" for q in QUERIES
    ]
    for url in urls:
        parsed = fetch_feed(url, timeout=20)
        if not parsed.entries:
            print(f"WARNING: no entries from {url[:110]}")
            continue
        for e in parsed.entries[:15]:
            title = (e.get("title") or "").strip()
            link = direct(e.get("link", ""))
            if not title or NOISE_RE.search(title) or not BESS_SIGNAL_RE.search(title):
                continue
            if "news.google.com/rss/articles" in link:
                continue  # skip encoded redirect URLs that fail full-text extraction
            yield title, link

def main(max_batches: int = 2, size: int = 20, max_fetches: int = 60):
    read = set(load("seen_deep.json"))
    batch_list, batch, fetches = [], [], 0
    for title, url in candidates():
        if fetches >= max_fetches:
            break
        if url in read or not url.startswith("http"):
            continue
        fetches += 1
        try:
            read_page = trafilatura.fetch_url(url)
            text = trafilatura.extract(read_page) if read_page else None
        except Exception as err:
            print(f"WARNING: fetch failed for {url[:80]}: {err}")
            continue
        if not text or len(text) < 200:
            continue
        batch.append({"id": len(batch), "region": "Global", "title": title, "url": url, "summary": text[:3500]})
        if len(batch) == size:
            batch_list.append(batch)
            batch = []
        if len(batch_list) == max_batches:
            break
    if batch and len(batch_list) < max_batches:
        batch_list.append(batch)

    for items in batch_list:
        try:
            found, done = extract(items, size=size)
        except SystemExit as stop:
            print(stop)
            break
        for p in found:
            p["date_added"] = dt.date.today().isoformat()
        rows = merge(load("projects.json") + found)
        read |= {i["url"] for i in done}
        save("projects.json", rows)
        save("seen_deep.json", sorted(read))
        excel(rows)
        print(f"Read {len(done)} full articles, {len(rows)} projects in total")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2)

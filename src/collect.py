"""Collect the last 7 days of BESS news from direct trade RSS + Google News RSS."""
import calendar
import re
import time
from urllib.parse import quote_plus

from dedupe import BESS_SIGNAL_RE, NOISE_RE, norm_title
from llm import fetch_feed

REGIONS = {
    "Europe": "UK OR Germany OR Italy OR Spain OR Poland OR Romania OR Greece OR Bulgaria OR Nordics OR Netherlands",
    "North America": '"United States" OR Texas OR California OR Canada OR Mexico',
    "Latin America": 'Brazil OR Chile OR Argentina OR Colombia OR Peru OR "Dominican Republic"',
    "MENA": '"Saudi Arabia" OR Egypt OR UAE OR Oman OR Jordan OR Morocco OR Israel OR Turkey',
    "Sub-Saharan Africa": '"South Africa" OR Kenya OR Nigeria OR Namibia OR Zambia',
    "South Asia": "India OR Pakistan OR Bangladesh OR Sri Lanka OR Uzbekistan OR Kazakhstan",
    "East and Southeast Asia": "China OR Japan OR Korea OR Taiwan OR Philippines OR Vietnam OR Indonesia OR Singapore OR Thailand",
    "Oceania": 'Australia OR "New Zealand"',
}
QUERIES = [
    '("battery storage" OR BESS) ({})',
    '("battery storage" OR BESS) (auction OR tender) (winners OR awarded OR bids) ({})',
    '("battery storage" OR BESS) (supply OR supplier) (CATL OR BYD OR Sungrow OR Tesla OR Fluence OR Huawei OR Gotion) ({})',
]
TRADE_FEEDS = [
    "https://www.energy-storage.news/feed/",
    "https://www.ess-news.com/feed/",
    "https://www.pv-magazine.com/feed/",
    # Optional: grab a specific XML category URL from https://renewablesnow.com/feeds/
]
DEDICATED_STORAGE = ("energy-storage.news", "ess-news.com")

def google_news(query: str, window: str = "when:7d") -> str:
    full = f"{query} {window}".strip()
    return f"https://news.google.com/rss/search?q={quote_plus(full)}&hl=en-US&gl=US&ceid=US:en"

def collect(per_feed: int = 20):
    feeds = [("Global", u) for u in TRADE_FEEDS]
    feeds += [(r, google_news(q.format(p))) for q in QUERIES for r, p in REGIONS.items()]
    cutoff, seen, items = time.time() - 7 * 86400, set(), []
    for region, url in feeds:
        parsed = fetch_feed(url, timeout=20)
        if not parsed.entries:
            print(f"WARNING: no entries from {url[:110]}")
            continue
        is_dedicated = any(d in url for d in DEDICATED_STORAGE)
        for e in parsed.entries[:per_feed]:
            stamp = e.get("published_parsed")
            if stamp and calendar.timegm(stamp) < cutoff:
                continue
            title = (e.get("title") or "").strip()
            if not title or NOISE_RE.search(title):
                continue
            body = e.content[0].value if e.get("content") else e.get("summary", "")
            summary = re.sub(r"<[^>]+>", " ", body)[:2000]
            # Filter general renewable feeds so solar-only / LNG articles never burn LLM quota
            if not is_dedicated and not BESS_SIGNAL_RE.search(title + " " + summary[:300]):
                continue
            key = norm_title(title)
            if key in seen:
                continue
            seen.add(key)
            items.append({
                "id": len(items),
                "region": region,
                "title": title,
                "summary": summary,
                "url": e.get("link", ""),
            })
    return items

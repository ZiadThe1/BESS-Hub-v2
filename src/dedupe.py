"""Clean, sanitize, validate, and merge BESS project records. Run directly to clean docs/data/projects.json."""
import json
import math
import re
import shutil
from pathlib import Path

SCHEMA_KEYS = [
    "date_added",
    "announced",
    "type",
    "record_scope",
    "region",
    "country",
    "developer",
    "offtaker",
    "project_name",
    "mw",
    "mwh",
    "duration_hrs",
    "grid_zone",
    "revenue_model",
    "status",
    "capex",
    "auction_name",
    "award_price",
    "battery_supplier",
    "chemistry",
    "integrator",
    "pcs_supplier",
    "modeling_constraints",
    "headline",
    "source_url",
    "extra_sources",
    "enriched",
    "money_checked",
]

REGIONS = {
    "Europe": (
        "united kingdom,uk,germany,italy,spain,france,poland,romania,greece,bulgaria,"
        "netherlands,belgium,sweden,finland,norway,denmark,switzerland,austria,portugal,"
        "ireland,hungary,lithuania,latvia,estonia,czech republic,albania,kosovo,moldova,"
        "croatia,serbia,slovenia,slovakia,ukraine,bosnia and herzegovina,north macedonia,montenegro"
    ),
    "North America": "united states,canada",
    "Latin America": (
        "mexico,brazil,chile,argentina,colombia,peru,dominican republic,uruguay,"
        "cuba,guatemala,ecuador,costa rica,panama,puerto rico,el salvador,honduras,bolivia,paraguay"
    ),
    "MENA": (
        "saudi arabia,egypt,united arab emirates,uae,oman,jordan,morocco,israel,"
        "turkey,qatar,iraq,tunisia,syria,bahrain,kuwait,algeria,lebanon"
    ),
    "Caucasus / Central Asia": "azerbaijan,armenia,georgia,uzbekistan,kazakhstan,kyrgyzstan,tajikistan,turkmenistan",
    "Sub-Saharan Africa": (
        "south africa,kenya,nigeria,namibia,zambia,botswana,senegal,"
        "angola,mauritius,rwanda,ghana,ethiopia,tanzania,mozambique,madagascar"
    ),
    "South Asia": "india,pakistan,bangladesh,sri lanka,nepal",
    "East and Southeast Asia": (
        "china,japan,south korea,taiwan,philippines,vietnam,indonesia,"
        "singapore,malaysia,thailand,hong kong,cambodia,laos"
    ),
    "Oceania": "australia,new zealand,fiji",
}
REGION_OF = {c.strip(): r for r, names in REGIONS.items() for c in names.split(",")}

ALIASES = {
    "usa": "United States",
    "us": "United States",
    "u.s.": "United States",
    "u.s": "United States",
    "united states of america": "United States",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "great britain": "United Kingdom",
    "england": "United Kingdom",
    "scotland": "United Kingdom",
    "wales": "United Kingdom",
    "uae": "United Arab Emirates",
    "ksa": "Saudi Arabia",
    "brasil": "Brazil",
    "czechia": "Czech Republic",
    "türkiye": "Turkey",
    "turkiye": "Turkey",
    "republic of korea": "South Korea",
    "korea": "South Korea",
    "viet nam": "Vietnam",
}

# Unambiguous headline / grid_zone -> country inference (only used when country is missing)
COUNTRY_PATTERNS = [
    (r"\b(?:ercot|caiso|texas|california|arizona|nevada|new jersey|massachusetts|new york|florida|utah|colorado)\b", "United States"),
    (r"\b(?:new south wales|nsw roadmap|queensland|western australia|south australia|oasis ararat|hallett|edify energy|australian?)\b", "Australia"),
    (r"\b(?:scotland|scottish|ofgem|great britain|hunterston|rigifa)\b", "United Kingdom"),
    (r"\b(?:india|indian|seci|ntpc|nvvn|nlc india|gujarat|maharashtra|rajasthan|odisha|haryana|telangana|rvunl|aptransco|waaree|indigrid|khavda|bikaner)\b", "India"),
    (r"\b(?:germany|german|bavaria|mecklenburg|brandenburg|neckarwestheim|philippsburg|stadorf|hilgermissen)\b", "Germany"),
    (r"\b(?:italy|italian|italia|calabria|puglia|sicily|sicilia|campania|basilicata|melfi|valmontone|picerno|partinico|macse)\b", "Italy"),
    (r"\b(?:spain|spanish|extremadura|badajoz|zaragoza|castilla)\b", "Spain"),
    (r"\b(?:france|french)\b", "France"),
    (r"\b(?:poland|polish)\b", "Poland"),
    (r"\b(?:romania|romanian|buciumi|lower olt)\b", "Romania"),
    (r"\b(?:greece|greek)\b", "Greece"),
    (r"\b(?:bulgaria|bulgarian|tenevo)\b", "Bulgaria"),
    (r"\b(?:saudi arabia|saudi|almarai|sppc)\b", "Saudi Arabia"),
    (r"\b(?:oman|duqm|ibri)\b", "Oman"),
    (r"\b(?:egypt|egyptian|eetc|obelisk|dandara)\b", "Egypt"),
    (r"\b(?:morocco|moroccan)\b", "Morocco"),
    (r"\b(?:chile|chilean|antofagasta|tarapac[aá])\b", "Chile"),
    (r"\b(?:brazil|brazilian|lrcap)\b", "Brazil"),
    (r"\b(?:argentina|argentine|almagba)\b", "Argentina"),
    (r"\b(?:bangladesh)\b", "Bangladesh"),
    (r"\b(?:singapore|jurong island)\b", "Singapore"),
    (r"\b(?:japan|japanese|ibaraki|otawara)\b", "Japan"),
    (r"\b(?:south korea|korean|samsung sdi.*ess)\b", "South Korea"),
    (r"\b(?:south africa)\b", "South Africa"),
    (r"\b(?:syria|al-harfi)\b", "Syria"),
    (r"\b(?:moldova)\b", "Moldova"),
    (r"\b(?:dominican republic)\b", "Dominican Republic"),
    (r"\b(?:china|chinese|gansu|ningxia)\b", "China"),
]

# One-time corrections for verified entries from the Dec 2026 audit
FIXES = {
    "412.5 MWh German": {"country": "Germany", "project_name": "Thunder BESS", "mw": 180.0, "mwh": 412.5, "offtaker": "BKW", "revenue_model": "Tolling", "grid_zone": "Mecklenburg-Vorpommern"},
    "Thunder BESS": {"country": "Germany", "mw": 180.0, "mwh": 412.5, "offtaker": "BKW", "revenue_model": "Tolling", "grid_zone": "Mecklenburg-Vorpommern"},
    "Jurong Island": {"country": "Singapore"},
    "Ibaraki": {"country": "Japan"},
    "Merino Solar": {
        "country": "Australia",
        "project_name": "Merino",
        "status": "Announced",
        "modeling_constraints": "Grid connection secured; awaiting NSW state planning approval.",
    },
    "EDP secures grid connection for 450 MW/1.8 GWh BESS in Australia": {
        "country": "Australia",
        "project_name": "Merino Solar Hybrid Project",
        "status": "Announced",
        "modeling_constraints": "Grid connection secured; awaiting NSW state planning approval.",
    },
    "Buciumi": {"country": "Romania", "revenue_model": "Merchant", "grid_zone": "Bacău County"},
    "Blind Creek": {"mw": None, "duration_hrs": None},
    "Edison and Zelestra": {"revenue_model": "Tolling", "offtaker": "Edison", "grid_zone": "Campania"},
    "Qualitas buys 168-MWp": {"project_name": "Tarapacá", "offtaker": "Qualitas Energy", "status": "M&A"},
    "GreenGo secures 219.5 MW": {"grid_zone": "Calabria & Puglia", "revenue_model": "Capacity Market", "award_price": "€35,000/MW-yr (CDP)"},
    "ContourGlobal secures four battery projects": {"mwh": 1736.0, "duration_hrs": 4.0, "revenue_model": "Capacity Market", "modeling_constraints": "4 projects: 434 MW / 1,736 MWh nominal; 202 MW awarded in 2028 Capacity Market (do not double-count with 202 MW row)."},
    "Hanworth Battery Project": {"status": "Announced", "modeling_constraints": "Submitted for EPBC Act assessment; awaiting approval."},
    "Oasis Ararat": {"country": "Australia"},
    "Hunterston BESS": {"country": "United Kingdom"},
    "Hallett": {"country": "Australia"},
    "Apache Hill": {"country": "United States", "grid_zone": "ERCOT / Texas"},
    "Bangladesh launches EPC tender for 442 MW": {"country": "Bangladesh", "type": "Tender", "mw": 442.0},
    "Duqm and Ibri": {"country": "Oman", "project_name": "Duqm-Ibri BESS Project"},
    "Coal India Wins 975 MW Solar Project With 2,540 MWh BESS in Rajasthan": {
        "project_name": "Pugal Solar Park (Coal India lots)",
        "mw": 635.0,
        "mwh": 2540.0,
        "duration_hrs": 4.0,
        "grid_zone": "Rajasthan",
        "auction_name": "RSDCL/TN-03/2025-26",
        "award_price": "INR 3.42–3.54/kWh",
        "modeling_constraints": "Lot 1: 495 MW / 1,980 MWh + Lot 2: 140 MW / 560 MWh (975 MW is solar PV, not BESS). Subset of Pugal Solar Park 1,600 MW / 6,400 MWh auction.",
    },
    "Rajasthan Awards 2,450 MW Pugal Solar Park Project": {
        "record_scope": "Portfolio / Auction Total",
        "auction_name": "RSDCL/TN-03/2025-26",
        "modeling_constraints": "Auction aggregate (1,600 MW / 6,400 MWh BESS across winners); subset rows exist (e.g., Coal India 635 MW / 2,540 MWh).",
    },
    "Win RSDCL’s 2.45 GW Solar Plus 6.4 GW BESS Auction": {
        "mw": None,
        "mwh": 6400.0,
        "duration_hrs": None,
        "record_scope": "Portfolio / Auction Total",
        "auction_name": "RSDCL/TN-03/2025-26",
        "modeling_constraints": "Headline typo '6.4 GW' refers to 6.4 GWh (same RSDCL Pugal auction as 1,600 MW / 6,400 MWh row; do not double-count).",
    },
    "APTRANSCO floats 4 GWh standalone BESS re-tender in Andhra Pradesh": {
        "offtaker": "APTRANSCO",
        "grid_zone": "Andhra Pradesh",
    },
    "Charge Power awarded COD management for two Texas battery storage projects": {
        "modeling_constraints": "Aggregate of two ERCOT projects (150 MW / 300 MWh + 140 MW / 280 MWh = 290 MW / 580 MWh); avoid double-counting when portfolios are toggled on.",
    },
}

SITES = {"Bayasol", "Santanasol", "Mirasol", "Peravia Solar I"}
GENERIC = {"energy", "power", "renewables", "renewable", "solar", "group", "the", "corp", "company"}
FILLER = {"bess", "battery", "storage", "project", "solar", "hybrid", "farm", "facility", "energy", "and"}

SUFFIX_RE = re.compile(
    r"[,\s]+(ltd|limited|gmbh|inc|llc|plc|s\.?p\.?a\.?|s\.?a\.?|ag|group|holdings?|co\.?|corp\.?|corporation)\.?$",
    re.I,
)

STATUS_TABLE = [
    (r"\b(?:m&a|acqui\w*|sold|sale|takeover|buys?)\b", "M&A"),
    (r"\b(?:operat\w*|commission\w*|energiz\w*|energis\w*|live)\b(?<!decommission)(?<!decommissioned)", "Operational"),
    (r"\b(?:construct\w*|groundbreak\w*|building|starts? building|breaks? ground)\b", "Construction"),
    (r"\b(?:financ\w*|fid|loan|funding)\b", "Financed"),
    (r"\b(?:rtb|ready[- ]to[- ]build)\b", "RTB"),
    (r"\b(?:permit\w*|approv\w*|authoriz\w*|authoris\w*|consent\w*)\b", "Permitted"),
    (r"\b(?:announc\w*|plan(?:s|ned|ning)?|propos\w*)\b", "Announced"),
]
STATUS_RANK = {"Announced": 1, "Permitted": 2, "RTB": 3, "Financed": 4, "Construction": 5, "Operational": 6, "M&A": 3}

REVENUE_TABLE = [
    (r"\bmacse\b", "MACSE"),
    (r"\btoll\w*", "Tolling"),
    (r"\bcapacity\b", "Capacity Market"),
    (r"\bppa\b", "PPA"),
    (r"\bancillary\b", "Ancillary services"),
    (r"\barbitrage\b", "Arbitrage"),
    (r"\bmerchant\b", "Merchant"),
    (r"\bgrant\b|\bvgf\b", "Grant"),
    (r"\bofftake\b", "Offtake"),
]

# Non-BESS noise patterns (skipped from project tracker)
BESS_SIGNAL_RE = re.compile(
    r"\b(?:bess|batter\w*|storag\w*|accumul\w*|speicher\w*|bater\w*|megapack|macse|lrcap|cap[- ]and[- ]floor|ess\s+central|ldes)\b",
    re.I,
)
NOISE_RE = re.compile(
    r"(?:rooftop solar auction|oversubscribed solar auction|grid tariff reform|"
    r"splashes out .* as lng projects lag|partners with .* to expand sodium-ion)",
    re.I,
)

PORTFOLIO_HEADLINE_RE = re.compile(
    r"(?:targets? .* by 20\d\d|surpasses \d|authorizes nearly \d|selects hundreds|"
    r"awards \d[\d.,]*\s*(?:gw|gwh).*\b(?:across|storage projects)\b|across (?:two|state|multiple) .*tenders?|"
    r"invites bids for .*\b\d{2,}\s*gwh\b|seeks bids for .*\b[2-9]\s*gw\b|"
    r"projects totaling|approves two bess projects totaling|framework agreement for \d|"
    r"to acquire \d\s*gwh of|totaling \d[\d.,]*\s*gw\b|"
    r"mou\b|develop \d[\d.,]*\s*gw of solar and bess)",
    re.I,
)

def norm_title(title: str) -> str:
    return re.sub(r"\W+", "", (title or "").lower())[:100]

def words(text):
    return set(re.findall(r"\w+", (text or "").lower()))

def canon(value, table):
    val = value or ""
    if not val:
        return None
    if re.search(r"\b(?:decommission|pre[- ]?commission)\w*", val, re.I):
        return None
    return next((label for pattern, label in table if re.search(pattern, val, re.I)), None)

def to_float(val):
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if math.isfinite(val) and val > 0 else None
    s = str(val).strip().replace(",", "")
    if not s:
        return None
    m = re.search(r"^-?\d+(?:\.\d+)?$", s)
    if not m:
        return None
    f = float(s)
    return f if math.isfinite(f) and f > 0 else None

def is_noise(row: dict) -> bool:
    """Return True if a row is non-BESS news, policy reform, or an empty shell."""
    headline = str(row.get("headline") or "").strip()
    if headline and NOISE_RE.search(headline):
        return True
    # Only drop rows missing BOTH mw and mwh AND developer AND project_name AND revenue_model
    has_size = bool(to_float(row.get("mw")) or to_float(row.get("mwh")))
    has_entity = bool(row.get("developer") or row.get("project_name"))
    if headline and not has_size and not BESS_SIGNAL_RE.search(headline):
        return True
    if not has_size and not has_entity and not row.get("revenue_model") and not row.get("auction_name"):
        return True
    return False

def infer_country(row: dict):
    hay = " ".join(filter(None, [row.get("grid_zone"), row.get("project_name"), row.get("headline")]))
    if not hay:
        return None
    # Skip multi-country regional headlines so we don't misattribute
    if re.search(r"\bsoutheast(?:ern)? europe\b", hay, re.I):
        return None
    for pat, country in COUNTRY_PATTERNS:
        if re.search(pat, hay, re.I):
            return country
    return None

def fix_units(row: dict, stats: dict | None = None) -> dict:
    """Guard against the GWh->kWh (1,000x) conversion bug and coerce numeric types."""
    mw = to_float(row.get("mw"))
    mwh = to_float(row.get("mwh"))
    dur = to_float(row.get("duration_hrs"))

    label = row.get("project_name") or row.get("developer") or (row.get("headline") or "")[:45]

    # Case 1: Absolute MWh >= 1,000,000 (1,000 GWh+) is virtually always a GWh*1e6 bug
    if mwh is not None and mwh >= 1_000_000:
        fixed = round(mwh / 1000.0, 2)
        print(f"[UNIT FIX /1000] {label}: mwh {mwh:,.0f} -> {fixed:,.2f} MWh")
        mwh = fixed
        if stats is not None:
            stats["unit_fixes"] = stats.get("unit_fixes", 0) + 1

    # Case 2: Ratio MWh/MW >= 500 when both exist is also a 1,000x error
    if mw and mwh and (mwh / mw) >= 500:
        fixed = round(mwh / 1000.0, 2)
        print(f"[UNIT FIX ratio /1000] {label}: {mw} MW / {mwh:,.0f} MWh -> {fixed:,.2f} MWh")
        mwh = fixed
        if stats is not None:
            stats["unit_fixes"] = stats.get("unit_fixes", 0) + 1

    # Recompute / validate duration (allow up to 100h so LDES projects like 18h Rigifa survive!)
    if mw and mwh:
        hours = mwh / mw
        dur = round(hours, 1) if 0.25 <= hours <= 100 else None
    elif dur is not None and not (0.25 <= dur <= 100):
        dur = None

    row["mw"] = mw
    row["mwh"] = mwh
    row["duration_hrs"] = dur
    return row

def classify_scope(row: dict) -> str:
    mw = row.get("mw") or 0
    mwh = row.get("mwh") or 0
    headline = str(row.get("headline") or "")
    if row.get("type") == "Tender" and (mw >= 1500 or mwh >= 6000):
        return "Portfolio / Auction Total"
    if mwh > 20_000 or mw > 2_000:
        return "Portfolio / Auction Total"
    if row.get("project_name") and 0 < mwh <= 2_000 and mw <= 1_000:
        if not re.search(r"\btwo\b|\bacross\b|\bprojects totaling\b", headline, re.I):
            return "Single Project"
    if headline and PORTFOLIO_HEADLINE_RE.search(headline):
        # Exception: clearly named single massive project under 10 GWh like Hanworth
        if row.get("project_name") and mwh <= 10_000 and mw <= 2_000:
            if not re.search(r"\btwo\b|\bacross\b|\btotaling\b|to acquire \d\s*gwh", headline, re.I):
                return "Single Project"
        return "Portfolio / Auction Total"
    return row.get("record_scope") or "Single Project"

def clean_developer(dev):
    if not dev:
        return None
    d = str(dev).strip()
    while True:
        nd = SUFFIX_RE.sub("", d).strip(" ,.")
        if nd == d or not nd:
            break
        d = nd
    return d or None

def tidy(row, stats: dict | None = None):
    for key, value in list(row.items()):
        if isinstance(value, str):
            val = " ".join(value.split()) or None
            if (val or "").lower() in {"unknown", "n/a", "null", "not reported", "none", "nan"}:
                val = None
            row[key] = val
        elif isinstance(value, float) and math.isnan(value):
            row[key] = None

    country = row.get("country")
    if country:
        row["country"] = ALIASES.get(country.lower(), country)
    else:
        row["country"] = infer_country(row)

    row["developer"] = clean_developer(row.get("developer"))
    row["status"] = canon(row.get("status"), STATUS_TABLE)
    if row.get("revenue_model"):
        row["revenue_model"] = canon(row.get("revenue_model"), REVENUE_TABLE) or row["revenue_model"]

    fix_units(row, stats=stats)

    # Normalize extra_sources to a sorted unique list or None
    es = row.get("extra_sources")
    if isinstance(es, list):
        row["extra_sources"] = sorted({str(u).strip() for u in es if u and str(u).startswith("http")}) or None
    elif isinstance(es, str) and es.startswith("http"):
        row["extra_sources"] = [es.strip()]
    else:
        row["extra_sources"] = None

    return row

CHECK_KEYS = ["extracted_by", "verify_status", "verified_by", "disputed", "verified_on"]

def fix(row, stats: dict | None = None):
    row = dict(row)
    if row.get("record_scope") == "Auction Total":
        row["record_scope"] = "Portfolio / Auction Total"
    headline = row.get("headline") or ""
    for text, change in FIXES.items():
        if text in headline:
            for fk, fv in change.items():
                if fk == "status":
                    cur = canon(row.get("status"), STATUS_TABLE) if row.get("status") else None
                    if text in ("Merino Solar", "EDP secures grid connection for 450 MW/1.8 GWh BESS in Australia") and cur in (None, "Construction"):
                        row[fk] = fv
                    elif text == "Hanworth Battery Project" and cur in (None, "Permitted"):
                        row[fk] = fv
                    elif cur is None:
                        row[fk] = fv
                else:
                    row[fk] = fv
    # Fix RVUNL (Rajasthan utility) mislabeled as Tamil Nadu in multi-project roundup article
    if "RVUNL" in str(row.get("project_name") or "") and row.get("grid_zone") == "Tamil Nadu":
        row["grid_zone"] = "Rajasthan"
    row = tidy(row, stats=stats)
    if not row.get("type") or (row.get("type") == "Project" and re.search(r"\bfloats\b.*\btender\b|\btender\b.*\bfloats\b", headline, re.I)):
        row["type"] = "Tender" if re.search(r"\bfloats\b.*\btender\b|\btender\b.*\bfloats\b", headline, re.I) else "Project"
    row["type"] = row.get("type") or "Project"
    row["region"] = REGION_OF.get((row.get("country") or "").lower(), "Unassigned")
    forced_scope = next((chg["record_scope"] for txt, chg in FIXES.items() if txt in headline and "record_scope" in chg), None)
    row["record_scope"] = forced_scope or classify_scope(row)
    # Enforce uniform schema keys across every single record
    return {k: row.get(k, None) for k in [*SCHEMA_KEYS, *(c for c in CHECK_KEYS if c not in SCHEMA_KEYS)]}

def name_tokens(p):
    return words(p.get("project_name")) - FILLER - words(p.get("developer"))

def same(a, b):
    countries = a.get("country"), b.get("country")
    if a["type"] != b["type"] or (all(countries) and countries[0] != countries[1]):
        return False
    na, nb = name_tokens(a), name_tokens(b)
    if na and na == nb:
        return True
    # Catch swapped mw/mwh duplicate (e.g., Syria Al-Harfi mw=1077 vs mwh=1077)
    if (
        all(countries)
        and (a.get("developer") or "").lower() == (b.get("developer") or "").lower()
        and a.get("developer")
        and ((a.get("mw") and b.get("mwh") and not a.get("mwh") and not b.get("mw") and abs(a["mw"] - b["mwh"]) <= 1)
             or (a.get("mwh") and b.get("mw") and not a.get("mw") and not b.get("mwh") and abs(a["mwh"] - b["mw"]) <= 1))
    ):
        return True
    pairs = [(a[k], b[k]) for k in ("mw", "mwh") if a.get(k) and b.get(k)]
    shared = bool((words(a.get("developer")) - GENERIC) & (words(b.get("developer")) - GENERIC))
    tol = 0.05 if (shared and all(countries)) else 0.02
    if any(abs(x - y) > tol * max(x, y) for x, y in pairs):
        return False
    if pairs:
        return (all(countries) and shared) or (all(countries) and len(pairs) == 2 and not na and not nb)
    unsized = any(not (p.get("mw") or p.get("mwh")) for p in (a, b))
    both_named = bool(na and nb)
    return all(countries) and shared and unsized and not both_named

FACTORY_RE = re.compile(r"manufactur|gigafactory|factory|\b(bess|cell) plant\b", re.I)
# Corrections for records where numbers were wrong (matched on headline text)
CORRECTIONS = {
    "173.7 MW battery project in California": {"mwh": None, "duration_hrs": None, "capex": None},
    "128MWh DC-coupled BESS": {"mw": None, "duration_hrs": None, "project_name": None},
    "Avantus signs 800MW/3.2GWh offtake": {"capex": None},
    "Backed By 1,077 MW Battery": {"mw": None, "mwh": 1077.0},
    "8.78 million tonnes": {"mw": None},
    "1 GW Minya Solar": {"mw": None, "duration_hrs": None},
    "1 GW/600 MWh solar-plus-storage": {"mw": None, "duration_hrs": None},
    "of 12,230 MWh": {"record_scope": "Portfolio / Auction Total"},
}
STOP = set("a an the to of in on for and with its at by from as is battery storage energy bess project solar "
           "mw mwh gw gwh power news first new system pv tech".split())

def correct(row):
    for text, change in CORRECTIONS.items():
        if text in (row.get("headline") or ""):
            row.update(change)
    if FACTORY_RE.search(row.get("headline") or ""):
        row["type"] = "Manufacturing"
    return row

def title_words(row):
    title = re.sub(r"\s[-|]\s[^-|]+$", "", row.get("headline") or "")  # drop the outlet name
    return words(title) - STOP

def duplicate(a, b):
    """Second, broader test: the same announcement or giant project reported again."""
    if a["type"] != b["type"] or a.get("record_scope") != b.get("record_scope"):
        return False
    ca, cb = a.get("country"), b.get("country")
    if ca and cb and ca != cb:
        return False
    for k in ("mw", "mwh"):
        if a.get(k) and b.get(k) and abs(a[k] - b[k]) > 0.02 * max(a[k], b[k]):
            return False
    da, db = words(a.get("developer")) - GENERIC, words(b.get("developer")) - GENERIC
    if da and db and not da & db:
        return False
    same_mwh = bool(a.get("mwh") and b.get("mwh"))
    if same_mwh and a["mwh"] >= 3000 and ((ca and cb) or da & db):  # very few projects are this large
        return True
    ta, tb = title_words(a), title_words(b)
    overlap = len(ta & tb) / len(ta | tb) if ta and tb else 0
    return overlap >= (0.45 if same_mwh else 0.6)

def collapse(rows, stats):
    out = []
    for row in rows:
        match = next((p for p in out if duplicate(p, row)), None)
        if match:
            match.update({k: v for k, v in row.items() if match.get(k) is None})
            stats["merged"] = stats.get("merged", 0) + 1
        else:
            out.append(row)
    return out

def merge(rows, drop_noise: bool = True, stats: dict | None = None):
    if stats is None:
        stats = {"dropped_noise": 0, "unit_fixes": 0, "merged": 0}
    out = []
    for raw in rows:
        row = correct(fix(raw, stats=stats))
        if drop_noise and is_noise(row):
            stats["dropped_noise"] = stats.get("dropped_noise", 0) + 1
            continue
        # The four Dominican Republic sites are parts of the 552.4 MWh total
        if row.get("project_name") in SITES and "552.4" in (row.get("headline") or ""):
            stats["dropped_noise"] = stats.get("dropped_noise", 0) + 1
            continue
        match = next((p for p in out if same(p, row)), None)
        if match:
            stats["merged"] = stats.get("merged", 0) + 1
            for k, v in row.items():
                if v is None:
                    continue
                if k == "region" and match.get("region") in (None, "Unassigned") and v != "Unassigned":
                    match["region"] = v
                elif k == "status":
                    old_r = STATUS_RANK.get(match.get("status"), 0)
                    new_r = STATUS_RANK.get(v, 0)
                    if new_r > old_r:
                        match["status"] = v
                elif k == "extra_sources":
                    merged_urls = sorted(set((match.get("extra_sources") or []) + (v or [])))
                    match["extra_sources"] = merged_urls or None
                elif k == "source_url" and match.get("source_url") and v != match.get("source_url"):
                    extras = set(match.get("extra_sources") or [])
                    extras.add(v)
                    match["extra_sources"] = sorted(extras)
                elif match.get(k) is None:
                    match[k] = v
            # Re-check scope & region after merging new fields
            match["region"] = REGION_OF.get((match.get("country") or "").lower(), match.get("region") or "Unassigned")
            mh = match.get("headline") or ""
            forced_m = next((chg["record_scope"] for txt, chg in FIXES.items() if txt in mh and "record_scope" in chg), None)
            match["record_scope"] = forced_m or classify_scope(match)
        else:
            out.append(row)

    # Canonical spelling per developer
    spelling = {}
    for p in out:
        if p.get("developer"):
            p["developer"] = spelling.setdefault(p["developer"].lower(), p["developer"])
    return collapse(out, stats)

if __name__ == "__main__":
    from main import excel
    path = Path(__file__).resolve().parent.parent / "docs/data/projects.json"
    shutil.copy(path, path.parent.parent.parent / "projects_backup.json")
    old = json.loads(path.read_text(encoding="utf-8"))
    st = {"dropped_noise": 0, "unit_fixes": 0, "merged": 0}
    rows = merge(old, stats=st)
    path.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    excel(rows)
    single = sum(1 for r in rows if r["record_scope"] == "Single Project")
    port = sum(1 for r in rows if r["record_scope"] != "Single Project")
    unass = sum(1 for r in rows if r["region"] == "Unassigned")
    print(f"{len(old)} before -> {len(rows)} after | {st} | single={single}, portfolio={port}, unassigned={unass}")

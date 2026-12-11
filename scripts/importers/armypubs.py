#!/usr/bin/env python3
"""Import active US Army doctrine (ADP, FM, ATP) from the Army Publishing Directorate.

Reads the official list pages, then each publication's detail page for its
distribution restriction code. Responses are cached in .cache/ (delete it to refresh).

    python3 scripts/importers/armypubs.py [ADP FM ATP]
"""

import html
import re
import sys

from common import fetch, slug, title_case, topics_for, upsert

BASE = "https://armypubs.army.mil/ProductMaps/PubForm/"
LEVEL = {"ADP": "fundamental", "FM": "doctrine", "ATP": "tactics/techniques"}
ROW = re.compile(
    r'href="Details\.aspx\?PUB_ID=(\d+)"[^>]*>([^<]+)</a>\s*</td><td>([^<]*)</td><td>([^<]*)</td><td>([^<]*)</td>'
)


def field(page, label):
    """Value that follows a label on the printer-friendly detail page."""
    text = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", text))
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        if line.rstrip(":").strip().lower() == label.lower() and i + 1 < len(lines):
            return lines[i + 1]
    return ""


def distribution(code):
    # e.g. "A APPROVED FOR PUBLIC RELEASE; DISTRIBUTION IS UNLIMITED", "C U.S. GOVERNMENT AGENCIES ..."
    m = re.match(r"\s*([A-F])\b", code or "")
    return m.group(1) if m else "unknown"


def clean_title(t):
    t = html.unescape(t).strip()
    t = re.sub(r"\s*\((THIS (ITEM|PUB)|INCLUDES?|INCL|W/|WITH CHANGE)[^)]*\)\s*", " ", t, flags=re.I)
    t = re.sub(r"\s*\{[^}]*\}\s*", " ", t)
    return title_case(re.sub(r"\s+", " ", t).strip())


def main(series):
    entries = []
    for s in series:
        listing = fetch(f"{BASE}{s}.aspx", f"armypubs/{s}.html")
        rows = ROW.findall(listing)
        print(f"{s}: {len(rows)} publications", flush=True)
        for n, (pub_id, number, status, date, title) in enumerate(rows, 1):
            number = html.unescape(number).strip()
            if status.strip().upper() != "ACTIVE":
                continue
            detail = fetch(f"{BASE}Details_Printer.aspx?PUB_ID={pub_id}", f"armypubs/detail-{pub_id}.html")
            dist = distribution(field(detail, "Dist Restriction Code"))
            m = re.match(r"(\d{2})/(\d{2})/(\d{4})", date.strip())
            title_clean = clean_title(title)
            entries.append({
                "id": f"us-army-{slug(number)}",
                "title": title_clean,
                "designation": number,
                "country": "United States",
                "branch": "Army",
                "doctrine_level": LEVEL[s],
                "topics": topics_for(title_clean),
                "language": "en",
                "year": int(m.group(3)) if m else None,
                "distribution_statement": dist,
                "status": "current",
                "source_url": f"{BASE}Details.aspx?PUB_ID={pub_id}",
                "local_pdf": None,
            })
            if n % 25 == 0:
                print(f"  {s} {n}/{len(rows)}", flush=True)
    # The hand-written seed entries for these manuals are replaced by verified ones.
    # (Only dropped when the official list actually contains the replacement.)
    seeds = {"us-army-fm-3-0-2022": "us-army-fm-3-0", "us-army-adp-6-0-2019": "us-army-adp-6-0",
             "us-army-atp-3-21-8-2016": "us-army-atp-3-21-8", "us-army-fm-3-24-2014": "us-army-fm-3-24"}
    new_ids = {e["id"] for e in entries}
    upsert(entries, drop_ids=[old for old, new in seeds.items() if new in new_ids])


if __name__ == "__main__":
    main(sys.argv[1:] or ["ADP", "FM", "ATP"])

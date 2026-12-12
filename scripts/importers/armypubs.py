#!/usr/bin/env python3
"""Import active US Army doctrine (ADP, FM, ATP) and training circulars (TC) from the Army Publishing Directorate.

Reads the official list pages, then each publication's detail page for its
distribution restriction code. Responses are cached in .cache/ (delete it to refresh).

    python3 scripts/importers/armypubs.py [--public-only] [--allow-shrink] [ADP FM ATP TC]

Classified publications (CONFIDENTIAL and above) are kept as title-only records with a
`classification` field: their records are in the Army's public index, but the documents are not
publicly available. The site lists them separately. --public-only skips everything that isn't
Distribution A, which includes all classified publications.

Safety check: if a series comes back with fewer than 80% of the publications the catalogue holds
for it (a blocked or broken list page looks like that), nothing is written. --allow-shrink
overrides this after you've checked the drop is real.
"""

import html
import re
import sys
import urllib.parse

from common import fetch, load, slug, title_case, topics_for, upsert

BASE = "https://armypubs.army.mil/ProductMaps/PubForm/"
LEVEL = {"ADP": "fundamental", "FM": "doctrine", "ATP": "tactics/techniques", "TC": "training"}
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


def pdf_link(detail):
    """The publication's own PDF, from the "Unit Of Issue(s)" cell of its record.
    Distribution A files are public; B-F and classified files redirect to the Army's login."""
    m = re.search(r'id="MainContent_uoicontainer">(.*?)</div>', detail, re.S)
    for href, text in re.findall(r"href='([^']+)'[^>]*>([^<]+)</a>", m.group(1) if m else ""):
        if text.strip().upper() == "PDF" and href.lower().endswith(".pdf"):
            return urllib.parse.urljoin(BASE, href).replace(" ", "%20")
    return None


def distribution(code):
    # e.g. "A APPROVED FOR PUBLIC RELEASE; DISTRIBUTION IS UNLIMITED", "C U.S. GOVERNMENT AGENCIES ..."
    m = re.match(r"\s*([A-F])\b", code or "")
    return m.group(1) if m else "unknown"


# Topics chosen by hand where the title says little about the subject.
TOPICS = {"ADP 1": ["land operations", "leadership"]}  # "The Army"
OTHER_SERVICE = re.compile(r"\b(MCRP|MCWP|MCTP|NTTP|NTRP|AFTTP|AFMAN|CGTTP|USSOCOM)\b")
MARKING = r"(U|C|S|TS|CUI|FOUO)(//?[A-Z ,]+)?"


def split_title(t):
    """Raw APD title -> (clean title, [same publication's designations in other services])."""
    t = html.unescape(t).strip()
    t = re.sub(r"\s*\((THIS (ITEM|PUB)|INCLUDES?|INCL|W/|WITH CHANGE|PUBLISHED WITH)[^)]*\)\s*", " ", t, flags=re.I)
    aliases = []
    for block in re.findall(r"\{([^}]*)\}", t):  # {MCTP 3-34A (MCWP 3-17.4)}
        aliases += re.split(r"[,;/|]\s*|\s*\(|\)", block)
    t = re.sub(r"\s*\{[^}]*\}\s*", " ", t)
    m = re.search(r"\s*\(((?:[^()]|\([^()]*\))*)\)\s*$", t)  # trailing "(MCRP 3-31.3; NTTP 3-01.42)"
    if m and OTHER_SERVICE.search(m.group(1)):
        aliases += re.split(r"\s*[,;/|]\s*", m.group(1))
        t = t[: m.start()]
    # Portion markings: "(U) TITLE (S//NF)", "(CUI) TITLE"
    t = re.sub(rf"^\({MARKING}\)\s*|\s*\({MARKING}\)\s*$", "", t.strip())
    aliases = [re.sub(r"\s+", " ", a.strip(" *.")).upper() for a in aliases]
    aliases = [a for a in aliases if OTHER_SERVICE.search(a) and a]
    t = re.sub(r"\s+\.$", "", re.sub(r"\s+", " ", t).strip())  # "RIFLE AND CARBINE ." -> "RIFLE AND CARBINE"
    return title_case(t), aliases


def owned(e, series):
    return (e["source_url"].startswith(BASE) and e["doctrine_level"] in LEVEL.values()
            and e["designation"].split()[0] in series)


def main(series, public_only=False, allow_shrink=False):
    entries, skipped = [], []
    for s in series:
        listing = fetch(f"{BASE}{s}.aspx", f"armypubs/{s}.html")
        rows = ROW.findall(listing)
        print(f"{s}: {len(rows)} publications", flush=True)
        if not rows:
            sys.exit(f"{s}: no publications found on the list page; the page may be blocked or its layout changed")
        for n, (pub_id, number, status, date, title) in enumerate(rows, 1):
            number = html.unescape(number).strip()
            if status.strip().upper() != "ACTIVE":
                continue
            detail = fetch(f"{BASE}Details_Printer.aspx?PUB_ID={pub_id}", f"armypubs/detail-{pub_id}.html")
            dist = distribution(field(detail, "Dist Restriction Code"))
            classification = field(detail, "Security Classification").upper()
            if public_only and dist != "A":
                skipped.append(f"{number} ({classification or 'unknown'}, {dist})")
                continue
            m = re.match(r"(\d{2})/(\d{2})/(\d{4})", date.strip())
            title_clean, aliases = split_title(title)
            entry = {
                "id": f"us-army-{slug(number)}",
                "title": title_clean,
                "designation": number,
                "country": "United States",
                "branch": "Army",
                "doctrine_level": LEVEL[s],
                "topics": TOPICS.get(number) or topics_for(title_clean),
                "language": "en",
                "year": int(m.group(3)) if m else None,
                "distribution_statement": dist,
                "status": "current",
                "source_url": f"{BASE}Details.aspx?PUB_ID={pub_id}",
                # Only Distribution A PDFs open without an Army login (B-F and classified redirect
                # to Army sign-on), so only those are linked.
                "pdf_url": pdf_link(detail) if dist == "A" else None,
                "local_pdf": None,
            }
            if aliases:
                entry["also_published_as"] = aliases
            if classification and classification != "UNCLASSIFIED":
                entry["classification"] = classification
            entries.append(entry)
            if n % 25 == 0:
                print(f"  {s} {n}/{len(rows)}", flush=True)
    if skipped:
        print(f"skipped {len(skipped)}: {', '.join(skipped)}", flush=True)
    if not allow_shrink and not public_only:
        before = [e for e in load() if owned(e, series)]
        for s in series:
            had = sum(e["designation"].split()[0] == s for e in before)
            has = sum(e["designation"].split()[0] == s for e in entries)
            if had and has < 0.8 * had:
                sys.exit(f"{s}: {has} publications now, {had} in the catalogue. Not writing anything; "
                         "check the source, then re-run with --allow-shrink if the drop is real.")
    upsert(entries, owns=lambda e: owned(e, series))


if __name__ == "__main__":
    args = sys.argv[1:]
    main([a for a in args if not a.startswith("--")] or ["ADP", "FM", "ATP", "TC"],
         public_only="--public-only" in args, allow_shrink="--allow-shrink" in args)

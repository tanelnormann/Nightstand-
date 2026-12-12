#!/usr/bin/env python3
"""Import UK MOD doctrine from GOV.UK: JDPs, JDNs, joint concept notes, the UK editions of NATO
AJPs, the law of armed conflict manuals (JSP 383, JSP 381) and the doctrine centre's handbooks.

Uses the public GOV.UK Content and Search APIs. Responses are cached in .cache/.

    python3 scripts/importers/govuk.py
"""

import json
import re
import sys
import urllib.parse

from common import fetch, slug, topics_for, upsert

API = "https://www.gov.uk/api"
COLLECTIONS = {
    "joint-doctrine-publication-jdp": ("United Kingdom", "JDP"),
    "joint-doctrine-note-jdn": ("United Kingdom", "JDN"),
    "allied-joint-publication-ajp": ("NATO", "AJP"),
    # Concept notes; pages without a JCN/JCCN number (e.g. Medical Operating Concept) are skipped.
    "joint-concept-note-jcn": ("United Kingdom", "JCN"),
}
# Publications outside the collections, added by hand (GOV.UK base paths).
EXTRA_PATHS = {
    "/government/publications/army-doctrine-publication-operations": ("United Kingdom", "ADP"),
    "/government/publications/jsp-383-the-joint-service-manual-of-the-law-of-armed-conflict-2004-edition": ("United Kingdom", "JSP"),
    "/government/publications/jsp-381-aide-memoire-on-the-law-of-armed-conflict": ("United Kingdom", "JSP"),
    # Development, Concepts and Doctrine Centre handbooks (no publication number).
    "/government/publications/a-guide-to-red-teaming": ("United Kingdom", "DCDC"),
    "/government/publications/defence-wargaming-handbook": ("United Kingdom", "DCDC"),
    "/government/publications/influence-wargaming-handbook": ("United Kingdom", "DCDC"),
    "/government/publications/defence-experimentation-for-force-development-handbook": ("United Kingdom", "DCDC"),
}
# Hand corrections where the GOV.UK page data is misleading, keyed by base path.
OVERRIDES = {
    # The page is titled "Operations" but now holds ADP Land Operations, added 31 Mar 2017, withdrawn 25 May 2022.
    "/government/publications/army-doctrine-publication-operations": {
        "title": "Land Operations", "designation": "ADP", "year": 2017,
        "topics": ["land operations", "operations"],
    },
    # The page went up in 2011, but the manual is the 2004 edition (amended since).
    "/government/publications/jsp-383-the-joint-service-manual-of-the-law-of-armed-conflict-2004-edition": {
        "year": 2004, "topics": ["law of armed conflict"],
    },
    "/government/publications/jsp-381-aide-memoire-on-the-law-of-armed-conflict": {"topics": ["law of armed conflict"]},
}
EDITION_NOTE = re.compile(r"\badded\b|new (version|edition)|updated version|\bedition\b|first published", re.I)
NOISE_NOTE = re.compile(r"link|video|audio|minor|transcript|summary|bite-?size|typo|format|accessib", re.I)


def get_json(path, cache):
    return json.loads(fetch(API + path, cache, delay=0.3))


def designation_of(title):
    m = re.search(r"\(((?:JDP|JDN|AJP|AAP|ADP|JWP|AJD|JCCN|JCN|JSP)[^)]*)\)", title)
    return m.group(1).strip() if m else ""


def edition_of(doc):
    for a in doc.get("details", {}).get("attachments", []):
        m = re.search(r"\bEdition\s+([A-Z])\b", a.get("title", ""))
        if m and not a.get("title", "").lower().startswith(("executive summary", "bite", "doctrine bitesize")):
            return m.group(1)
    return ""


def year_of(doc):
    """Year of the current edition: a year in the main attachment's title, else the latest
    change-history note that looks like a new edition went up, else first publication."""
    for a in doc.get("details", {}).get("attachments", [])[:1]:
        if "withdrawn" in a.get("title", "").lower():
            continue
        m = re.search(r"\b(19[5-9]\d|20\d\d)\b", a.get("title", ""))
        if m:
            return int(m.group(1))
    history = doc.get("details", {}).get("change_history", [])
    for h in sorted(history, key=lambda h: h.get("public_timestamp", ""), reverse=True):
        note = h.get("note", "")
        if EDITION_NOTE.search(note) and not NOISE_NOTE.search(note):
            return int(h["public_timestamp"][:4])
    ts = doc.get("first_published_at") or doc.get("public_updated_at") or ""
    return int(ts[:4]) if ts[:4].isdigit() else None


def pdf_of(doc):
    """The main document's PDF: the first PDF attachment that isn't a summary or a transcript."""
    for a in doc.get("details", {}).get("attachments", []):
        title = a.get("title", "").strip().lower()
        if a.get("content_type") == "application/pdf" and not title.startswith(
                ("executive summary", "bite", "doctrine bitesize", "video", "audio", "summary")):
            return a.get("url")
    return None


def level_of(series, designation):
    if series == "JDN":
        return "doctrine note"
    if series == "JCN":
        return "concept"
    if series in ("JSP", "DCDC"):
        return "reference"
    if re.match(r"(JDP 0-|AJP-01\b|ADP)", designation):
        return "fundamental"
    return "doctrine"


def entry(doc, country, series):
    title_full = doc["title"].strip()
    designation = designation_of(title_full) or series
    title = re.sub(r"\s*\([^)]*\)\s*$", "", title_full).strip() or title_full
    edition = edition_of(doc)
    # "Allied Joint Doctrine for Land Operations" -> match topics on "Land Operations" only
    topic_title = re.sub(r"^Allied Joint Doctrine for (the )?", "", title)
    if series == "AJP":
        topic_title += " multinational"
    desc = re.sub(r"<[^>]+>", " ", doc.get("description") or "")
    withdrawn = bool(doc.get("withdrawn_notice"))
    prefix = "nato" if country == "NATO" else "uk"
    if series == "DCDC":  # handbooks have no number: shelve them under the publisher
        designation = "DCDC Handbook"
    return {
        "id": f"{prefix}-{slug(designation)}" if series != "DCDC" else f"uk-dcdc-{slug(title)}",
        "title": title,
        "designation": (f"{designation} {title}" if designation == series and series != "JCN"
                        else f"{designation} Edition {edition}" if edition else designation),
        "country": country,
        "branch": "Army" if series == "ADP" else "Joint",
        "doctrine_level": level_of(series, designation),
        "topics": topics_for(topic_title) if topics_for(topic_title) != ["general"] else topics_for(topic_title, desc),
        "language": "en",
        "year": year_of(doc),
        "distribution_statement": "public-release",
        "status": "withdrawn" if withdrawn else "current",
        "source_url": "https://www.gov.uk" + doc["base_path"],
        "pdf_url": pdf_of(doc),
        "local_pdf": None,
    }


def main():
    targets = {}  # base_path -> (country, series)
    for coll, meta in COLLECTIONS.items():
        c = get_json(f"/content/government/collections/{coll}", f"govuk/coll-{coll}.json")
        ids = [i for g in c["details"].get("collection_groups", []) for i in g.get("documents", [])]
        q = "&".join("filter_content_id=" + urllib.parse.quote(i) for i in ids)
        found = json.loads(fetch(f"{API}/search.json?{q}&count=200&fields=link,title", f"govuk/ids-{coll}.json"))
        for r in found["results"]:
            targets[r["link"]] = meta
        print(f"{coll}: {len(ids)} listed, {len(found['results'])} resolved", flush=True)
        if not ids or len(found["results"]) < 0.8 * len(ids):
            sys.exit(f"{coll}: only {len(found['results'])} of {len(ids)} documents resolved; not writing anything")
    targets.update(EXTRA_PATHS)

    entries, seen = [], set()
    for path, (country, series) in sorted(targets.items()):
        doc = get_json(f"/content{path}", "govuk/doc" + path.replace("/", "_") + ".json")
        if doc.get("document_type") == "redirect" or "title" not in doc:
            continue
        if series == "JCN" and not designation_of(doc["title"]):
            continue
        e = entry(doc, country, series)
        e.update(OVERRIDES.get(path, {}))
        if e["id"] in seen:  # two pages for one designation: keep the first, make the id unique
            e["id"] += "-" + slug(e["title"])[:40]
        seen.add(e["id"])
        entries.append(e)
    upsert(entries)


if __name__ == "__main__":
    main()

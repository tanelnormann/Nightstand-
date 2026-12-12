#!/usr/bin/env python3
"""Import UK MOD doctrine from GOV.UK: JDPs, JDNs and the UK editions of NATO AJPs.

Uses the public GOV.UK Content and Search APIs. Responses are cached in .cache/.

    python3 scripts/importers/govuk.py
"""

import json
import re
import urllib.parse

from common import fetch, slug, topics_for, upsert

API = "https://www.gov.uk/api"
COLLECTIONS = {
    "joint-doctrine-publication-jdp": ("United Kingdom", "JDP"),
    "joint-doctrine-note-jdn": ("United Kingdom", "JDN"),
    "allied-joint-publication-ajp": ("NATO", "AJP"),
}
# Publications outside the collections, added by hand (GOV.UK base paths).
EXTRA_PATHS = {
    "/government/publications/army-doctrine-publication-operations": ("United Kingdom", "ADP"),
}
# Hand corrections where the GOV.UK page data is misleading, keyed by base path.
OVERRIDES = {
    # The page is titled "Operations" but now holds ADP Land Operations, added 31 Mar 2017, withdrawn 25 May 2022.
    "/government/publications/army-doctrine-publication-operations": {
        "title": "Land Operations", "designation": "ADP", "year": 2017,
        "topics": ["land operations", "operations"],
    },
}
EDITION_NOTE = re.compile(r"\badded\b|new (version|edition)|updated version|\bedition\b|first published", re.I)
NOISE_NOTE = re.compile(r"link|video|audio|minor|transcript|summary|bite-?size|typo|format|accessib", re.I)


def get_json(path, cache):
    return json.loads(fetch(API + path, cache, delay=0.3))


def designation_of(title):
    m = re.search(r"\(((?:JDP|JDN|AJP|AAP|ADP|JWP|AJD)[^)]*)\)", title)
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
    return {
        "id": f"{prefix}-{slug(designation)}",
        "title": title,
        "designation": (f"{designation} {title}" if designation == series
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
    targets.update(EXTRA_PATHS)

    entries, seen = [], set()
    for path, (country, series) in sorted(targets.items()):
        doc = get_json(f"/content{path}", "govuk/doc" + path.replace("/", "_") + ".json")
        if doc.get("document_type") == "redirect" or "title" not in doc:
            continue
        e = entry(doc, country, series)
        e.update(OVERRIDES.get(path, {}))
        if e["id"] in seen:  # two pages for one designation: keep the first, make the id unique
            e["id"] += "-" + slug(e["title"])[:40]
        seen.add(e["id"])
        entries.append(e)
    upsert(entries, drop_ids=["nato-ajp-01-f", "uk-army-land-operations-2017"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Summarise what changed between two versions of catalogue.json, as Markdown.

    python3 scripts/diff_catalogue.py OLD.json NEW.json

Used by the weekly refresh to describe its pull request. Lists added and removed publications and,
for the rest, the fields that changed, so a reviewer can see what moved without reading JSON.
"""

import json
import sys

# Fields worth naming in a change, in the order they're shown. Others are summed up as "other".
FIELDS = ["designation", "title", "year", "status", "superseded_by", "distribution_statement", "classification",
          "pdf_url", "source_url", "also_published_as", "topics", "copies"]
MAX_ROWS = 200  # per section; a pull request body has a size limit


def label(e):
    return f"**{e['designation']}** {e['title']}"


def show(v):
    if v is None:
        return "none"
    if isinstance(v, list):
        return ", ".join(str(x) if not isinstance(x, dict) else x.get("url", "") for x in v) or "none"
    s = str(v)
    return s if len(s) <= 90 else s[:87] + "…"


def section(title, rows):
    if not rows:
        return []
    out = [f"### {title} ({len(rows)})", ""]
    out += [f"- {r}" for r in rows[:MAX_ROWS]]
    if len(rows) > MAX_ROWS:
        out.append(f"- …and {len(rows) - MAX_ROWS} more")
    return out + [""]


def main(old_path, new_path):
    old = {e["id"]: e for e in json.load(open(old_path, encoding="utf-8"))}
    new = {e["id"]: e for e in json.load(open(new_path, encoding="utf-8"))}

    added = [label(new[i]) for i in sorted(new.keys() - old.keys(), key=lambda i: new[i]["designation"])]
    removed = [label(old[i]) for i in sorted(old.keys() - new.keys(), key=lambda i: old[i]["designation"])]
    # A new edition usually shows up as a changed year (and a new PDF), so list those first.
    editions, changed, mirrored = [], [], 0
    for i in sorted(old.keys() & new.keys(), key=lambda i: new[i]["designation"]):
        a, b = old[i], new[i]
        if a == b:
            continue
        if {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)} == {"mirror_url"}:
            mirrored += 1  # only the mirror link changed: counted, not listed
            continue
        diffs = [f"{f}: {show(a.get(f))} → {show(b.get(f))}" for f in FIELDS if a.get(f) != b.get(f)]
        if any(a.get(k) != b.get(k) for k in (a.keys() | b.keys()) - set(FIELDS)):
            diffs.append("other fields")
        row = f"{label(b)}: " + "; ".join(diffs)
        (editions if a.get("year") != b.get("year") else changed).append(row)

    total = len(added) + len(removed) + len(editions) + len(changed) + mirrored
    lines = [f"{len(new)} entries ({len(new) - len(old):+d}). "
             f"{len(added)} added, {len(removed)} removed, {len(editions) + len(changed)} changed."
             + (f" Mirror link added, changed or removed on {mirrored} more." if mirrored else ""), ""]
    if not total:
        lines.append("No changes.")
    lines += section("Added", added)
    lines += section("Removed (no longer active at the source)", removed)
    lines += section("New year (likely a new edition)", editions)
    lines += section("Other changes", changed)
    print("\n".join(lines).rstrip() + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])

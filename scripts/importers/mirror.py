#!/usr/bin/env python3
"""Add `mirror_url` to entries whose official PDF has a copy in the GitHub release.

    python3 scripts/importers/mirror.py

Reads data/mirror.json, which scripts/mirror_pdfs.py writes after uploading (it lists only files
that are in the release, so no mirror link can point at nothing). Run after the other importers:
they replace entries without this field. Only Distribution A and public-domain entries get one.
"""

import json
from pathlib import Path

from common import load, save

MANIFEST = Path(__file__).parent / "data" / "mirror.json"
REHOSTABLE = {"A", "public-domain"}


def apply(data, manifest):
    count = 0
    for e in data:
        url = manifest.get(e.get("pdf_url") or "")
        if url and e.get("distribution_statement") in REHOSTABLE:
            e["mirror_url"] = url
            count += 1
        else:
            e.pop("mirror_url", None)
    return count


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    data = load()
    n = apply(data, manifest)
    save(data)
    print(f"mirror links on {n} entries")


if __name__ == "__main__":
    main()

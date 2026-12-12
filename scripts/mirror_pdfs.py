#!/usr/bin/env python3
"""Copy the open (Distribution A) Army PDFs to a GitHub release, for visitors who can't reach
armypubs.army.mil.

    GH_TOKEN=... GITHUB_REPOSITORY=owner/repo python3 scripts/mirror_pdfs.py

Why: the Defense Department's DNS doesn't answer lookups from many networks outside the US, so
armypubs links fail there ("DNS_PROBE_FINISHED_NXDOMAIN"). Distribution A means "approved for
public release; distribution is unlimited", so these files may be republished. Nothing else is
copied: the catalogue entry must be Distribution A AND the file must sit in the Army's public
DR_a folder, and a download that redirects anywhere (such as a sign-on page) is refused.

Run by the weekly refresh workflow on GitHub, whose servers can reach armypubs. It uploads files
the release doesn't have yet, deletes copies of editions that were replaced, and writes
scripts/importers/data/mirror.json ({official PDF URL: mirror URL}) listing only files that are
actually in the release. scripts/importers/mirror.py then adds `mirror_url` to those entries.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "importers"))
from common import CATALOGUE, USER_AGENT  # noqa: E402

TAG = "army-pdfs"
MANIFEST = Path(__file__).parent / "importers" / "data" / "mirror.json"
OFFICIAL = re.compile(r"^https://armypubs\.army\.mil/epubs/DR_pubs/DR_a/[^?#]+\.pdf$", re.I)
DELAY = 0.5  # seconds between downloads, to be polite to armypubs


def asset_name(pdf_url):
    """The file name as the release stores it: GitHub would rewrite other characters anyway."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", urllib.parse.unquote(pdf_url.rsplit("/", 1)[1]))


def wanted(data):
    """{official PDF URL: asset name} for every open Army PDF in the catalogue."""
    return {e["pdf_url"]: asset_name(e["pdf_url"]) for e in data
            if e.get("distribution_statement") == "A" and OFFICIAL.match(e.get("pdf_url") or "")}


def gh(*args, capture=True):
    return subprocess.run(["gh", *args], check=True, text=True, capture_output=capture).stdout


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download(url, dest):
    """Fetch one PDF without following redirects; check it really is a PDF."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.build_opener(_NoRedirect).open(req, timeout=120) as r, open(dest, "wb") as f:
        if not r.headers.get("Content-Type", "").startswith("application/pdf"):
            raise ValueError(f"not a PDF: {r.headers.get('Content-Type')}")
        first = r.read(5)
        if first != b"%PDF-":
            raise ValueError("not a PDF file")
        f.write(first)
        while chunk := r.read(1 << 20):
            f.write(chunk)


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    data = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    want = wanted(data)
    if len(set(want.values())) != len(want):
        sys.exit("two PDFs would get the same file name in the release")

    try:
        gh("release", "view", TAG, "--repo", repo, "--json", "tagName")
    except subprocess.CalledProcessError:
        gh("release", "create", TAG, "--repo", repo, "--latest=false", "--title", "Army PDF mirror",
           "--notes", "Copies of Distribution A (approved for public release; distribution is unlimited) "
                      "Army publications from armypubs.army.mil, for readers who can't reach that site. "
                      "Maintained by the weekly refresh workflow.")
    assets = json.loads(gh("release", "view", TAG, "--repo", repo, "--json", "assets"))["assets"]
    have = {a["name"] for a in assets}

    missing = [(u, n) for u, n in want.items() if n not in have]
    print(f"{len(want)} open Army PDFs, {len(have)} in the release, {len(missing)} to upload", flush=True)
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, (url, name) in enumerate(missing, 1):
            path = Path(tmp) / name
            try:
                download(url, path)
                gh("release", "upload", TAG, str(path), "--repo", repo, "--clobber")
                have.add(name)
            except (urllib.error.URLError, ValueError, OSError, subprocess.CalledProcessError) as e:
                failed.append(f"{name}: {e}")
            finally:
                path.unlink(missing_ok=True)
            if i % 25 == 0:
                print(f"  {i}/{len(missing)}", flush=True)
            time.sleep(DELAY)

    # Copies of editions no longer in the catalogue.
    stale = sorted(have - set(want.values()))
    for name in stale:
        gh("release", "delete-asset", TAG, name, "--repo", repo, "--yes")
        have.discard(name)

    base = f"https://github.com/{repo}/releases/download/{TAG}/"
    manifest = {u: base + urllib.parse.quote(n) for u, n in sorted(want.items()) if n in have}
    MANIFEST.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"mirrored {len(manifest)} of {len(want)}; removed {len(stale)} old copies; {len(failed)} failed", flush=True)
    for f in failed[:50]:
        print(f"  failed: {f}")


if __name__ == "__main__":
    main()

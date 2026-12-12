#!/usr/bin/env python3
"""Check every link in catalogue.json: source pages, publisher PDFs and public copies.

    python3 scripts/check_links.py [--summary FILE]

Prints a Markdown report (and appends it to FILE, e.g. $GITHUB_STEP_SUMMARY). Exits 1 if a link
is gone (404/410) or now leads to a login page, because the catalogue promises neither happens.

A link ending in .pdf that answers with an HTML page counts as gone: armypubs.army.mil answers a
missing file with "200 OK" and an error page. (Pages that aren't PDFs can't be checked this way;
the weekly refresh removes publications that leave the Army's index.)

Redirects are followed by hand, one hop at a time, so a redirect to a sign-on page is caught
without contacting it: restricted Army PDFs answer with a 302 to federation.eams.army.mil/sso.

Not counted as failures, only reported:
  - hosts that refuse automated requests (marines.mil, jcs.mil) are skipped;
  - 202 (Cloudflare's bot check), 403 and 5xx answers, timeouts and connection errors, which are usually bot blocking or a
    passing outage rather than a dead link;
  - a host where most links fail that way is reported once, as refusing the checker.
"""

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "importers"))
from common import CATALOGUE, USER_AGENT  # noqa: E402

UNCHECKABLE = ("marines.mil", "jcs.mil")
LOGIN = re.compile(r"/sso/|login|signin|sign-in|authenticate|eams\.army\.mil", re.I)
PER_HOST = 2      # parallel requests per host
DELAY = 0.25      # seconds between requests on one connection, to be polite
TIMEOUT = 30


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # surface 3xx as HTTPError so each hop can be inspected


OPENER = urllib.request.build_opener(_NoRedirect)


def request(url, method):
    headers = {"User-Agent": USER_AGENT}
    if method == "GET":
        headers["Range"] = "bytes=0-0"  # one byte is enough to know the file is there
    req = urllib.request.Request(url, method=method, headers=headers)
    try:
        with OPENER.open(req, timeout=TIMEOUT) as r:
            return r.status, None, r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location"), ""


def check(url):
    """-> (outcome, detail). outcome: ok, gated, gone, refused, error, skipped."""
    expect_pdf = urllib.parse.urlsplit(url).path.lower().endswith(".pdf")
    for _ in range(6):
        host = urllib.parse.urlsplit(url).hostname or ""
        if LOGIN.search(url):
            return "gated", url
        if any(host == h or host.endswith("." + h) for h in UNCHECKABLE):
            return "skipped", host
        for attempt in range(2):
            try:
                status, location, kind = request(url, "HEAD")
                if status in (403, 405, 501):  # some servers don't answer HEAD
                    status, location, kind = request(url, "GET")
                break
            except Exception as e:  # timeouts, resets, DNS, proxy refusals
                if attempt:
                    return "error", type(e).__name__ + ": " + str(e)[:80]
                time.sleep(3)
        if 300 <= status < 400 and location:
            url = urllib.parse.urljoin(url, location)
            continue
        if status == 202:  # Cloudflare's bot check (irp.fas.org): "accepted", empty page
            return "refused", "HTTP 202, a bot check"
        if 200 <= status < 300:
            if expect_pdf and kind.startswith("text/html"):
                return "gone", "an HTML page instead of the PDF"
            return "ok", None
        if status in (404, 410):
            return "gone", f"HTTP {status}"
        return ("refused" if status in (401, 403, 429) else "error"), f"HTTP {status}"
    return "error", "too many redirects"


def run(urls):
    by_host = defaultdict(list)
    for u in urls:
        by_host[urllib.parse.urlsplit(u).hostname or ""].append(u)
    chunks = [lst[i::PER_HOST] for lst in by_host.values() for i in range(PER_HOST) if lst[i::PER_HOST]]

    def work(chunk):
        out = {}
        for u in chunk:
            out[u] = check(u)
            time.sleep(DELAY)
        return out

    results = {}
    with ThreadPoolExecutor(max_workers=16) as pool:
        for part in pool.map(work, chunks):
            results.update(part)
    return results, by_host


def main(argv):
    summary = argv[argv.index("--summary") + 1] if "--summary" in argv else None
    data = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    uses = defaultdict(list)  # url -> [(designation, field)]
    for e in data:
        links = [("source", e.get("source_url")), ("pdf", e.get("pdf_url"))]
        links += [("copy", c.get("url")) for c in e.get("copies", [])]
        for field, url in links:
            if isinstance(url, str) and url.startswith(("http://", "https://")):
                uses[url].append((e["designation"], field))

    started = time.time()
    results, by_host = run(list(uses))

    # A host where most links are refused or error out is blocking the checker, not broken.
    blocked = {}
    for host, lst in by_host.items():
        bad = sum(results[u][0] in ("refused", "error") for u in lst)
        if len(lst) >= 5 and bad >= 0.5 * len(lst):
            blocked[host] = (bad, len(lst))

    def rows(kind):
        out = []
        for u, (outcome, detail) in sorted(results.items()):
            if outcome != kind or (kind in ("refused", "error") and urllib.parse.urlsplit(u).hostname in blocked):
                continue
            who = ", ".join(f"{d} ({f})" for d, f in uses[u][:3])
            out.append(f"- {who}: {u}" + (f" ({detail})" if detail and kind != "gated" else ""))
        return out

    count = defaultdict(int)
    for outcome, _ in results.values():
        count[outcome] += 1
    lines = [f"## Link check: {len(results)} links in {time.time() - started:.0f} s", "",
             f"{count['ok']} fine, {count['gone']} gone, {count['gated']} behind a login, "
             f"{count['refused'] + count['error']} refused or unreachable, {count['skipped']} not checkable.", ""]
    for title, kind in [("Gone (404/410): fix or remove", "gone"),
                        ("Now behind a login: remove the link", "gated"),
                        ("Refused (403/429), probably bot blocking", "refused"),
                        ("Unreachable or server error, possibly temporary", "error")]:
        r = rows(kind)
        if r:
            lines += [f"### {title} ({len(r)})", "", *r[:150], *(["- …"] if len(r) > 150 else []), ""]
    if blocked:
        lines += ["### Hosts refusing the checker", "",
                  *[f"- {h}: {b} of {n} links refused or unreachable" for h, (b, n) in sorted(blocked.items())], ""]
    skipped = sorted({d for o, d in results.values() if o == "skipped"})
    if skipped:
        lines += [f"Not checked (these sites refuse automated requests): {', '.join(skipped)}.", ""]

    report = "\n".join(lines)
    print(report)
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(report + "\n")
    return 1 if count["gone"] or count["gated"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

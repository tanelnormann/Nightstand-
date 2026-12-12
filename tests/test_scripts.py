"""Tests for the link checker and the change summary, offline: python3 -m unittest discover -s tests"""

import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# The checker must reach the local test server directly, not through a proxy.
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_links  # noqa: E402
import diff_catalogue  # noqa: E402
import mirror_pdfs  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    """A tiny site with one of each kind of link the checker has to tell apart."""

    def reply(self):
        path = self.path
        if path == "/ok.pdf":
            self.send(200, "application/pdf")
        elif path == "/soft404.pdf":                     # armypubs: "200 OK" and an error page
            self.send(200, "text/html; charset=utf-8")
        elif path == "/gone":
            self.send(404, "text/html")
        elif path == "/moved.pdf":
            self.send(301, "text/html", {"Location": "/ok.pdf"})
        elif path == "/restricted.pdf":                   # restricted Army PDF: off to sign-on
            self.send(302, "text/html", {"Location": "https://federation.eams.army.mil/sso/authenticate/?u=x"})
        elif path == "/nohead":
            self.send(405 if self.command == "HEAD" else 200, "text/html")
        elif path == "/botcheck.pdf":                     # Cloudflare in front of irp.fas.org
            self.send(202, "text/html; charset=UTF-8")
        elif path == "/real.pdf":
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(b"%PDF-1.7 fake")
            return
        elif path == "/fake.pdf":                         # says PDF, isn't one
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(b"<html>error</html>")
            return
        elif path == "/blocked":
            self.send(403, "text/html")
        else:
            self.send(500, "text/html")

    def send(self, code, kind, headers=()):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", "0")
        for k, v in dict(headers).items():
            self.send_header(k, v)
        self.end_headers()

    do_HEAD = do_GET = reply

    def log_message(self, *args):
        pass


class LinkChecker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        check_links.DELAY = 0

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def outcome(self, path):
        return check_links.check(self.base + path)[0]

    def test_outcomes(self):
        self.assertEqual(self.outcome("/ok.pdf"), "ok")
        self.assertEqual(self.outcome("/moved.pdf"), "ok")        # redirect followed
        self.assertEqual(self.outcome("/soft404.pdf"), "gone")    # HTML where a PDF should be
        self.assertEqual(self.outcome("/gone"), "gone")
        self.assertEqual(self.outcome("/restricted.pdf"), "gated")  # sign-on host never contacted
        self.assertEqual(self.outcome("/nohead"), "ok")           # falls back to GET
        self.assertEqual(self.outcome("/blocked"), "refused")     # reported, not failed
        self.assertEqual(self.outcome("/botcheck.pdf"), "refused")  # not "gone"

    def test_uncheckable_hosts_are_skipped(self):
        self.assertEqual(check_links.check("https://www.marines.mil/anything")[0], "skipped")

    def test_exit_code(self):
        def run(links):
            with tempfile.TemporaryDirectory() as d:
                cat = Path(d) / "catalogue.json"
                cat.write_text(json.dumps([{"designation": f"X {i}", "source_url": self.base + p}
                                           for i, p in enumerate(links)]))
                saved, check_links.CATALOGUE = check_links.CATALOGUE, cat
                try:
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        code = check_links.main([])
                finally:
                    check_links.CATALOGUE = saved
                return code, out.getvalue()

        self.assertEqual(run(["/ok.pdf", "/blocked"])[0], 0)       # bot blocking doesn't fail the run
        code, report = run(["/ok.pdf", "/gone"])
        self.assertEqual(code, 1)
        self.assertIn("Gone (404/410)", report)
        self.assertEqual(run(["/restricted.pdf"])[0], 1)


class Mirror(unittest.TestCase):
    """The PDF mirror copies only open Army PDFs, and only real ones."""

    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_only_distribution_a_in_the_public_folder(self):
        a = "https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN1-ATP_3-0-000-WEB-1.pdf"
        c = "https://armypubs.army.mil/epubs/DR_pubs/DR_c/ARN2-ATP_3-1-000-WEB-1.pdf"
        data = [
            {"distribution_statement": "A", "pdf_url": a},
            {"distribution_statement": "C", "pdf_url": c},                  # restricted
            {"distribution_statement": "A", "pdf_url": c},                  # mislabelled, wrong folder
            {"distribution_statement": "A", "pdf_url": "https://example.org/x.pdf"},
            {"distribution_statement": "A", "pdf_url": None},
        ]
        self.assertEqual(mirror_pdfs.wanted(data), {a: "ARN1-ATP_3-0-000-WEB-1.pdf"})

    def test_asset_names(self):
        self.assertEqual(mirror_pdfs.asset_name("https://x/DR_a/ARN1%20TC 3-04 (1).pdf"), "ARN1-TC-3-04-1-.pdf")

    def test_download_checks_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "x.pdf"
            mirror_pdfs.download(self.base + "/real.pdf", dest)
            self.assertTrue(dest.read_bytes().startswith(b"%PDF-"))
            with self.assertRaises(ValueError):
                mirror_pdfs.download(self.base + "/fake.pdf", dest)        # PDF header missing
            with self.assertRaises(ValueError):
                mirror_pdfs.download(self.base + "/soft404.pdf", dest)     # HTML page
            with self.assertRaises(Exception):
                mirror_pdfs.download(self.base + "/restricted.pdf", dest)  # redirect to sign-on: refused


class DiffCatalogue(unittest.TestCase):
    def summary(self, old, new):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.json", Path(d) / "b.json"
            a.write_text(json.dumps(old))
            b.write_text(json.dumps(new))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                diff_catalogue.main(a, b)
            return out.getvalue()

    def e(self, id_, **kw):
        return {"id": id_, "designation": id_.upper(), "title": "T", "year": 2020, **kw}

    def test_sections(self):
        out = self.summary([self.e("a"), self.e("b"), self.e("c")],
                           [self.e("a", year=2025), self.e("c", status="withdrawn"), self.e("d")])
        self.assertIn("1 added, 1 removed, 2 changed", out)
        self.assertIn("### Added (1)", out)
        self.assertIn("### Removed (no longer active at the source) (1)", out)
        self.assertIn("year: 2020 → 2025", out)               # listed as a likely new edition
        self.assertIn("status: none → withdrawn", out)

    def test_mirror_only_changes_are_counted_not_listed(self):
        out = self.summary([self.e("a")], [self.e("a", mirror_url="https://github.com/x/y/releases/download/t/a.pdf")])
        self.assertIn("Mirror link added, changed or removed on 1 more", out)
        self.assertNotIn("### Other changes", out)

    def test_no_changes(self):
        self.assertIn("No changes.", self.summary([self.e("a")], [self.e("a")]))


if __name__ == "__main__":
    unittest.main()

// Tests for scripts/validate.mjs: node --test tests/validate.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const VALIDATOR = new URL("../scripts/validate.mjs", import.meta.url).pathname;

const good = (over = {}) => ({
  id: "us-army-fm-3-0", title: "Operations", designation: "FM 3-0", country: "United States",
  branch: "Army", doctrine_level: "doctrine", topics: ["operations"], language: "en", year: 2022,
  distribution_statement: "A", status: "current", source_url: "https://example.org/fm-3-0",
  pdf_url: null, local_pdf: null, ...over,
});

function validate(entries, files = {}) {
  const dir = mkdtempSync(join(tmpdir(), "nightstand-"));
  for (const [path, body] of Object.entries(files)) {
    mkdirSync(join(dir, path, ".."), { recursive: true });
    writeFileSync(join(dir, path), body);
  }
  writeFileSync(join(dir, "catalogue.json"), JSON.stringify(entries));
  const r = spawnSync(process.execPath, [VALIDATOR, join(dir, "catalogue.json")], { encoding: "utf8" });
  return { code: r.status, out: r.stdout + r.stderr };
}
const fails = (entries, message, files) => {
  const r = validate(entries, files);
  assert.equal(r.code, 1, r.out);
  assert.match(r.out, message);
};

test("a correct entry passes", () => assert.equal(validate([good()]).code, 0));

test("the real catalogue passes", () => {
  const r = spawnSync(process.execPath, [VALIDATOR], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stdout + r.stderr);
});

test("local PDFs only for Distribution A or public domain, inside pdfs/", () => {
  const files = { "pdfs/x.pdf": "%PDF" };
  assert.equal(validate([good({ local_pdf: "pdfs/x.pdf" })], files).code, 0);
  fails([good({ local_pdf: "pdfs/x.pdf", distribution_statement: "C" })], /local_pdf is only allowed/, files);
  fails([good({ local_pdf: "../x.pdf" })], /inside pdfs\//);
  fails([good({ local_pdf: "pdfs/missing.pdf" })], /not found/);
});

test("no login-only Army PDFs", () => {
  fails([good({ distribution_statement: "C", pdf_url: "https://armypubs.army.mil/epubs/DR_pubs/DR_c/x.pdf" })],
    /need an Army login/);
});

test("classified entries can't carry copies or a local PDF", () => {
  fails([good({ classification: "SECRET", copies: [{ url: "https://archive.org/x", year: null }] })],
    /classified entries may not list copies/);
  fails([good({ classification: "SECRET", local_pdf: "pdfs/x.pdf" })], /classified entries may not have a local_pdf/,
    { "pdfs/x.pdf": "%PDF" });
});

test("one publication, one entry", () => {
  fails([good(), good({ id: "dup" })], /designation "FM 3-0" is also on/);
  fails([good(), good({ id: "other", designation: "MCWP 1", also_published_as: ["FM 3-0"] })], /is also on/);
  // Numberless publications shelved under a publisher may repeat.
  assert.equal(validate([good({ designation: "CALL" }), good({ id: "b", designation: "CALL" })]).code, 0);
});

test("field rules", () => {
  fails([good({ id: "Not Kebab" })], /lowercase-kebab-case/);
  fails([good(), good()], /duplicate id/);
  fails([good({ topics: [] })], /topics must be a non-empty array/);
  fails([good({ topics: ["a", "a"] })], /topics must not repeat/);
  fails([good({ year: 1700 })], /year must be/);
  fails([good({ distribution_statement: "Z" })], /distribution_statement must be one of/);
  fails([good({ source_url: "ftp://x" })], /source_url must be an http/);
  fails([good({ pdf_url: "https://x y" })], /pdf_url must be/);
  fails([good({ copies: [{ url: "https://x" }] })], /copies must be/);
  fails([good({ language: "English" })], /ISO 639/);
});

test("topics come from scripts/topics.json", () => {
  fails([good({ topics: ["infnatry"] })], /isn't in scripts\/topics.json/);
});

test("superseded_by only on entries that aren't current", () => {
  assert.equal(validate([good({ status: "superseded", superseded_by: "FM 3-0.1" })]).code, 0);
  fails([good({ superseded_by: "FM 3-0.1" })], /only for superseded or withdrawn/);
});

test("mirror copies only for open documents, only on GitHub releases", () => {
  const mirror = "https://github.com/o/r/releases/download/army-pdfs/x.pdf";
  const pdf = "https://armypubs.army.mil/epubs/DR_pubs/DR_a/x.pdf";
  assert.equal(validate([good({ pdf_url: pdf, mirror_url: mirror })]).code, 0);
  fails([good({ distribution_statement: "C", mirror_url: mirror })], /mirror_url is only allowed/);
  fails([good({ pdf_url: pdf, mirror_url: "https://example.org/x.pdf" })], /GitHub release download URL/);
  fails([good({ mirror_url: mirror })], /needs the pdf_url/);
});

test("placeholders and unknown fields are warnings, not errors", () => {
  const r = validate([good({ source_url: "TO FILL IN", distribution_statement: "unknown", distrib: "A" })]);
  assert.equal(r.code, 0, r.out);
  assert.match(r.out, /source_url is TO FILL IN/);
  assert.match(r.out, /unknown field "distrib"/);
});

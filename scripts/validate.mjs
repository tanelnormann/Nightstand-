#!/usr/bin/env node
// Validates catalogue.json. Run: node scripts/validate.mjs [path/to/catalogue.json]
// Exits non-zero on errors; prints warnings for TO FILL IN placeholders.

import { readFileSync, existsSync } from "node:fs";
import { dirname, resolve, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const file = resolve(process.argv[2] ?? resolve(root, "catalogue.json"));
const siteRoot = dirname(file);

// Only these may carry a local_pdf (i.e. be re-hosted on this site).
const REHOSTABLE = new Set(["A", "public-domain"]);
const DISTRIBUTION = new Set(["A", "B", "C", "D", "E", "F", "public-domain", "public-release", "restricted", "unknown"]);
const STATUS = new Set(["current", "superseded", "withdrawn"]);
const CLASSIFIED = new Set(["CONFIDENTIAL", "SECRET", "TOP SECRET", "CLASSIFIED"]);
const PLACEHOLDER = "TO FILL IN";
// The allowed topics. Add a new one to scripts/topics.json deliberately, not by typing it here.
const TOPICS = new Set(JSON.parse(readFileSync(resolve(root, "scripts", "topics.json"), "utf8")));
const FIELDS = new Set(["id", "title", "designation", "country", "branch", "doctrine_level", "topics", "language",
  "year", "distribution_statement", "status", "source_url", "pdf_url", "local_pdf", "also_published_as",
  "classification", "copies", "superseded_by", "mirror_url"]);
const isUrl = (v) => typeof v === "string" && /^https?:\/\/\S+$/.test(v);

const errors = [];
const warnings = [];

let data;
try {
  data = JSON.parse(readFileSync(file, "utf8"));
} catch (e) {
  console.error(`✗ cannot read/parse ${file}: ${e.message}`);
  process.exit(1);
}

if (!Array.isArray(data)) {
  console.error("✗ catalogue.json must be a JSON array of entries");
  process.exit(1);
}

const ids = new Set();
const designations = new Map(); // designation or alias -> id of the entry that carries it
const isStr = (v) => typeof v === "string" && v.trim() !== "";

data.forEach((m, i) => {
  const at = `entry #${i}${m && m.id ? ` (${m.id})` : ""}`;
  const err = (msg) => errors.push(`${at}: ${msg}`);
  const warn = (msg) => warnings.push(`${at}: ${msg}`);

  if (typeof m !== "object" || m === null || Array.isArray(m)) return err("must be an object");
  for (const k of Object.keys(m)) if (!FIELDS.has(k)) warn(`unknown field "${k}" (typo?)`);

  // id
  if (!isStr(m.id)) err("id is required");
  else if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(m.id)) err(`id "${m.id}" must be lowercase-kebab-case`);
  else if (ids.has(m.id)) err(`duplicate id "${m.id}"`);
  else ids.add(m.id);

  // required strings
  for (const k of ["title", "designation", "country", "branch", "doctrine_level", "language"]) {
    if (!isStr(m[k])) err(`${k} must be a non-empty string`);
    else if (m[k] === PLACEHOLDER) warn(`${k} is ${PLACEHOLDER}`);
  }

  if (isStr(m.language) && m.language !== PLACEHOLDER && !/^[a-z]{2,3}(-[A-Za-z0-9]+)*$/.test(m.language)) {
    err(`language "${m.language}" should be an ISO 639 code like "en" or "et"`);
  }

  // topics
  if (!Array.isArray(m.topics) || m.topics.length === 0) err("topics must be a non-empty array");
  else if (!m.topics.every(isStr)) err("topics must contain only non-empty strings");
  else if (new Set(m.topics).size !== m.topics.length) err("topics must not repeat");
  else for (const t of m.topics) if (!TOPICS.has(t)) err(`topic "${t}" isn't in scripts/topics.json (typo, or add it there)`);

  // year
  if (m.year !== null && !(Number.isInteger(m.year) && m.year >= 1800 && m.year <= 2100)) {
    err("year must be an integer (1800–2100) or null");
  }

  // distribution
  if (!DISTRIBUTION.has(m.distribution_statement)) {
    err(`distribution_statement must be one of: ${[...DISTRIBUTION].join(", ")}`);
  } else if (m.distribution_statement === "unknown") {
    warn("distribution_statement is unknown");
  }

  // also_published_as (optional): the same publication's designation in other services
  if (m.also_published_as !== undefined && !(Array.isArray(m.also_published_as) && m.also_published_as.every(isStr))) {
    err("also_published_as must be an array of non-empty strings");
  }
  // One publication, one entry: a designation (or alias) may appear on one entry only. Numberless
  // publications shelved under a publisher ("DCDC Handbook", "CALL") are exempt.
  for (const d of [m.designation, ...(Array.isArray(m.also_published_as) ? m.also_published_as : [])]) {
    if (!isStr(d) || !/\d/.test(d)) continue;
    if (designations.has(d)) err(`designation "${d}" is also on ${designations.get(d)}: merge them or use also_published_as`);
    else designations.set(d, m.id);
  }

  // classification (optional): the record's security classification when it isn't UNCLASSIFIED.
  // Classified entries are title-only references and may never carry a local copy.
  if (m.classification !== undefined) {
    if (!isStr(m.classification)) err("classification must be a non-empty string");
    else if (CLASSIFIED.has(m.classification) && m.local_pdf) err("classified entries may not have a local_pdf");
  }

  // status (optional; absent means current)
  if (m.status !== undefined && !STATUS.has(m.status)) err(`status must be one of: ${[...STATUS].join(", ")}`);
  // superseded_by (optional): the designation of the publication that replaced this one, where a
  // source confirms it. Only for entries that are no longer current.
  if (m.superseded_by !== undefined) {
    if (!isStr(m.superseded_by)) err("superseded_by must be a designation string");
    else if ((m.status ?? "current") === "current") err("superseded_by is only for superseded or withdrawn entries");
  }

  // source_url
  if (m.source_url === PLACEHOLDER) warn(`source_url is ${PLACEHOLDER}`);
  else if (!isUrl(m.source_url)) err("source_url must be an http(s) URL");

  // pdf_url (optional): the publisher's own PDF, openly downloadable (no login).
  if (m.pdf_url !== undefined && m.pdf_url !== null && !isUrl(m.pdf_url)) {
    err("pdf_url must be an http(s) URL or null");
  }
  if (isStr(m.pdf_url) && /armypubs\.army\.mil/.test(m.pdf_url) && m.distribution_statement !== "A") {
    err("Army PDFs other than Distribution A need an Army login: set pdf_url to null");
  }
  // copies (optional): public copies on established archives, [{url, year}]. Never for classified entries.
  if (m.copies !== undefined) {
    const ok = Array.isArray(m.copies) && m.copies.every((c) =>
      c && isUrl(c.url) && (c.year === null || Number.isInteger(c.year)));
    if (!ok) err("copies must be an array of {url: http(s) URL, year: integer or null}");
    if (CLASSIFIED.has(m.classification)) err("classified entries may not list copies");
  }

  // mirror_url (optional): a copy of the official PDF in this project's GitHub release, for readers
  // who can't reach the publisher. Re-hosting, so the same rule as local_pdf applies.
  if (m.mirror_url !== undefined) {
    if (!isUrl(m.mirror_url) || !/^https:\/\/github\.com\/[^/]+\/[^/]+\/releases\/download\//.test(m.mirror_url)) {
      err("mirror_url must be a GitHub release download URL");
    } else if (!REHOSTABLE.has(m.distribution_statement)) {
      err(`mirror_url is only allowed for distribution ${[...REHOSTABLE].join(" / ")} (got "${m.distribution_statement}")`);
    } else if (!isUrl(m.pdf_url)) {
      err("mirror_url needs the pdf_url it copies");
    }
  }

  // local_pdf: the re-hosting rule
  if (m.local_pdf !== undefined && m.local_pdf !== null) {
    if (!isStr(m.local_pdf)) err("local_pdf must be a path string or null");
    else if (!REHOSTABLE.has(m.distribution_statement)) {
      err(`local_pdf is only allowed for distribution ${[...REHOSTABLE].join(" / ")} (got "${m.distribution_statement}")`);
    } else {
      const p = resolve(siteRoot, m.local_pdf);
      const rel = relative(siteRoot, p);
      if (!rel.startsWith(`pdfs${sep}`) || !rel.toLowerCase().endsWith(".pdf")) {
        err(`local_pdf must point to a .pdf inside pdfs/ (got "${m.local_pdf}")`);
      } else if (!existsSync(p)) {
        err(`local_pdf file not found: ${m.local_pdf}`);
      }
    }
  }
});

for (const w of warnings) console.warn(`! ${w}`);
for (const e of errors) console.error(`✗ ${e}`);
console.log(`\n${data.length} entries, ${errors.length} error(s), ${warnings.length} warning(s)`);
process.exit(errors.length ? 1 : 0);

import Fuse from "../vendor/fuse/fuse.min.mjs";

// Facets shown in the sidebar: [entry field, label]. Multi-valued fields are arrays.
const FACETS = [
  ["country", "Country"],
  ["branch", "Branch"],
  ["doctrine_level", "Level"],
  ["topics", "Topic"],
  ["status", "Status"],
  ["language", "Language"], // hidden while every entry has the same language
];
const FACET_PREVIEW = 8; // values shown per facet before "Show all"
const PAGE = 50; // results rendered per page

const OPEN = new Set(["A", "public-domain", "public-release"]);
const REHOSTABLE = new Set(["A", "public-domain"]);
const RESTRICTED = new Set(["B", "C", "D", "E", "F", "restricted"]);
const LEVEL_LABEL = { "tactics/techniques": "tactics and techniques" };
// Classified publications are title-only references, listed apart from the main results.
const CLASSIFIED = new Set(["CONFIDENTIAL", "SECRET", "TOP SECRET", "CLASSIFIED"]);
const FUSE_OPTIONS = {
  keys: [
    { name: "designation", weight: 3 },
    { name: "_designation_compact", weight: 3 },
    { name: "also_published_as", weight: 2 },
    { name: "title", weight: 2 },
    { name: "topics", weight: 1 },
    { name: "country", weight: 0.5 },
    { name: "_series", weight: 0.5 },
  ],
  useExtendedSearch: true,
  threshold: 0.3,
  ignoreLocation: true,
  minMatchCharLength: 2,
};

// What each designation prefix stands for. Unknown prefixes (e.g. Ukrainian VP) are shown as they are.
const SERIES = {
  ADP: "Army Doctrine Publication",
  ATP: "Army Techniques Publication",
  FM: "Field Manual",
  JP: "Joint Publication",
  MCDP: "Marine Corps Doctrinal Publication",
  MCWP: "Marine Corps Warfighting Publication",
  MCTP: "Marine Corps Tactical Publication",
  MCRP: "Marine Corps Reference Publication",
  NAVMC: "Navy and Marine Corps Directive",
  JDP: "Joint Doctrine Publication",
  JDN: "Joint Doctrine Note",
  AJP: "Allied Joint Publication",
  AFTTP: "Air Force Tactics, Techniques, and Procedures",
  AFMAN: "Air Force Manual",
  NTTP: "Navy Tactics, Techniques, and Procedures",
  NTRP: "Navy Tactical Reference Publication",
  CGTTP: "Coast Guard Tactics, Techniques, and Procedures",
  TC: "Training Circular",
  JSP: "Joint Service Publication",
  JCN: "Joint Concept Note",
  OE: "Ohutuseeskiri: Estonian Defence Forces safety regulation",
  // Publications without a series number are shelved under their publisher.
  DCDC: "Development, Concepts and Doctrine Centre",
  CALL: "Center for Army Lessons Learned",
  USAWC: "US Army War College",
  EKV: "Eesti Kaitsevägi (Estonian Defence Forces)",
  NBS: "Nacionālie bruņotie spēki (Latvian National Armed Forces)",
};
const prefixOf = (designation) => designation.match(/^[A-Za-z]+/)?.[0].toUpperCase() ?? "";
const seriesOf = (designation) => SERIES[prefixOf(designation)] ?? null;

// Everyday words -> the wording doctrine titles actually use.
const SYNONYMS = {
  drone: "unmanned", drones: "unmanned", uav: "unmanned", uavs: "unmanned", uas: "unmanned",
  "counter-drone": "counter-unmanned",
  coin: "counterinsurgency", ied: "explosive", ieds: "explosive", nbc: "cbrn",
  logistics: "sustainment", medic: "medical", tank: "armor", tanks: "armor", armour: "armor",
  defence: "defense", manoeuvre: "maneuver", uk: "kingdom",
  eod: "explosive ordnance", mdmp: "planning orders", // all words must match
  "t&r": "readiness",
};
// Words this short match as typed: fuzzily, "nato" would also find "nation" and "eod" "rod".
const EXACT_WORD = 4;

const $ = (sel) => document.querySelector(sel);
const compact = (s) => s.toLowerCase().replace(/[\s.\-\/_()]/g, "");
const strict = (s) => s.toLowerCase().replace(/\s+/g, "");
const isHttp = (u) => typeof u === "string" && /^https?:\/\//.test(u);
const plural = (n, word) => `${n.toLocaleString("en")} ${word}${n === 1 ? "" : "s"}`;
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const languageName = new Intl.DisplayNames(["en"], { type: "language" });
const label = (field, v) => {
  if (field === "doctrine_level") return LEVEL_LABEL[v] ?? v;
  if (field === "status") return cap(v);
  if (field === "language") { try { return languageName.of(v); } catch { return v; } }
  return v;
};
const valuesOf = (entry, field) => {
  const v = field === "status" ? entry.status ?? "current" : entry[field];
  return Array.isArray(v) ? v : v == null || v === "" ? [] : [v];
};
const markOf = (dist) => (OPEN.has(dist) ? "open" : RESTRICTED.has(dist) ? "restricted" : "unknown");
const byNumber = (a, b) => a.designation.localeCompare(b.designation, "en", { numeric: true });

const state = {
  q: "",
  sort: "relevance",
  shown: PAGE,
  selected: Object.fromEntries(FACETS.map(([f]) => [f, new Set()])),
  from: null, // year range; entries without a year are left out while one is set
  to: null,
  savedOnly: false,
  openOnly: true, // only publications you can open; off with ?all=1
  id: null, // a single entry, from a link to it
};

// The reading list: entry ids, kept in this browser only.
const SAVED_KEY = "nightstand:saved";
const saved = new Set((() => {
  try {
    const v = JSON.parse(localStorage.getItem(SAVED_KEY) ?? "[]");
    return Array.isArray(v) ? v.filter((x) => typeof x === "string") : [];
  } catch { return []; }
})());
function storeSaved() {
  try { localStorage.setItem(SAVED_KEY, JSON.stringify([...saved])); } catch { /* private mode: keep it for this visit */ }
}
const yearParam = (v) => (/^\d{4}$/.test(v ?? "") ? Number(v) : null);
const expanded = new Set(); // facets the user expanded past FACET_PREVIEW

let entries = []; // main catalogue
let classified = []; // classified, title-only references
let fuse;
let fuseClassified;
let lastResults = []; // what the CSV export downloads

// ---------- URL state (shareable searches) ----------
function readUrl() {
  const p = new URLSearchParams(location.search);
  state.q = p.get("q") ?? "";
  state.sort = ["relevance", "number", "newest", "oldest"].includes(p.get("sort")) ? p.get("sort") : "relevance";
  for (const [f] of FACETS) state.selected[f] = new Set(p.getAll(f));
  state.from = yearParam(p.get("from"));
  state.to = yearParam(p.get("to"));
  state.savedOnly = p.get("saved") === "1";
  state.openOnly = p.get("all") !== "1";
  state.id = p.get("id");
}
function writeUrl() {
  const p = new URLSearchParams();
  if (state.q) p.set("q", state.q);
  if (state.sort !== "relevance") p.set("sort", state.sort);
  for (const [f] of FACETS) for (const v of state.selected[f]) p.append(f, v);
  if (state.from != null) p.set("from", state.from);
  if (state.to != null) p.set("to", state.to);
  if (state.savedOnly) p.set("saved", "1");
  if (!state.openOnly) p.set("all", "1");
  if (state.id) p.set("id", state.id);
  const qs = p.toString();
  history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
}

// ---------- search ----------
// Returns { items, exact }: exact is true when the query was read as a designation or a series,
// so the caller knows the result isn't a fuzzy guess.
function searchHits(list = entries, index = fuse) {
  const q = state.q.trim();
  if (!q) return { items: [...list].sort(byNumber), exact: false };

  // Designation-like queries match the number exactly:
  //   with letters ("atp 3-21.8", "fm30", "JDN 1/23", "mcrp 3-31.3") by prefix,
  //   numbers only ("3-21.8") anywhere in the designation.
  // Punctuation is compared first ("3-21.8" must not match "3-2.18"); a punctuation-free match
  // is only the fallback, so "fm30" still finds FM 3-0.
  const cq = compact(q);
  if (/\d/.test(cq) && /^[a-z]{0,8}\d[\d.a-z]*$/.test(cq)) {
    const lettered = /^[a-z]/.test(cq);
    for (const [form, query] of [["_strict", strict(q)], ["_codes", cq]]) {
      const hit = (code) => (lettered ? code.startsWith(query) : code.replace(/^[a-z]+/, "").startsWith(query));
      const items = list
        .filter((e) => e[form].some(hit))
        .sort((a, b) => a._designation_compact.length - b._designation_compact.length || byNumber(a, b));
      if (items.length) return { items, exact: true };
    }
  }

  // A series name alone ("mcdp", "jdp", "call") lists that series in number order, the series'
  // own publications before ones it co-publishes.
  const prefix = q.toUpperCase();
  if (SERIES[prefix]) {
    const own = (e) => (e._prefixes[0] === prefix ? 0 : 1);
    const items = list.filter((e) => e._prefixes.includes(prefix)).sort((a, b) => own(a) - own(b) || byNumber(a, b));
    if (items.length) return { items, exact: true };
  }

  // Otherwise every word must match somewhere, in any order: short words as typed, longer ones
  // fuzzily. Characters with special meaning in Fuse's extended syntax are stripped.
  const words = q
    .toLowerCase()
    .replace(/["'^!=$|]/g, " ")
    .split(/\s+/)
    .filter(Boolean)
    .flatMap((w) => (SYNONYMS[w] ?? w).split(" "))
    .map((w) => (w.length <= EXACT_WORD ? `'${w}` : w));
  if (!words.length) return { items: [], exact: false };
  return { items: index.search(words.join(" ")).map((r) => r.item), exact: false };
}

function sorted(list) {
  const year = (e) => e.year ?? -Infinity;
  if (state.sort === "number") return [...list].sort(byNumber);
  if (state.sort === "newest") return [...list].sort((a, b) => year(b) - year(a) || byNumber(a, b));
  if (state.sort === "oldest") {
    return [...list].sort((a, b) => (a.year ?? Infinity) - (b.year ?? Infinity) || byNumber(a, b));
  }
  return list; // relevance: search order (number order when there's no query)
}

// Something anyone can open: a public copy, the publisher's PDF, a PDF on this site, or a public
// publisher page (an MCPEL or GOV.UK page links the PDF; an article is the publication). An Army
// record page doesn't count: it has a PDF only when pdf_url is set.
const OPEN_DISTRIBUTION = new Set(["A", "public-release", "public-domain"]);
function openable(m) {
  if (CLASSIFIED.has(m.classification)) return false;
  if ((m.copies ?? []).some((c) => isHttp(c.url))) return true; // a public copy, even of a restricted edition
  if (gated(m)) return false;
  return isHttp(m.pdf_url) || localPdf(m) != null
    || (OPEN_DISTRIBUTION.has(m.distribution_statement) && isHttp(m.source_url)
        && !/armypubs\.army\.mil\/ProductMaps\//i.test(m.source_url));
}

// OR within a facet, AND across facets. `skip` lets facet counts ignore their own selection;
// `anyAccess` ignores the "Can open" toggle, to count what it hides.
function passes(entry, skip, anyAccess = false) {
  if (state.id && entry.id !== state.id) return false;
  if (state.openOnly && !anyAccess && !state.id && !openable(entry)) return false;
  if (state.savedOnly && !saved.has(entry.id)) return false;
  if (state.from != null || state.to != null) {
    if (entry.year == null || entry.year < (state.from ?? -Infinity) || entry.year > (state.to ?? Infinity)) return false;
  }
  for (const [f] of FACETS) {
    if (f === skip) continue;
    const sel = state.selected[f];
    if (sel.size && !valuesOf(entry, f).some((v) => sel.has(v))) return false;
  }
  return true;
}

// ---------- rendering ----------
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k === "dataset") Object.assign(node.dataset, v);
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) if (c != null && c !== false) node.append(c);
  return node;
}

function renderFacets(hits) {
  // Rebuilding the checkboxes would drop keyboard focus, so remember which one had it.
  const focused = document.activeElement?.closest?.("#facets [data-field]");
  const refocus = focused && { field: focused.dataset.field, value: focused.dataset.value };

  const root = $("#facets");
  root.replaceChildren();
  for (const [field, legend] of FACETS) {
    const all = new Map();
    for (const e of entries) for (const v of valuesOf(e, field)) all.set(v, 0);
    for (const e of hits) if (passes(e, field)) for (const v of valuesOf(e, field)) all.set(v, all.get(v) + 1);
    for (const v of state.selected[field]) if (!all.has(v)) all.set(v, 0); // keep stale URL selections visible
    if (all.size < 2 && !state.selected[field].size) continue; // a filter with one value filters nothing

    const values = [...all.entries()].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])));
    const shown = expanded.has(field)
      ? values
      : values.filter(([v], i) => i < FACET_PREVIEW || state.selected[field].has(v));
    const fs = el("fieldset", { class: "facet" }, el("legend", {}, legend));
    for (const [value, count] of shown) {
      const input = el("input", {
        type: "checkbox",
        dataset: { field, value },
        onchange: (ev) => {
          ev.target.checked ? state.selected[field].add(value) : state.selected[field].delete(value);
          state.shown = PAGE;
          update();
        },
      });
      input.checked = state.selected[field].has(value);
      fs.append(
        el("label", { class: count === 0 && !input.checked ? "empty" : "" },
          input,
          el("span", {}, label(field, value)),
          el("span", { class: "count" }, count.toLocaleString("en")))
      );
    }
    if (values.length > FACET_PREVIEW) {
      const open = expanded.has(field);
      fs.append(el("button", {
        type: "button", class: "text-button", "aria-expanded": String(open), dataset: { field, value: "__more" },
        onclick: () => { open ? expanded.delete(field) : expanded.add(field); renderFacets(hits); },
      }, open ? "Show fewer" : `Show all ${values.length}`));
    }
    root.append(fs);
  }

  if (refocus) {
    const sel = `#facets [data-field="${CSS.escape(refocus.field)}"][data-value="${CSS.escape(refocus.value)}"]`;
    root.querySelector(sel)?.focus();
  }
}

function marking(m) {
  const dist = m.distribution_statement;
  if (dist === "A") return "Distribution A";
  if (dist === "public-domain") return "Public domain";
  if (dist === "public-release") return "Public release";
  // Controlled unclassified (CUI, or FOUO before it) is worth saying: it's why there's no copy.
  const control = m.classification && !CLASSIFIED.has(m.classification) ? `, ${m.classification}` : "";
  if (dist === "restricted") return `Restricted${control}`;
  if (RESTRICTED.has(dist)) return `Distribution ${dist}, restricted${control}`;
  return "Distribution not confirmed";
}

function shelfmark(designation) {
  // "AJP-3.2 Edition B" -> "AJP-3.2", with the series name and edition set small underneath.
  const m = designation.match(/^(.*?)\s+(Edition\s+\S+)$/);
  const series = seriesOf(designation);
  const note = [series, m?.[2]].filter(Boolean).join(", ");
  return [m ? m[1] : designation, note && el("small", { class: "series" }, note)];
}

// "MCTP 3-34A" with its series name on hover.
function aliasList(aliases) {
  const out = [];
  aliases.forEach((a, i) => {
    if (i) out.push(", ");
    const series = seriesOf(a);
    out.push(series ? el("abbr", { title: `${series} ${a.replace(/^[A-Z]+\s*/, "")}` }, a) : a);
  });
  return out;
}

// "Replaced by FM 3-05.70": a search link when the replacement is in the catalogue, else plain text.
function replacedBy(designation) {
  const code = strict(designation);
  const listed = entries.some((e) => e._strict.includes(code));
  return el("span", { class: "replaced" }, "Replaced by ",
    listed ? el("a", { href: `?q=${encodeURIComponent(designation)}` }, designation) : designation);
}

function host(url) {
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return url; }
}

function renderEntry(m) {
  const meta = [
    m.branch !== "Joint" ? `${m.country} ${m.branch}` : ["NATO", "Ukraine"].includes(m.country) ? m.country : `${m.country} joint`,
    label("doctrine_level", m.doctrine_level),
    m.year ?? null,
  ].filter((x) => x != null).join(", ");

  const topics = el("ul", { class: "topics", "aria-label": "Topics" });
  for (const t of m.topics) {
    topics.append(el("li", {}, el("button", {
      type: "button",
      "aria-label": `Show only ${t}`,
      onclick: () => { state.selected.topics.add(t); state.shown = PAGE; update(); },
    }, t)));
  }

  const access = el("div", { class: "access" }, saveButton(m), el("span", { class: "marking" }, marking(m)));
  if (m.status && m.status !== "current") access.append(el("span", { class: "lifecycle" }, cap(m.status)));
  if (m.superseded_by) access.append(replacedBy(m.superseded_by));
  const pdf = pdfLink(m);
  if (pdf) access.append(pdf);
  if (isHttp(m.source_url) && m.source_url !== m.pdf_url) {
    access.append(el("a", {
      class: "source", href: m.source_url, target: "_blank", rel: "noopener noreferrer",
      "aria-label": `${m.designation} on ${host(m.source_url)} (opens in a new tab)`,
    }, host(m.source_url)));
  } else if (!isHttp(m.source_url)) {
    access.append(el("span", { class: "missing" }, "No source link yet"));
  }
  const copies = copyLinks(m);
  if (copies) access.append(copies);
  else if (!pdf && RESTRICTED.has(m.distribution_statement)) access.append(el("span", { class: "missing" }, "No public PDF"));
  // Re-hosted copies are only linked for public-release documents, whatever the data says.
  if (localPdf(m)) {
    access.append(el("a", { href: localPdf(m) }, "Download PDF"));
  }

  return el("li", { class: "entry", id: m.id, tabindex: "-1", dataset: { mark: markOf(m.distribution_statement) } },
    el("div", { class: "shelfmark" }, ...permalink(m, shelfmark(m.designation))),
    el("div", { class: "body" },
      el("h3", {}, m.title),
      el("p", { class: "meta" }, meta),
      m.also_published_as?.length && el("p", { class: "aliases" }, "Also published as ", ...aliasList(m.also_published_as)),
      topics),
    access);
}

// The number links to this entry alone (?id=...), a link worth copying or bookmarking.
function permalink(m, [number, note]) {
  return [el("a", {
    class: "permalink", href: `?id=${encodeURIComponent(m.id)}`, title: "Link to this publication",
    onclick: (ev) => {
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.button) return; // new tab: let the browser do it
      ev.preventDefault();
      showOnly(m.id);
    },
  }, number), note];
}

function showOnly(id) {
  clearState();
  state.id = id;
  history.pushState(null, "", `?id=${encodeURIComponent(id)}`); // Back returns to the search
  update();
  $("#results").focus();
  window.scrollTo({ top: 0 });
}

function saveButton(m) {
  const btn = el("button", { type: "button", class: "save", "aria-pressed": String(saved.has(m.id)) });
  const paint = () => {
    const on = saved.has(m.id);
    btn.setAttribute("aria-pressed", String(on));
    btn.textContent = on ? "★ Saved" : "☆ Save";
    btn.setAttribute("aria-label", `${on ? "Remove" : "Save"} ${m.designation} ${on ? "from" : "to"} your list`);
  };
  btn.addEventListener("click", () => {
    saved.has(m.id) ? saved.delete(m.id) : saved.add(m.id);
    storeSaved();
    paint(); // in place, so focus stays put; the saved view refreshes on its next update
    paintSavedCount();
  });
  paint();
  return btn;
}

function paintOpenToggle() {
  $("#open-toggle").setAttribute("aria-pressed", String(state.openOnly));
}
function paintSavedCount() {
  const n = entries.filter((e) => saved.has(e.id)).length;
  $("#saved-count").textContent = n.toLocaleString("en");
  $("#saved-toggle").setAttribute("aria-pressed", String(state.savedOnly));
}

// Facet selections plus the year range, saved view and single-entry link, for "N filters on".
const activeFilters = () => FACETS.reduce((n, [f]) => n + state.selected[f].size, 0)
  + (state.from != null || state.to != null ? 1 : 0) + (state.savedOnly ? 1 : 0) + (state.id ? 1 : 0);

function renderEmpty(classifiedMatches, hidden) {
  const box = $("#empty");
  if (hidden) {
    box.replaceChildren(
      el("p", {}, `Nothing you can open matches. ${plural(hidden, "matching publication")} ${hidden === 1 ? "needs" : "need"} a military login or ${hidden === 1 ? "is" : "are"} classified.`),
      el("button", { type: "button", class: "text-button", onclick: showAllAccess }, "Show them anyway"));
    return;
  }
  if (classifiedMatches) {
    box.replaceChildren(el("p", {}, "No unclassified publications match. The classified list below has the match."));
    return;
  }
  if (state.savedOnly && !entries.some((e) => saved.has(e.id))) {
    box.replaceChildren(
      el("p", {}, "Nothing saved yet."),
      el("p", {}, "Use “☆ Save” on any publication to keep it here. The list stays in this browser."));
    return;
  }
  const q = state.q.trim();
  const active = activeFilters();
  box.replaceChildren(
    el("p", {}, q ? `Nothing matches “${q}”${active ? " with these filters" : ""}.` : "Nothing matches these filters."),
    el("p", {}, q ? "Check the spelling, search for the number alone (for example 3-21.8), or use fewer words." : "Remove a filter to widen the results."),
    ...(active ? [el("button", { type: "button", class: "text-button", onclick: clearAll }, "Clear all filters")] : [])
  );
}

// The publisher's own PDF, linked only when anyone can open it. Restricted and classified files
// sit behind a military login (armypubs redirects them to Army single sign-on), so they never are,
// whatever the data says.
// A PDF kept on this site: only for publications anyone may re-host.
function localPdf(m) {
  return typeof m.local_pdf === "string" && /^pdfs\/[^:]+\.pdf$/i.test(m.local_pdf)
    && REHOSTABLE.has(m.distribution_statement) ? m.local_pdf : null;
}
function gated(m) {
  return RESTRICTED.has(m.distribution_statement) || CLASSIFIED.has(m.classification);
}
function pdfLink(m) {
  if (!isHttp(m.pdf_url) || gated(m)) return null;
  const same = m.pdf_url === m.source_url; // the source page is the PDF itself: one link, named by site
  return el("a", {
    class: "pdf", href: m.pdf_url, target: "_blank", rel: "noopener noreferrer",
    "aria-label": `${m.designation} PDF${same ? ` on ${host(m.pdf_url)}` : ""} (opens in a new tab)`,
  }, same ? `PDF on ${host(m.pdf_url)}` : "PDF");
}

// Unofficial copies on public archives, saying when the copy is a different edition.
function copyLinks(m) {
  const list = (m.copies ?? []).filter((c) => isHttp(c.url));
  if (!list.length || CLASSIFIED.has(m.classification)) return null;
  return el("div", { class: "copies" }, ...list.map((c) => {
    const edition = c.year == null ? "edition not checked" : c.year !== m.year ? `${c.year} edition` : null;
    return el("a", {
      href: c.url, target: "_blank", rel: "noopener noreferrer",
      "aria-label": `Unofficial copy of ${m.designation} on ${host(c.url)}${edition ? `, ${edition}` : ""} (opens in a new tab)`,
    }, `Copy on ${host(c.url)}`, edition ? el("span", {}, `, ${edition}`) : null);
  }));
}

function renderClassified(list) {
  const box = $("#classified");
  box.hidden = list.length === 0;
  if (!list.length) return;
  $("#classified-count").textContent = list.length.toLocaleString("en");
  $("#classified-list").replaceChildren(...list.map((m) =>
    el("li", {},
      el("span", { class: "c-number" }, m.designation),
      el("span", { class: "c-title" }, m.title),
      el("span", { class: "c-level", dataset: { level: m.classification.toLowerCase() } }, cap(m.classification.toLowerCase())),
      isHttp(m.source_url)
        ? el("a", { href: m.source_url, target: "_blank", rel: "noopener noreferrer",
            "aria-label": `Army record for ${m.designation} (opens in a new tab)` }, "Record")
        : el("span"))
  ));
}

function update() {
  writeUrl();
  const main = state.id ? { items: entries, exact: true } : searchHits();
  const secret = state.id || state.savedOnly ? { items: [], exact: false } : searchHits(classified, fuseClassified);
  // A number that matches exactly in the classified list shouldn't fall back to fuzzy matches here.
  const hits = secret.exact && !main.exact ? [] : main.items;
  const results = sorted(hits.filter((e) => passes(e)));
  lastResults = results;
  const classifiedMatched = secret.items.filter((e) => passes(e, null, true));
  const classifiedShown = state.openOnly ? [] : classifiedMatched;
  // What the "Can open" toggle hides from these results, classified titles included.
  const hidden = state.openOnly
    ? hits.filter((e) => !openable(e) && passes(e, null, true)).length + classifiedMatched.length : 0;
  renderFacets(hits);

  const page = results.slice(0, state.shown);
  $("#results").replaceChildren(...page.map(renderEntry));
  $("#empty").hidden = results.length > 0;
  if (!results.length) renderEmpty(classifiedShown.length, hidden);

  const more = $("#more");
  const left = results.length - page.length;
  more.hidden = left <= 0;
  more.textContent = `Show ${Math.min(left, PAGE)} more (${left.toLocaleString("en")} left)`;

  renderClassified(classifiedShown);

  const active = activeFilters();
  const q = state.q.trim();
  const status = $("#status");
  status.replaceChildren();
  if (state.id && results.length) {
    status.append(el("strong", {}, "One publication"), " from a direct link. ",
      el("button", { type: "button", class: "text-button", onclick: clearAll }, "Show all publications"));
  } else if (results.length) {
    status.append(
      el("strong", {}, plural(results.length, "publication")),
      q ? ` matching “${q}”` : "",
      active ? `, ${plural(active, "filter")} on` : "",
      results.length === pool() ? "" : ` (of ${pool().toLocaleString("en")})`
    );
    if (hidden) {
      status.append(" · ", el("button", {
        type: "button", class: "text-button", onclick: showAllAccess,
        title: "Restricted publications need a military login; classified ones are listed by title only",
      }, `${hidden.toLocaleString("en")} more you can't open`));
    }
  } else {
    status.textContent = "No matches";
  }
  $("#clear").hidden = active === 0 && !q;
  $("#sort").value = state.sort;
  $("#year-from").value = state.from ?? "";
  $("#year-to").value = state.to ?? "";
  $("#export").disabled = results.length === 0;
  paintSavedCount();
  paintOpenToggle();
}
// What the results are drawn from: everything, or only what can be opened.
const pool = () => (state.openOnly ? entries.filter(openable).length : entries.length);
function showAllAccess() {
  state.openOnly = false;
  state.shown = PAGE;
  update();
}

// ---------- CSV export of the current results ----------
const CSV_COLUMNS = [
  ["designation", "Designation"], ["title", "Title"], ["country", "Country"], ["branch", "Branch"],
  ["doctrine_level", "Level"], ["year", "Year"], ["distribution_statement", "Distribution"],
  ["classification", "Control marking"], ["status", "Status"], ["superseded_by", "Replaced by"],
  ["topics", "Topics"], ["also_published_as", "Also published as"], ["source_url", "Source"],
  ["pdf_url", "Official PDF"], ["copies", "Public copies"],
];
function csvCell(v) {
  let s = Array.isArray(v) ? v.map((x) => (typeof x === "object" ? x.url : x)).join("; ") : v == null ? "" : String(v);
  if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`; // a spreadsheet must not read a cell as a formula
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
function exportCsv() {
  const rows = [CSV_COLUMNS.map(([, h]) => h).join(",")];
  for (const e of lastResults) {
    rows.push(CSV_COLUMNS.map(([k]) => csvCell(k === "status" ? e.status ?? "current" : e[k])).join(","));
  }
  const url = URL.createObjectURL(new Blob(["\ufeff" + rows.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }));
  const a = el("a", { href: url, download: `nightstand-${new Date().toISOString().slice(0, 10)}.csv` });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function clearState() {
  state.q = "";
  $("#q").value = "";
  for (const [f] of FACETS) state.selected[f].clear();
  Object.assign(state, { from: null, to: null, savedOnly: false, id: null, shown: PAGE });
}
function clearAll() {
  clearState();
  update();
  $("#q").focus();
}

function describeHoldings() {
  const countries = [...new Set(entries.map((e) => e.country))];
  const order = ["United States", "United Kingdom", "NATO", "Estonia", "Latvia", "Ukraine"];
  countries.sort((a, b) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99));
  const named = countries.map((c) => (c.startsWith("United ") ? `the ${c}` : c));
  const list = named.length > 1 ? `${named.slice(0, -1).join(", ")} and ${named.at(-1)}` : named[0];
  $("#holdings").textContent =
    `${plural(entries.length, "publication")} from ${list}, linked to official sources.` +
    (classified.length ? ` Titles of ${classified.length} classified publications from the Army's public index are listed separately.` : "");
}

// ---------- boot ----------
async function init() {
  readUrl();
  try {
    const res = await fetch("catalogue.json", { cache: "no-cache" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    entries = await res.json();
  } catch (err) {
    $("#status").textContent =
      `The catalogue didn't load (${err.message}). If you opened index.html from disk, serve the folder over HTTP instead; see the README.`;
    return;
  }

  classified = entries.filter((e) => CLASSIFIED.has(e.classification));
  entries = entries.filter((e) => !CLASSIFIED.has(e.classification));
  for (const e of [...entries, ...classified]) {
    e._designation_compact = compact(e.designation);
    const all = [e.designation, ...(e.also_published_as ?? [])];
    e._prefixes = all.map(prefixOf);
    e._series = all.map(seriesOf).filter(Boolean);
    e._codes = all.map(compact);
    e._strict = all.map(strict);
  }
  fuse = new Fuse(entries, FUSE_OPTIONS);
  fuseClassified = new Fuse(classified, FUSE_OPTIONS);
  describeHoldings();

  const q = $("#q");
  q.value = state.q;
  let t;
  const search = () => { clearTimeout(t); state.q = q.value; state.id = null; state.shown = PAGE; update(); };
  q.addEventListener("input", () => { clearTimeout(t); t = setTimeout(search, 120); });
  q.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && q.value) { q.value = ""; search(); }
    // Enter runs the search now (not after the typing pause) and moves to the results.
    if (ev.key === "Enter") { ev.preventDefault(); search(); $("#results").focus(); }
  });
  $("form.search").addEventListener("submit", (ev) => ev.preventDefault());
  // "/" jumps to the search box from anywhere that isn't a text field.
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "/" || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    if (ev.target.closest("input, select, textarea, [contenteditable]")) return;
    ev.preventDefault();
    q.focus();
    q.select();
  });

  $("#sort").addEventListener("change", (ev) => { state.sort = ev.target.value; state.shown = PAGE; update(); });
  $("#clear").addEventListener("click", clearAll);
  $("#more").addEventListener("click", () => {
    const first = state.shown;
    state.shown += PAGE;
    update();
    $("#results").children[first]?.focus();
  });

  // Year range: applied when a field is left or Enter is pressed, not on every keystroke.
  const years = [$("#year-from"), $("#year-to")];
  const bounds = entries.map((e) => e.year).filter((y) => y != null);
  for (const input of years) {
    input.min = Math.min(...bounds);
    input.max = Math.max(...bounds);
    input.addEventListener("change", () => {
      state.from = yearParam(years[0].value);
      state.to = yearParam(years[1].value);
      if (state.from != null && state.to != null && state.from > state.to) [state.from, state.to] = [state.to, state.from];
      state.shown = PAGE;
      update();
    });
  }
  $("#years-hint").textContent = `${Math.min(...bounds)} to ${Math.max(...bounds)}. Publications without a year are left out while a range is set.`;

  $("#saved-toggle").addEventListener("click", () => {
    state.savedOnly = !state.savedOnly;
    state.id = null;
    state.shown = PAGE;
    update();
  });
  $("#open-toggle").addEventListener("click", () => {
    state.openOnly = !state.openOnly;
    state.shown = PAGE;
    update();
  });
  $("#export").addEventListener("click", exportCsv);
  window.addEventListener("popstate", () => { readUrl(); q.value = state.q; update(); });

  const toggle = $("#toggle-filters");
  toggle.addEventListener("click", () => {
    const open = $("#filters").classList.toggle("open");
    toggle.setAttribute("aria-expanded", String(open));
    if (open) $("#filters").scrollIntoView({ block: "start" });
  });

  update();
}

init();

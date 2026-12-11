import Fuse from "../vendor/fuse/fuse.basic.min.mjs";

// Facets shown in the sidebar: [entry field, label]. Multi-valued fields are arrays.
const FACETS = [
  ["country", "Country"],
  ["branch", "Branch"],
  ["topics", "Topic"],
  ["language", "Language"],
];
const FACET_PREVIEW = 8; // values shown per facet before "Show all"
const expanded = new Set(); // facets the user expanded
const REHOSTABLE = new Set(["A", "public-domain"]);
const RESTRICTED = new Set(["B", "C", "D", "E", "F", "restricted"]);

const $ = (sel) => document.querySelector(sel);
const langNames = (() => {
  try { return new Intl.DisplayNames(["en"], { type: "language" }); } catch { return null; }
})();
const langLabel = (code) => {
  try { return langNames?.of(code) ?? code; } catch { return code; }
};
const compact = (s) => s.toLowerCase().replace(/[\s.\-\/_]/g, "");
const isHttp = (u) => typeof u === "string" && /^https?:\/\//.test(u);
const valuesOf = (entry, field) => {
  const v = entry[field];
  return Array.isArray(v) ? v : v == null || v === "" ? [] : [v];
};

const state = {
  q: "",
  selected: Object.fromEntries(FACETS.map(([f]) => [f, new Set()])),
};

let entries = [];
let fuse;

// ---------- URL state (shareable searches) ----------
function readUrl() {
  const p = new URLSearchParams(location.search);
  state.q = p.get("q") ?? "";
  for (const [f] of FACETS) state.selected[f] = new Set(p.getAll(f));
}
function writeUrl() {
  const p = new URLSearchParams();
  if (state.q) p.set("q", state.q);
  for (const [f] of FACETS) for (const v of state.selected[f]) p.append(f, v);
  const qs = p.toString();
  history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
}

// ---------- filtering ----------
function searchHits() {
  const q = state.q.trim();
  if (!q) {
    return [...entries].sort(
      (a, b) =>
        a.country.localeCompare(b.country) ||
        a.designation.localeCompare(b.designation, undefined, { numeric: true })
    );
  }
  // Search the raw query and a compacted one ("fm30" finds "FM 3-0"), keep each entry's best score.
  const best = new Map();
  for (const r of [...fuse.search(q, { limit: 500 }), ...fuse.search(compact(q), { limit: 500 })]) {
    if (!best.has(r.item) || r.score < best.get(r.item)) best.set(r.item, r.score);
  }
  return [...best.entries()].sort((a, b) => a[1] - b[1]).map(([item]) => item);
}

// OR within a facet, AND across facets. `skip` lets facet counts ignore their own selection.
function passes(entry, skip) {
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
  const root = $("#facets");
  root.replaceChildren();
  for (const [field, label] of FACETS) {
    const all = new Map();
    for (const e of entries) for (const v of valuesOf(e, field)) all.set(v, 0);
    for (const e of hits) if (passes(e, field)) for (const v of valuesOf(e, field)) all.set(v, all.get(v) + 1);
    for (const v of state.selected[field]) if (!all.has(v)) all.set(v, 0); // keep stale URL selections visible

    const values = [...all.entries()].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])));
    const fs = el("fieldset", { class: "facet" }, el("legend", {}, label));
    // Selected values always stay visible, even when the facet is collapsed.
    const shown = expanded.has(field)
      ? values
      : values.filter(([v], i) => i < FACET_PREVIEW || state.selected[field].has(v));
    for (const [value, count] of shown) {
      const checked = state.selected[field].has(value);
      const input = el("input", {
        type: "checkbox",
        onchange: (ev) => {
          ev.target.checked ? state.selected[field].add(value) : state.selected[field].delete(value);
          update();
        },
      });
      input.checked = checked;
      fs.append(
        el(
          "label",
          { class: count === 0 && !checked ? "empty" : "" },
          input,
          el("span", {}, field === "language" ? langLabel(value) : value),
          el("span", { class: "count" }, String(count))
        )
      );
    }
    if (values.length > FACET_PREVIEW) {
      const open = expanded.has(field);
      fs.append(el("button", {
        type: "button", class: "link-button more", "aria-expanded": String(open),
        onclick: () => { open ? expanded.delete(field) : expanded.add(field); renderFacets(hits); },
      }, open ? "Show fewer" : `Show all ${values.length}`));
    }
    root.append(fs);
  }
}

function badge(dist) {
  if (REHOSTABLE.has(dist)) {
    return el("span", { class: "badge open" }, dist === "A" ? "Distribution A" : "Public domain");
  }
  if (RESTRICTED.has(dist)) {
    return el("span", { class: "badge restricted" }, dist === "restricted" ? "Restricted" : `Distribution ${dist}`);
  }
  return el("span", { class: "badge unknown" }, "Distribution unknown");
}

function renderResult(m) {
  const meta = el(
    "p",
    { class: "meta" },
    el("span", {}, m.country),
    el("span", {}, m.branch),
    el("span", {}, m.doctrine_level),
    m.year != null && el("span", {}, String(m.year)),
    el("span", {}, langLabel(m.language))
  );

  const tags = el("ul", { class: "tags", "aria-label": "Topics" });
  for (const t of m.topics) {
    tags.append(
      el("li", {}, el("button", {
        type: "button",
        title: `Filter by topic: ${t}`,
        onclick: () => { state.selected.topics.add(t); update(); },
      }, t))
    );
  }

  const actions = el("div", { class: "actions" }, badge(m.distribution_statement));
  if (isHttp(m.source_url)) {
    actions.append(el("a", { href: m.source_url, target: "_blank", rel: "noopener noreferrer" }, "Source ↗"));
  } else {
    actions.append(el("span", { class: "missing" }, "Source link not yet added"));
  }
  // Re-hosted copies are only ever linked for public-release documents, even if the data says otherwise.
  if (m.local_pdf && REHOSTABLE.has(m.distribution_statement)) {
    actions.append(el("a", { href: m.local_pdf }, "PDF"));
  }

  return el(
    "li",
    { class: "result", id: m.id },
    el("div", { class: "result-head" },
      el("span", { class: "designation" }, m.designation),
      el("h3", {}, m.title)
    ),
    meta,
    tags,
    actions
  );
}

function update() {
  writeUrl();
  const hits = searchHits();
  const results = hits.filter((e) => passes(e));
  renderFacets(hits);
  $("#results").replaceChildren(...results.map(renderResult));

  const active = FACETS.reduce((n, [f]) => n + state.selected[f].size, 0);
  $("#status").textContent =
    results.length === 0
      ? "No manuals match. Try a shorter search or clear some filters."
      : `${results.length} of ${entries.length} manual${entries.length === 1 ? "" : "s"}` +
        (state.q.trim() ? ` matching “${state.q.trim()}”` : "") +
        (active ? ` · ${active} filter${active === 1 ? "" : "s"} active` : "");
  $("#clear").hidden = active === 0 && !state.q;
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
      `Could not load catalogue.json (${err.message}). If you opened index.html directly from disk, serve the folder over HTTP instead — see README.`;
    return;
  }

  for (const e of entries) e._designation_compact = compact(e.designation);
  fuse = new Fuse(entries, {
    keys: [
      { name: "designation", weight: 3 },
      { name: "_designation_compact", weight: 3 },
      { name: "title", weight: 2 },
      { name: "topics", weight: 1 },
    ],
    includeScore: true,
    threshold: 0.35,
    ignoreLocation: true,
    minMatchCharLength: 2,
  });

  const q = $("#q");
  q.value = state.q;
  let t;
  q.addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(() => { state.q = q.value; update(); }, 120);
  });

  $("#clear").addEventListener("click", () => {
    state.q = "";
    q.value = "";
    for (const [f] of FACETS) state.selected[f].clear();
    update();
    q.focus();
  });

  const toggle = $("#toggle-filters");
  toggle.addEventListener("click", () => {
    const open = $("#filters").classList.toggle("open");
    toggle.setAttribute("aria-expanded", String(open));
  });

  update();
}

init();

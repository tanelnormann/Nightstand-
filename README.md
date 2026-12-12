# Military Manuals Catalogue

A searchable, filterable catalogue of military manuals and doctrine publications. It's a static site (plain HTML, CSS and JavaScript, with no build step or backend) and is hosted on GitHub Pages.

- **Search**:
  - Typing a publication number finds it exactly: `ATP 3-21.8`, `fm30`, or just `3-21.8`. Other-service numbers work too, e.g. `MCRP 3-31.3`.
  - A series name alone lists the series in number order: `mcdp`, `jdp`, `tc`, `call`.
  - Other searches match each word separately, in any order, powered by [Fuse.js](https://fusejs.io) (bundled in `vendor/`). Words of five letters or more tolerate typos; shorter ones (`nato`, `cbrn`, `uk`) match as typed, because fuzzy matching on them mostly finds noise.
  - Common words map to doctrine wording, e.g. "drone" finds "unmanned aircraft", "eod" finds "explosive ordnance".
  - Press `/` to jump to the search box and Escape to clear it.
- **Filters and sorting**: country, branch, level, topic, status and language (a filter only appears when it has more than one value); sort by number or year. Results load 50 at a time. Values within one filter are combined with OR; different filters are combined with AND. Counts update as you search.
- **Can open** (on by default): only publications you can actually open: an official PDF, a public publisher page (MCPEL, GOV.UK, articles) or a public archive copy. Restricted (Distribution B–F) and classified entries are hidden; the status line says how many and shows them on a click. Off is kept in the URL (`?all=1`).
- **Year range**: a From/To filter. Publications without a year are left out while a range is set.
- **Reading list**: "☆ Save" on any publication keeps it in your browser (`localStorage`, nothing is sent anywhere); **★ Saved** in the toolbar shows the list.
- **Links to one publication**: each publication's number links to it alone (`?id=us-army-atp-3-21-8`), for sharing or bookmarking. Back returns to the search.
- **CSV export**: downloads the current results, all of them, not just the page shown, with every field. Cells that a spreadsheet would read as a formula are escaped.
- **Shareable URLs**: the current search and filters are kept in the address bar, e.g. `?q=infantry&country=United+States&from=2020`.
- **Hosting rule**: a PDF is only hosted on this site if the document is Distribution A or public domain. Everything else links to its original source. Both `scripts/validate.mjs` and the UI enforce this.

## Run locally

Browsers block `fetch()` for pages opened from disk, so serve the folder over HTTP:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Adding a manual

Add the entry to `ENTRIES` in `scripts/importers/curated.py` and run it (`python3 scripts/importers/curated.py`). Editing `catalogue.json` directly works too, but then the entry exists nowhere else, and a rebuild from the importers loses it. An entry looks like this:

```json
{
  "id": "us-army-fm-3-0-2022",
  "title": "Operations",
  "designation": "FM 3-0",
  "country": "United States",
  "branch": "Army",
  "doctrine_level": "doctrine",
  "topics": ["operations", "large-scale combat"],
  "language": "en",
  "year": 2022,
  "distribution_statement": "A",
  "source_url": "https://…",
  "local_pdf": "pdfs/us-army-fm-3-0-2022.pdf"
}
```

| Field | Rules |
|---|---|
| `id` | Unique, lowercase-kebab-case. Suggested pattern: `country-branch-designation-year`. |
| `title`, `designation`, `country`, `branch` | Non-empty strings. Use the same spelling every time, or the filters will show duplicate values. |
| `doctrine_level` | Free text. Suggested values: `fundamental`, `doctrine`, `tactics/techniques`, `technical`, `training`. |
| `topics` | Non-empty array, each one from the list in `scripts/topics.json` (the validator rejects others). To add a topic, add it there first. |
| `language` | ISO 639 code (`en`, `et`, `de`, …). The language filter shows the language name. |
| `year` | Integer or `null`. |
| `distribution_statement` | One of `A` `B` `C` `D` `E` `F` `public-domain` `public-release` `restricted` `unknown`. Use `public-release` for documents officially published to the public that aren't public domain, e.g. Crown-copyright UK doctrine. |
| `also_published_as` | Optional list of the same publication's designations in other services, e.g. `["MCRP 3-31.3", "NTTP 3-01.42"]`. Searchable. |
| `classification` | Optional. The record's security classification when it isn't UNCLASSIFIED (`CUI`, `FOUO`, `CONFIDENTIAL`, `SECRET`, `TOP SECRET`, `CLASSIFIED`). Classified entries (CONFIDENTIAL and above) are title-only references: the site lists them apart from the main results, in small print, and they can never have a `local_pdf`. |
| `status` | Optional: `current` (the default), `superseded` or `withdrawn`. |
| `superseded_by` | Optional, only on superseded or withdrawn entries: the designation of the publication that replaced it, e.g. `"FM 3-05.70"`, where a source confirms it. The site shows "Replaced by …", linked when the replacement is in the catalogue. |
| `source_url` | An `http(s)` URL to the official source, or `"TO FILL IN"` (shown as a warning). |
| `pdf_url` | Optional. `null`, or an `http(s)` URL to the PDF **on the official publisher's site that anyone can open**. Army PDFs marked B–F or classified redirect to a military login, so they're left out (the validator rejects them). |
| `copies` | Optional list of unofficial copies on established public archives, `[{"url": "...", "year": 2017}]`. `year` is the copy's edition year (`null` if unchecked); the site flags copies of a different edition. Never on classified entries. |
| `local_pdf` | `null`, or a path to a `.pdf` inside `pdfs/`. **Only allowed when `distribution_statement` is `A` or `public-domain`.** |

Then check your changes:

```bash
node scripts/validate.mjs
```

Errors make it exit non-zero, and the deploy workflow refuses to publish until they're fixed. Besides the field rules above, it rejects a designation (or `also_published_as` number) that appears on two entries: one publication, one entry. Placeholder values (`TO FILL IN`), `unknown` distribution and unrecognised field names (likely typos) are reported as warnings only.

### On distribution statements

- A US **Distribution A** statement means "approved for public release; distribution is unlimited". B–F are limited. Don't host those, and only link to them if the link points to an official source.
- Non-US documents (NATO, UK, Estonia, …) use their own markings and licences. Crown-copyright UK doctrine, for example, is published under the Open Government Licence, which is not the same as public domain. Until you've checked what a document's marking allows, set it to `unknown` and link to the source.
- Restricted, CUI, FOUO and classified publications are listed only where the publisher itself lists them publicly (the Army's public index, for example).
- Restricted (B–F) publications may link a `copies` entry on an established public archive (FAS, Internet Archive). Not Scribd, not "free PDF" download sites, and never a copy of a classified document.

## Importers

Most entries come from official sources through scripts in `scripts/importers/` (Python 3, standard library only). Each script inserts or updates entries by `id` and never deletes entries it didn't create. Running them in the order below on an empty catalogue (`[]`) rebuilds `catalogue.json` exactly. The scripts identify themselves as `nightstand-catalogue-importer` and don't imitate a browser. Downloaded pages are cached in `.cache/` (or the folder in `$NIGHTSTAND_CACHE`); delete it to fetch fresh copies.

| Script | Source | What it imports |
|---|---|---|
| `armypubs.py` | [Army Publishing Directorate](https://armypubs.army.mil) | Every active ADP, FM, ATP and TC (training circular), with the distribution code and security classification from each publication's record. Classified publications are kept as title-only records, because the Army lists their titles in its public index. Distribution A entries link the official PDF; B–F and classified PDFs need a military login, so they get none. Add `--public-only` to keep only Distribution A. |
| `govuk.py` | [GOV.UK](https://www.gov.uk/government/collections/joint-doctrine-publication-jdp) content API | UK JDPs, JDNs and joint concept notes, the UK editions of NATO AJPs, the law of armed conflict manuals (JSP 383, JSP 381) and the doctrine centre's handbooks (wargaming, red teaming). |
| `copies.py` | FAS and the Internet Archive, checked by hand | Links to public copies for entries without an open official PDF. Run it last; the other importers keep existing `copies` when they update an entry. |
| `mcpel.py` | [Marine Corps Publications Electronic Library](https://www.marines.mil/News/Publications/MCPEL/), from a saved copy of its listing page | All current MCDP, MCWP, MCTP and MCRP, plus the NAVMC manuals units train and operate by: training and readiness (T&R) manuals, training management, the MOS manual, logistics handbooks and a few others (`NAVMC_SERIES` and `NAVMC_HANDBOOKS` in the script). NAVMC welfare, family, chapel, awards and other administrative publications are left out. marines.mil refuses automated requests, so save https://www.marines.mil/News/Publications/MCPEL/PageSize/5000/ in a browser ("Webpage, HTML only") and pass the file: `python3 scripts/importers/mcpel.py MCPEL.html`. The rows it uses are kept in `scripts/importers/data/mcpel.json`. Multi-service manuals the Army already lists get the Marine Corps number added to the Army entry instead. The listing has no dates, so most years are blank. |
| `mil_ee.py` | [Estonian Defence Forces](https://mil.ee/kaitsevagi/uldinfo/oigusaktid-ja-eeskirjad/) (Kaitsevägi), "Õigusaktid ja eeskirjad" | About 45 regulations in Estonian: training, marksmanship training, exercises, drill, uniform, internal service and discipline, fitness test, field hygiene, the Estonian–Russian soldier's dictionary, and the OE safety regulations (weapons and ranges, grenades, drones, demolition, vehicles, field skills). The list is `WANTED` in the script; forms, posters, annexes, unit statutes, pay rules and the aviation, parachuting and naval safety regulations are left out. Links are read from the pages each run, because a new revision gets a new URL. Titles are English, with the Estonian name in brackets; documents without an OE number are shelved as `EKV`. |
| `curated.py` | Web search, by hand | Ukrainian and Ukraine-related publications, a Latvian civil resistance handbook from mil.lv, including official US Army lessons from the war, plus JP 3-0 and the superseded FM 21-76. jcs.mil blocks automated requests and Ukrainian material has no single index, so these are maintained by hand. |

`scripts/refresh.sh` runs them all in the right order and then validates (the Army import takes about 10 minutes without a cache: one request per publication):

```bash
scripts/refresh.sh
```

If an Army series comes back with fewer than 80% of the publications the catalogue holds for it, or a GOV.UK collection resolves fewer than 80% of its documents, the import stops without writing anything: that's what a blocked or broken source page looks like. If the drop is real, run `python3 scripts/importers/armypubs.py --allow-shrink`.

**Left out on purpose**: aviation (flying, aircrew, aircraft maintenance, airfields, air traffic control), air power and air control, airborne and air assault, naval and maritime (maritime doctrine, the law of naval operations, boat crews, diving), space, and chaplain and religious support. Small drones, counter-drone, ground-based air defense, Marine amphibious manuals and satellite communications stay. The ids are listed in `scripts/excluded.json`: every importer skips them, and the validator rejects them. Remove an id there to bring an entry back. A new publication on one of these subjects (a new ATP 3-04.x, say) isn't recognised automatically: the weekly refresh adds it, and its id has to be added to the list. A Marine edition of an excluded multi-service manual needs its own id too, or `mcpel.py` adds it on its own.

Topics are assigned automatically from keywords in each title (`TOPIC_RULES` in `common.py`), so expect some misses. Correct them in the rules, or for a title that says nothing about its subject, in the importer's `TOPICS` table (`armypubs.py`, `mcpel.py`, `OVERRIDES` in `govuk.py`). Not by hand in the JSON, or a re-import will undo the fix.

### Known gaps

- **US Joint Publications (JPs)**: current JPs are distributed through JEL+, which requires a CAC (military ID card), and jcs.mil blocks automated access. Only one placeholder entry exists.
- **USMC**: every current MCDP, MCWP, MCTP and MCRP in the MCPEL listing (saved 2026-12-12) except those left out on purpose (above), and 43 of its 113 NAVMC publications (the military ones). Most have no year because the listing shows none, and NAVMC entries link to their MCPEL page rather than a PDF. Marine Corps orders (MCO) and bulletins aren't included.
- **Finland and Lithuania**: the Finnish Defence Forces publish several public handbooks (soldier's, leader's, instructor's), and Lithuania's defence ministry has English civil-preparedness guides, but both sites (and Finland's open archive, Doria) answer scripts with a Cloudflare bot check, so nothing from them is imported. Saving the Finnish "Ohjesäännöt ja oppaat" page in a browser would let an importer read it, the same way as MCPEL.
- **Latvia**: only the civil resistance handbook is included; little else is published openly.
- **Ukraine**: Ukrainian doctrine is published in Ukrainian, and some of it is classified. Only one official Ukrainian manual in English was found (VP 3-00(116)120). Official English publications *about* the war (NATO DEEP, US Army CALL and T2COM, the Army War College) are tagged `Russia-Ukraine war`.
- **UK years** are the year the current edition was posted on GOV.UK, taken from the page's change history. They can differ from the date printed on the document.

## Tests

```bash
python3 -m unittest discover -s tests       # importers, link checker, change summary (offline)
node --test tests/validate.test.mjs          # the validator, against broken sample catalogues
npm ci && npx playwright test                # the site in a browser (desktop and mobile)
```

The browser tests serve the folder with `python3 -m http.server` themselves. Their expected numbers come from `catalogue.json`, so adding publications doesn't break them. On GitHub they run for every pull request and every push, and a failure blocks the deploy. `package.json` exists only for the test runner; the site itself still has no build step or dependencies.

## Weekly refresh and link check

`.github/workflows/refresh.yml` runs every Monday at 04:17 UTC, and on demand from the **Actions** tab (**Weekly refresh → Run workflow**). It has two jobs:

- **refresh** re-runs `scripts/refresh.sh` against the live sources. If `catalogue.json` changed and validation passed, it commits the new catalogue straight to `main` and starts the deploy, which runs the tests first. The commit message lists what changed: added and removed publications, new years (usually a new edition), and other field changes (`scripts/diff_catalogue.py`); `git log catalogue.json` is the history of every refresh. If a source looks blocked or broken, the importers stop before writing anything, so nothing is committed. The Marine Corps data isn't refreshed, because marines.mil refuses automated requests: save the listing page again now and then (see `mcpel.py` above).
- **links** checks every source page, publisher PDF and public copy (`scripts/check_links.py`). It fails, and GitHub emails you, when a link is gone (404/410, or an HTML page where a PDF should be) or now redirects to a login. Answers that usually mean bot blocking or a passing outage (403, 5xx, timeouts) are listed in the run summary without failing it. marines.mil and jcs.mil are skipped.

## Deploying to GitHub Pages

1. Push this repository to GitHub.
2. In **Settings → Pages**, set **Source** to **GitHub Actions**.
3. Every push to `main` runs `.github/workflows/pages.yml`, which validates the catalogue and then deploys only the files the page loads (`index.html`, `catalogue.json`, `css/`, `js/`, `vendor/`, `pdfs/`). Pull requests are validated but not deployed.

## Project layout

```
index.html               page shell
css/style.css            styles
js/app.js                search, filters, rendering, URL state
catalogue.json           the data
pdfs/                    re-hosted PDFs (Distribution A / public domain only)
scripts/validate.mjs     data validator (Node 18+, no dependencies)
scripts/importers/       importers that build catalogue.json (Python 3, standard library only)
scripts/refresh.sh       runs every importer in order, then the validator
scripts/diff_catalogue.py  summarises changes between two catalogue versions
scripts/check_links.py   checks every link in the catalogue
tests/                   unit, validator and browser tests (see Tests)
vendor/fuse/             Fuse.js 7.5.0, full build (Apache-2.0)
vendor/fonts/            Archivo and Big Shoulders Stencil variable fonts, Latin subsets (SIL Open Font License)
.github/workflows/       validate, test and deploy (pages.yml); weekly refresh and link check (refresh.yml)
```

## Status of the data

Entries from the importers carry official source links and metadata. Two entries from the original seed, now kept in `curated.py`, are unverified: FM 21-76 (superseded in 2002) and JP 3-0. Their `source_url` is `TO FILL IN` until someone checks them.

## Possible next steps

- Full-text search inside the PDFs: extract the text at build time into a search index (e.g. Pagefind or a pre-built Fuse index).
- Import from a spreadsheet: a script that turns a CSV into `catalogue.json`, for bulk entry.

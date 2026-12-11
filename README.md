# Military Manuals Catalogue

A searchable, filterable catalogue of military manuals and doctrine publications. It's a static site (plain HTML, CSS and JavaScript, with no build step or backend) and is hosted on GitHub Pages.

- **Search**: fuzzy search over title, designation and topics, powered by [Fuse.js](https://fusejs.io) (bundled in `vendor/`). It tolerates typos, and `fm30` finds `FM 3-0`.
- **Filters**: country, branch, topic and language. Values within one filter are combined with OR; different filters are combined with AND. Counts update as you search.
- **Shareable URLs**: the current search and filters are kept in the address bar, e.g. `?q=infantry&country=United+States`.
- **Hosting rule**: a PDF is only hosted on this site if the document is Distribution A or public domain. Everything else links to its original source. Both `scripts/validate.mjs` and the UI enforce this.

## Run locally

Browsers block `fetch()` for pages opened from disk, so serve the folder over HTTP:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Adding a manual

Add an object to `catalogue.json`:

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
| `topics` | Non-empty array of lowercase strings. |
| `language` | ISO 639 code (`en`, `et`, `de`, …). The UI shows the language name. |
| `year` | Integer or `null`. |
| `distribution_statement` | One of `A` `B` `C` `D` `E` `F` `public-domain` `restricted` `unknown`. |
| `source_url` | An `http(s)` URL to the official source, or `"TO FILL IN"` (shown as a warning). |
| `local_pdf` | `null`, or a path to a `.pdf` inside `pdfs/`. **Only allowed when `distribution_statement` is `A` or `public-domain`.** |

Then check your changes:

```bash
node scripts/validate.mjs
```

Errors make it exit non-zero, and the deploy workflow refuses to publish until they're fixed. Placeholder values (`TO FILL IN`) and `unknown` distribution are reported as warnings only.

### On distribution statements

- A US **Distribution A** statement means "approved for public release; distribution is unlimited". B–F are limited. Don't host those, and only link to them if the link points to an official source.
- Non-US documents (NATO, UK, Estonia, …) use their own markings and licences. Crown-copyright UK doctrine, for example, is published under the Open Government Licence, which is not the same as public domain. Until you've checked what a document's marking allows, set it to `unknown` and link to the source.
- Never add classified, CUI or FOUO material to this catalogue, not even as metadata if the metadata itself is sensitive.

## Deploying to GitHub Pages

1. Push this repository to GitHub.
2. In **Settings → Pages**, set **Source** to **GitHub Actions**.
3. Every push to `main` runs `.github/workflows/pages.yml`, which validates the catalogue and then deploys. Pull requests are validated but not deployed.

## Project layout

```
index.html               page shell
css/style.css            styles (light and dark)
js/app.js                search, filters, rendering, URL state
catalogue.json           the data
pdfs/                    re-hosted PDFs (Distribution A / public domain only)
scripts/validate.mjs     data validator (Node 18+, no dependencies)
vendor/fuse/             Fuse.js 7.5.0 (Apache-2.0)
.github/workflows/       validate and deploy
```

## Status of the seed data

The 9 entries in `catalogue.json` are **examples entered from memory and not yet verified**. Before publishing, check each designation, year and distribution statement against the official source, and replace every `TO FILL IN` source URL.

## Possible next steps

- Full-text search inside the PDFs: extract the text at build time into a search index (e.g. Pagefind or a pre-built Fuse index).
- More filters (doctrine level, year range, superseded/current status).
- A `superseded_by` field to link old manuals to their replacements.
- Import from a spreadsheet: a script that turns a CSV into `catalogue.json`, for bulk entry.

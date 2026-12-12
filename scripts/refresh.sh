#!/usr/bin/env bash
# Rebuild catalogue.json from every importer, in the order they depend on, then validate.
# The weekly workflow runs this; so can you. Pages are cached in .cache/ (or $NIGHTSTAND_CACHE).
set -euo pipefail
cd "$(dirname "$0")/importers"
python3 armypubs.py "$@"
python3 govuk.py
python3 curated.py
python3 mcpel.py      # after armypubs.py: adds Marine Corps numbers to Army entries
python3 copies.py     # attaches public copies to whatever entries exist
python3 mirror.py     # last: links the GitHub copies of open Army PDFs (data/mirror.json)
cd ../..
node scripts/validate.mjs

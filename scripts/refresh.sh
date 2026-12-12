#!/usr/bin/env bash
# Rebuild catalogue.json from every importer, in the order they depend on, then validate.
# The weekly workflow runs this; so can you. Pages are cached in .cache/ (or $NIGHTSTAND_CACHE).
set -euo pipefail
cd "$(dirname "$0")/importers"
python3 armypubs.py "$@"
python3 govuk.py
python3 curated.py
python3 mil_ee.py     # Estonian Defence Forces regulations
python3 mcpel.py      # after armypubs.py: adds Marine Corps numbers to Army entries
python3 copies.py     # last: attaches public copies to whatever entries exist
cd ../..
node scripts/validate.mjs

#!/usr/bin/env python3
"""Add links to public copies of publications whose official PDF isn't openly available.

Run after the other importers. A copy is listed only if it is on an established public archive
(FAS Intelligence Resource Program, Internet Archive), is the same publication, and isn't
classified. `year` is the edition year of the copy when it could be read from the archive, so the
site can say when a copy is an older edition than the one catalogued.

How these were found: every entry without an open official PDF was searched for in the FAS Army
doctrine index (irp.fas.org/doddir/army/) and the Internet Archive's search API, matching the
designation exactly; web searches on a sample found nothing more on reputable archives (only
Scribd and spam download pages, which are not linked).
"""

import json
from common import CATALOGUE

CLASSIFIED = {"CONFIDENTIAL", "SECRET", "TOP SECRET", "CLASSIFIED"}

COPIES = {
    # Older editions on FAS, linked from its own index page.
    "us-army-atp-2-22-85": [{"url": "https://irp.fas.org/doddir/army/atp2-22-85.pdf", "year": 2016}],
    "us-army-atp-3-57-80": [{"url": "https://irp.fas.org/doddir/army/atp3-57-80.pdf", "year": 2013}],
    "us-army-atp-3-90-40": [{"url": "https://irp.fas.org/doddir/army/atp3-90-40.pdf", "year": 2017}],
    # Internet Archive. Item metadata dated 2012-09-11, the ALSA edition before the current one.
    "us-army-atp-3-50-3": [{"url": "https://archive.org/details/multi-service-tactics-techniques-and-procedures-for-survival-evasion-and-recovery-atp-3-50.3", "year": 2012}],
    # FM 21-76 was also issued as MCRP 3-02F. The edition of this upload wasn't checked.
    "us-army-fm-21-76-1992": [{"url": "https://archive.org/details/MCRP_3-02F_FM_21-76_Survival", "year": None}],
    # Marine Corps doctrinal publications that marines.mil doesn't let scripts read. Each has had
    # one edition only, so the copy is the catalogued edition.
    "usmc-mcdp-2": [{"url": "https://archive.org/details/intelligence-mcdp-2", "year": 1997}],
    "usmc-mcdp-7": [{"url": "https://archive.org/details/learning-mcdp-7", "year": 2020}],
    "usmc-mcdp-8": [{"url": "https://archive.org/details/information-mcdp-8", "year": 2022}],
}


def main():
    data = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in data}
    for id_, copies in COPIES.items():
        e = by_id.get(id_)
        if not e:
            print(f"skipped {id_}: not in the catalogue")
            continue
        if e.get("classification") in CLASSIFIED:
            print(f"skipped {id_}: classified")
            continue
        e["copies"] = copies
    CATALOGUE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"copies on {sum('copies' in e for e in data)} entries")


if __name__ == "__main__":
    main()

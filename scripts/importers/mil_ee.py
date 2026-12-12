#!/usr/bin/env python3
"""Import Estonian Defence Forces regulations from mil.ee (Kaitsevägi, "Õigusaktid ja eeskirjad").

The Defence Forces publish their service and training regulations, safety regulations (OE) and
field handbooks as PDFs on two pages. A new revision gets a new upload URL, so links are read
from the pages each time rather than kept by hand. Only the documents in WANTED are imported:
not forms, posters, annexes, unit statutes or pay rules, and not the aviation, parachuting,
helicopter or naval safety regulations (left out of the catalogue on purpose).

    python3 scripts/importers/mil_ee.py
"""

import html
import re
import sys
import unicodedata

from common import fetch, upsert

BASE = "https://mil.ee/kaitsevagi/uldinfo/oigusaktid-ja-eeskirjad/"
PAGES = ["kaitsevaeteenistuse-alused/", "ohutus-ja-tookeskkond/"]

# Link text on mil.ee -> (id suffix, designation, English title, level, topics).
# OE safety regulations are matched by number, the rest by their full name.
WANTED = {
    "Sõjaväelise väljaõppe eeskiri": ("valjaoppe-eeskiri", None, "Military Training Regulation", "training", ["training"]),
    "Laskeväljaõppe eeskiri": ("laskevaljaoppe-eeskiri", None, "Marksmanship Training Regulation", "training", ["weapons and marksmanship", "training"]),
    "Õppuste korraldamise eeskiri": ("oppuste-korraldamise-eeskiri", None, "Regulation on Planning and Conducting Exercises", "training", ["training"]),
    "Kaitseväe õpikogemuste eeskiri": ("opikogemuste-eeskiri", None, "Lessons Learned Regulation", "reference", ["planning and analysis"]),
    "Kaitseväe sisemäärustik": ("sisemaarustik", None, "Internal Service Regulations", "reference", ["personnel and support"]),
    "Kaitseväe distsiplinaarmäärustik": ("distsiplinaarmaarustik", None, "Disciplinary Regulations", "reference", ["personnel and support"]),
    "Kaitseväe rivieeskiri": ("rivieeskiri", None, "Drill Regulations", "reference", ["ceremonial and drill"]),
    "Kaitseväe vormikandmiseeskiri": ("vormikandmiseeskiri", None, "Uniform Regulations", "reference", ["ceremonial and drill"]),
    "Kaitseväe spordi eeskiri": ("spordi-eeskiri", None, "Sports Regulation", "training", ["physical fitness"]),
    "Kehaliste võimete kontrolltest": ("kehaliste-voimete-kontrolltest", None, "Physical Fitness Test", "training", ["physical fitness"]),
    "Kehaliste võimete kontrolltesti normatiivid": ("kvkt-normatiivid", None, "Physical Fitness Test Standards", "training", ["physical fitness"]),
    "Eesti-vene sõdurisõnastik": ("eesti-vene-sodurisonastik", None, "Estonian–Russian Soldier's Dictionary", "reference", ["regional guides", "threat and adversary"]),
    "Kaitseväe välihügieeni eeskiri": ("valihugieeni-eeskiri", None, "Field Hygiene Regulation", "reference", ["medical"]),
    "Kaitseväe keskkonnakäsiraamat": ("keskkonnakasiraamat", None, "Environmental Handbook", "reference", ["engineering"]),
    "Demineerimismeeskonna väljakutsumise kord": ("demineerimismeeskonna-kord", None, "Procedure for Calling Out an Explosive Ordnance Disposal Team", "reference", ["explosive ordnance"]),
    "Signaalsuitsu käsigranaat RDG-2 kasutusjuhend": ("rdg-2", None, "RDG-2 Signal Smoke Hand Grenade: Instructions for Use", "reference", ["weapons and marksmanship"]),
    "Kattsesuitsu- ja signaalsuitsu käsigranaat NST kasutusjuhend": ("nst", None, "NST Screening and Signal Smoke Hand Grenade: Instructions for Use", "reference", ["weapons and marksmanship"]),
    "Kattesuitsu käsigranaat L84A3 kasutusjuhend": ("l84a3", None, "L84A3 Screening Smoke Hand Grenade: Instructions for Use", "reference", ["weapons and marksmanship"]),
    "OE 1.1": ("oe-1-1", "OE 1.1", "General Safety Regulation for Military Training", "reference", ["training", "protection and military police"]),
    "OE 1.2": ("oe-1-2", "OE 1.2", "Preventing Hearing Damage", "reference", ["medical"]),
    "OE 1.3": ("oe-1-3", "OE 1.3", "Preventing Eye Injuries", "reference", ["medical"]),
    "OE 1.4": ("oe-1-4", "OE 1.4", "Safety Regulation for Class I and II Unmanned Aircraft", "reference", ["unmanned systems"]),
    "OE 2.1": ("oe-2-1", "OE 2.1", "Safety Regulation for Weapon Handling and Organising Firing Exercises", "reference", ["weapons and marksmanship"]),
    "OE 2.2": ("oe-2-2", "OE 2.2", "Safety Regulation for Anti-Tank Firing Exercises", "reference", ["weapons and marksmanship"]),
    "OE 2.3": ("oe-2-3", "OE 2.3", "Safety Regulation for Air Defence Weapon Firing Exercises", "reference", ["air defense", "weapons and marksmanship"]),
    "OE 2.4": ("oe-2-4", "OE 2.4", "Safety Regulation for Indirect Fire Weapon Firing Exercises", "reference", ["fires"]),
    "OE 2.5": ("oe-2-5", "OE 2.5", "Safety Regulation for the CV9035EE Infantry Fighting Vehicle Weapon Systems", "reference", ["armor", "weapons and marksmanship"]),
    "OE 2.6": ("oe-2-6", "OE 2.6", "Hand Grenade Safety Regulation", "reference", ["weapons and marksmanship"]),
    "OE 2.7": ("oe-2-7", "OE 2.7", "Safety Regulation for Handling Training Munitions and Aids", "reference", ["weapons and marksmanship", "training"]),
    "OE 2.8": ("oe-2-8", "OE 2.8", "Safety Regulation for 40 mm Grenade Launcher Firing Exercises", "reference", ["weapons and marksmanship"]),
    "OE 2.9": ("oe-2-9", "OE 2.9", "Safety Regulation for Firing Exercises with Aerial Attack and Loitering Munitions", "reference", ["unmanned systems", "weapons and marksmanship"]),
    "OE 5.1": ("oe-5-1", "OE 5.1", "Water Crossing Safety Regulation", "reference", ["engineering"]),
    "OE 5.3": ("oe-5-3", "OE 5.3", "Safety Regulation for Demolition and Demining Work", "reference", ["explosive ordnance", "engineering"]),
    "OE 5.4": ("oe-5-4", "OE 5.4", "Safety Regulation for CBRN Weapon Simulators", "reference", ["CBRN"]),
    "OE 8.1": ("oe-8-1", "OE 8.1", "General Safety Regulation for Tracked Vehicles", "reference", ["armor", "sustainment"]),
    "OE 8.2": ("oe-8-2", "OE 8.2", "Safety Regulation for Driving Wheeled Armoured Vehicles", "reference", ["sustainment"]),
    "OE 8.3": ("oe-8-3", "OE 8.3", "Safety Regulation for Land Vehicle Use", "reference", ["sustainment"]),
    "OE 8.4": ("oe-8-4", "OE 8.4", "Safety Regulation for Lifting Equipment", "reference", ["sustainment"]),
    "OE 8.5": ("oe-8-5", "OE 8.5", "Field Kitchen Safety Regulation", "reference", ["sustainment"]),
    "OE 9.1": ("oe-9-1", "OE 9.1", "Safety Regulation for Captivity and Interrogation Exercises", "reference", ["survival and personnel recovery", "training"]),
    "OE 9.2": ("oe-9-2", "OE 9.2", "Safety Regulation for Using Natural Water and Wild Plants, and Killing and Skinning Animals", "reference", ["survival and personnel recovery"]),
    "OE 9.3": ("oe-9-3", "OE 9.3", "Safety Regulation for Spirit Stoves and Mess Tins", "reference", ["survival and personnel recovery"]),
    "OE 10.1": ("oe-10-1", "OE 10.1", "Safety Regulation for Communications Equipment in Thunderstorms", "reference", ["communications and cyber"]),
    "OE 10.2": ("oe-10-2", "OE 10.2", "Safety Regulation for Portable Electrical Installations", "reference", ["engineering"]),
}
LINK = re.compile(r'<a class="edf-file-icon[^"]*" href="([^"]+\.pdf)"[^>]*>(.*?)<span', re.S | re.I)


def key_of(name):
    m = re.match(r"OE \d+\.\d+\b", name)
    return m.group(0) if m else name


def year_of(url):
    """The date in the file name (when the regulation was signed), else the upload year."""
    name = url.rsplit("/", 1)[-1]
    m = re.search(r"(20\d{2})(\d{2})(\d{2})_", name) or re.search(r"\d{2}\.\d{2}\.(20\d{2})", name)
    if m:
        return int(m.group(1))
    return int(re.search(r"/uploads/(20\d{2})/", url).group(1))


def main():
    found = {}
    for page in PAGES:
        body = fetch(BASE + page, f"mil-ee-{page.strip('/')}.html")
        for url, text in LINK.findall(body):
            # NFC: some names are typed with combining accents ("a" + "̈" rather than "ä").
            name = unicodedata.normalize("NFC", html.unescape(" ".join(re.sub(r"<[^>]+>", " ", text).split())))
            key = key_of(name)
            if key in WANTED and key not in found:
                found[key] = (name, html.unescape(url), BASE + page)
    missing = sorted(set(WANTED) - set(found))
    if len(found) < 0.8 * len(WANTED):
        sys.exit(f"mil.ee: only {len(found)} of {len(WANTED)} documents found; page changed or blocked, nothing written")
    if missing:
        print(f"mil.ee: not on the pages any more: {', '.join(missing)}", flush=True)
    entries = []
    for key, (name, url, page) in found.items():
        suffix, designation, english, level, topics = WANTED[key]
        estonian = re.sub(r"^OE \d+\.\d+\s*", "", name)
        entries.append({
            "id": f"ee-kv-{suffix}",
            # The Estonian name stays in the title, so either language finds it. Documents without
            # an OE number are shelved under the publisher, Eesti Kaitsevägi (EKV).
            "title": f"{english} ({estonian})",
            "designation": designation or "EKV",
            "country": "Estonia", "branch": "Joint", "doctrine_level": level,
            "topics": topics, "language": "et", "year": year_of(url),
            "distribution_statement": "public-release", "status": "current",
            "source_url": page, "pdf_url": url, "local_pdf": None,
        })
    print(f"mil.ee: {len(entries)} documents", flush=True)
    upsert(entries, owns=lambda e: e["id"].startswith("ee-kv-"))


if __name__ == "__main__":
    main()

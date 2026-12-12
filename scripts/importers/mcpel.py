#!/usr/bin/env python3
"""Import Marine Corps doctrine (MCDP, MCWP, MCTP, MCRP) and NAVMC manuals (training and
readiness manuals and military handbooks) from the Marine Corps Publications Electronic Library
(MCPEL).

marines.mil refuses automated requests, so this works from a copy of the full listing page saved
in a browser: https://www.marines.mil/News/Publications/MCPEL/PageSize/5000/ ("Webpage, HTML
only"). The doctrine and NAVMC rows are kept in data/mcpel.json, so re-running without a file
rebuilds the same entries.

    python3 scripts/importers/mcpel.py [path/to/saved-MCPEL.html]

Run after armypubs.py: multi-service manuals the Army already lists are recorded as another
designation of the Army entry (also_published_as) rather than as a second entry.

MCPEL describes itself as the list of publicly releasable Marine Corps publications (CUI items go to
TDM-PUBS instead), so everything here is recorded as Distribution A. The listing has no dates:
`year` comes from KNOWN where it was checked by hand, otherwise it is null.
"""

import html
import json
import re
import sys
from pathlib import Path

from common import load, save, title_case, topics_for, upsert

DATA = Path(__file__).parent / "data" / "mcpel.json"
LEVEL = {"MCDP": "fundamental", "MCWP": "doctrine", "MCTP": "tactics/techniques", "MCRP": "reference"}

# NAVMC is a mixed series. Only manuals a unit trains or operates by are imported, chosen by
# number: training and readiness (T&R) manuals (3500, 4790), training management (1553), the MOS
# manual (1200), logistics and supply handbooks (4000, 4400, 4700, 4855), operational stress
# control (5351), and a few handbooks named below. Left out: family, child and youth, welfare and
# community-services programmes, chapel bulletins, awards, uniforms, apprenticeships, retirement
# and tuition guides, and AI policy.
NAVMC_SERIES = ("1200", "1553", "3500", "4000", "4400", "4700", "4790", "4855", "5351")
NAVMC_HANDBOOKS = {
    "NAVMC 2563",  # The Armed Forces Officer
    "NAVMC 2550",  # Marksmanship check card
    "NAVMC 2664",  # Financial Guidebook for Commanders
    "NAVMC 2722",  # A Pocket Guide to Egypt
    "NAVMC 2727",  # NATO Pocket Guide
    "NAVMC 2933",  # Marine Corps Martial Arts Handbook
}
ROW = re.compile(
    r'<div class="litem">\s*<a href="([^"]+)"[^>]*></a>\s*<div class="list-type"><span>(.*?)</span></div>\s*'
    r'<div class="list-title">(.*?)</div>\s*<div class="cat"><span>(.*?)</span></div>\s*<div class="status">(.*?)</div>',
    re.S)

# Year and PDF checked by hand (MCPEL pages via web search, 2026-12-11/12).
KNOWN = {
    "MCDP 1": (1997, "https://www.marines.mil/Portals/1/Publications/MCDP%201%20Warfighting%20GN.pdf?ver=2019-01-31-110543-300"),
    "MCDP 1-0": (2011, "https://www.trngcmd.marines.mil/Portals/207/Docs/TBS/MCDP%201-0%20Marine%20Corps%20Operations.pdf"),
    "MCDP 1-1": (1997, None), "MCDP 1-2": (1997, "https://www.marines.mil/portals/1/Publications/MCDP%201-2.pdf"),
    "MCDP 1-3": (1997, "https://www.trngcmd.marines.mil/Portals/207/Docs/TBS/MCDP%201-3%20Tactics.pdf"),
    "MCDP 1-4": (2020, None), "MCDP 2": (1997, None), "MCDP 3": (1998, None), "MCDP 4": (2023, None),
    "MCDP 5": (1997, None),
    "MCDP 6": (1996, "https://www.marines.mil/portals/1/publications/mcdp%206%20command%20and%20control.pdf"),
    "MCDP 7": (2020, None), "MCDP 8": (2022, None),
    "MCRP 1-10.1": (2023, None), "MCRP 12-10A.1": (2025, None), "MCRP 12-10A.2": (2026, None),
    "MCRP 12-10B.1": (None, "https://www.marines.mil/Portals/1/Publications/MCRP%2012-10B.1%20GN.pdf?ver=2020-02-12-121429-267"),
    "MCRP 2-10A.1": (2022, None), "MCRP 2-10B.1": (2023, None), "MCRP 3-10A.2": (2024, None),
    "MCRP 3-10A.4": (2020, None), "MCRP 3-20F.2": (2015, None), "MCRP 3-32D.1": (2016, None),
    "MCRP 8-10B.2": (2012, None), "MCRP 8-10B.3": (2003, None),
    "MCTP 12-10A": (2024, None), "MCTP 13-10C": (2016, None), "MCTP 13-10D": (2007, None),
    "MCTP 2-10A": (2004, None), "MCTP 2-10B": (2016, None), "MCTP 3-01A": (2020, None), "MCTP 3-01B": (2019, None),
    "MCTP 3-01C": (2022, None), "MCTP 3-01D": (2019, None), "MCTP 3-03A": (2023, None), "MCTP 3-03C": (2015, None),
    "MCTP 3-10E": (2007, None), "MCTP 3-20A": (2012, None), "MCTP 3-20B": (2021, None), "MCTP 3-20C": (2021, None),
    "MCTP 3-20E": (2022, None), "MCTP 3-20G": (2007, None), "MCTP 3-30C": (2026, None), "MCTP 3-30E": (2011, None),
    "MCTP 3-32B": (2017, None), "MCTP 3-32F": (2024, None), "MCTP 3-40A": (2025, None), "MCTP 3-40B": (2025, None),
    "MCTP 3-40E": (2020, None), "MCTP 3-40H": (2019, None), "MCTP 6-10A": (2024, None),
    "MCWP 2-10": (2021, "https://www.marines.mil/Portals/1/Publications/MCWP%202-10.pdf"),
    "MCWP 3-01": (2025, None),
    "MCWP 3-10": (2008, "https://www.marines.mil/portals/1/Publications/MCWP%203-10.pdf?ver=2018-09-20-112713-937"),
    "MCWP 3-20": (2008, None), "MCWP 3-30": (2023, None), "MCWP 5-10": (2020, None), "MCWP 6-10": (2024, None),
    "MCWP 8-10": (2024, "https://www.marines.mil/Portals/1/Publications/MCWP%208-10%20(SECURED).pdf?ver=c4OjkntxdXoXZ9RvGMaIIA%3D%3D"),
}

# Multi-service manuals the Army catalogues under its own number: the MCPEL designation is added to
# that entry instead. Evidence: the Army entry already carries a Marine Corps co-designation, or both
# are titled "Multi-Service Tactics, Techniques, and Procedures for ..." with the same subject.
SAME_AS_ARMY = {
    "MCWP 3-02": "FM 3-24",            # Insurgencies and Countering Insurgencies
    "MCRP 3-34.3": "ATP 3-34.81",      # Engineer Reconnaissance (Army lists MCWP 3-17.4)
    "MCTP 3-40D": "ATP 3-34.40",       # General Engineering (Army lists MCTP 3-40D)
    "MCRP 3-40B.6": "ATP 4-10",        # Operational Contract Support (Army lists MCRP 4-11H)
    "MCRP 3-40A.6": "ATP 4-02.7",      # Health Service Support in a CBRN Environment (Army lists MCRP 4-11.1F)
    "MCRP 3-40A.2": "ATP 4-02.83",     # Treatment of Nuclear and Radiological Casualties (Army lists MCRP 4-11.1B)
    "MCTP 13-10L": "ATP 3-04.19",      # Shipboard Helicopter and Tiltrotor Aircraft Operations
    "MCRP 10-10E.7": "ATP 3-11.37",    # CBRN Reconnaissance and Surveillance
}
# Listing titles cut short with "..." whose full title is known (NAVMC titles checked against the
# MCPEL pages via web search, 2026-12-12).
FULL_TITLE = {
    "MCRP 3-10E.4": "Tactics, Techniques, and Procedures for the Field Artillery Manual Cannon Gunnery",
    "NAVMC 1553.1A": "Marine Corps Instructional Systems Design/Systems Approach to Training and Education Handbook",
    "NAVMC 3500.10D": "Military Police Investigations and Corrections Training and Readiness Manual",
    "NAVMC 3500.128A": "Marine Air Command and Control Systems Maintenance Training and Readiness Manual",
    "NAVMC 3500.115": "Expeditionary Airfield/Emergency Services Officer Training and Readiness Manual",
    "NAVMC 3500.73": "Tactical Air Command Center (TACC) Maintenance Training and Readiness (T&R) Manual",
    "NAVMC 4790.02": "RQ-7B Shadow Unmanned Aircraft Systems Maintenance Training and Readiness Manual",
    "NAVMC 4000.8": "U.S. Marine Corps Forces (MARFOR) Logistics for Deployed Forces Handbook",
    "NAVMC 2550": "Marksmanship Check Card",                                  # "Marskmanship"
    "NAVMC 3500.132": "Marine Corps Military Occupational Specialties Manual Program Guidance",  # "PROGRAMGUIDANCE"
    # Typos in the listing
    "MCWP 3-01": "Offensive and Defensive Tactics",              # "Offesive"
    "MCRP 2-10A.6": "Ground Reconnaissance Operations",          # "Reconnaissnce"
    "MCRP 3-10F.2": "Supporting Arms Observer, Spotter, and Controller",  # "Stopper"
    # Another service's number appended to the title
    "MCRP 3-40D.6": "Construction Project Management",
}
ALIASES = {"MCRP 3-40D.6": ["NTRP 4-04.2.5"], "MCTP 3-32B": ["NTTP 3-13.3M"]}
# Topics chosen by hand for the capstone publications, where title keywords say little.
TOPICS = {
    "MCDP 1": ["theory of war", "maneuver warfare"], "MCDP 1-0": ["operations", "maritime and amphibious"],
    "MCDP 1-1": ["strategy and campaigning"], "MCDP 1-2": ["strategy and campaigning"],
    "MCDP 1-3": ["maneuver warfare", "small unit tactics"], "MCDP 1-4": ["strategy and campaigning"],
    "MCDP 2": ["intelligence"], "MCDP 3": ["maritime and amphibious", "operations"], "MCDP 4": ["sustainment"],
    "MCDP 5": ["planning and analysis"], "MCDP 6": ["command and control"], "MCDP 7": ["training", "leadership"],
    "MCDP 8": ["information"],
    "MCWP 3-01": ["offensive operations", "defensive operations", "small unit tactics"],
    "MCWP 3-10": ["land operations", "maritime and amphibious"],
    "MCTP 6-10A": ["leadership"],                                                # Sustaining the Transformation
    "MCRP 3-30.7": ["small unit tactics", "command and control"],                 # Commander's Tactical Handbook
    "NAVMC 3500.131A": ["aviation", "unmanned systems", "training"],             # MQ-9A
    "NAVMC 3500.123B": ["command and control", "aviation", "training"],          # MACCS maintenance
    "NAVMC 3500.38D": ["terrain and navigation", "training"],                     # meteorology and oceanography
    "NAVMC 5351.1": ["medical", "leadership"],                                   # operational stress control
    "NAVMC 1200.1M": ["personnel and support"], "NAVMC 3500.132": ["personnel and support"],
    "NAVMC 2664": ["personnel and support", "leadership"],
    "NAVMC 4855.1": ["sustainment"],
    "NAVMC 2563": ["leadership"],
    "NAVMC 2933": ["physical fitness", "training"],
    "NAVMC 3500.113": ["aviation", "engineering", "training"],                   # expeditionary airfield systems
    "NAVMC 3500.115": ["aviation", "protection and military police", "training"],  # airfield fire and rescue
    "NAVMC 2722": ["regional guides"], "NAVMC 2727": ["regional guides", "joint and multinational"],
}
TR = re.compile(r"\b(training and readiness|T&R)\b", re.I)


def navmc_included(designation):
    number = designation.split()[1]
    return number.split(".")[0] in NAVMC_SERIES or designation in NAVMC_HANDBOOKS


def level_of(designation, title):
    if designation.startswith("NAVMC"):
        return "training" if TR.search(title) else "reference"
    return LEVEL[designation.split()[0]]


def topics_of(designation, title):
    if designation in TOPICS:
        return TOPICS[designation]
    # "Marine Corps" in a title says nothing about its subject (and would match "corps").
    subject = re.sub(r"(United States |U\.S\. )?Marine Corps", "", title)
    if not designation.startswith("NAVMC"):
        return topics_for(subject)
    # A T&R manual's subject is what it trains: "AV-8B", "Food Service".
    subject = re.sub(r"\s*(Training and Readiness|T&R)( \(T&R\))?( Program)?( Manual)?", "", subject)
    found = [t for t in topics_for(subject) if t != "general"]
    if re.search(r"\b[A-Z]{1,3}-\d", subject) and "aviation" not in found:  # aircraft: KC-130J, F-35B/C
        found.insert(0, "aviation")
    if TR.search(title) and "training" not in found:
        found.append("training")
    return found or ["general"]


def parse(path):
    page = Path(path).read_text(encoding="utf-8", errors="replace")
    rows = []
    # MCPEL puts the designation in "list-title" and the title in "cat".
    for url, _kind, des, title, status in ROW.findall(page):
        des = html.unescape(des).strip()
        if re.match(r"(MC[DWTR]P|NAVMC)\b", des):
            rows.append({"designation": des, "title": html.unescape(title).strip(),
                         "status": html.unescape(status).strip(), "url": html.unescape(url).strip()})
    return rows


def base(designation):
    """'MCRP 12-10A.1 W/CH-1' -> 'MCRP 12-10A.1'; 'MCDP 1-0 w/ CH 1-3' -> 'MCDP 1-0'."""
    return re.sub(r"\s+w/.*$", "", designation, flags=re.I).strip()


def main(path=None):
    if path:
        rows = parse(path)
        DATA.write_text(json.dumps({"source": "https://www.marines.mil/News/Publications/MCPEL/PageSize/5000/",
                                    "publications": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rows = json.loads(DATA.read_text(encoding="utf-8"))["publications"]

    catalogue = load()
    army = {e["designation"]: e for e in catalogue if e["branch"] == "Army"}
    aliases = {a for e in catalogue for a in e.get("also_published_as", [])}

    entries, merged, skipped, left_out = [], 0, [], 0
    for r in rows:
        designation = base(r["designation"])
        if designation.startswith("NAVMC") and not navmc_included(designation):
            left_out += 1
            continue
        if designation in SAME_AS_ARMY and SAME_AS_ARMY[designation] in army:
            e = army[SAME_AS_ARMY[designation]]
            if designation not in e.get("also_published_as", []):
                e["also_published_as"] = e.get("also_published_as", []) + [designation]
            merged += 1
            continue
        if designation in aliases:  # already listed as another designation of an Army entry
            continue
        title = FULL_TITLE.get(designation, r["title"])
        if title.endswith("..."):
            skipped.append(designation)
            continue
        title = title_case(title)
        year, pdf = KNOWN.get(designation, (None, None))
        in_title = re.search(r"\b(19[5-9]\d|20[0-3]\d)$", title)  # "Supply Officer's Internal Controls Handbook 2020"
        if year is None and in_title:
            year = int(in_title.group(1))
        entries.append({
            "id": "usmc-" + designation.lower().replace(" ", "-").replace(".", "-"),
            "title": title, "designation": designation, "country": "United States", "branch": "Marine Corps",
            "doctrine_level": level_of(designation, title), "language": "en",
            "topics": topics_of(designation, title),
            "year": year, "distribution_statement": "A", "status": "current",
            "source_url": r["url"], "pdf_url": pdf, "local_pdf": None,
        })
        if designation in ALIASES:
            entries[-1]["also_published_as"] = ALIASES[designation]
    # Save the Army entries' added designations, then insert the Marine Corps entries.
    save(catalogue)
    print(f"{len(rows)} listed: {len(entries)} entries, {merged} added to Army entries, "
          f"{left_out} NAVMC left out by rule, skipped (title cut short) {', '.join(skipped) or 'none'}")
    upsert(entries, owns=lambda e: e["branch"] == "Marine Corps" and e["id"].startswith("usmc-"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)

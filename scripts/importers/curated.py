#!/usr/bin/env python3
"""Hand-curated entries for sources that can't be scraped (marines.mil and jcs.mil block automated
requests; Ukrainian material has no single index).

Every entry here was found via web search on 2026-12-11; its source_url is the URL the search
returned. Fields not confirmed by the source are left null / "unknown" rather than guessed.

    python3 scripts/importers/curated.py
"""

from common import topics_for, upsert

US, UA = "United States", "Ukraine"
MCPEL = "https://www.marines.mil/News/Publications/MCPEL/Electronic-Library-Display/Article/"


def usmc(designation, title, year, level, topics, url, pdf=None):
    # MCPEL describes itself as the list of all publicly releasable Marine Corps publications
    # (CUI items go to TDM-PUBS instead), so items found there are recorded as Distribution A.
    return {
        "id": "usmc-" + designation.lower().replace(" ", "-").replace(".", "-"),
        "title": title, "designation": designation, "country": US, "branch": "Marine Corps",
        "doctrine_level": level, "topics": topics, "language": "en", "year": year,
        "distribution_statement": "A", "status": "current", "source_url": url,
        "pdf_url": pdf or (url if ".pdf" in url.lower() else None), "local_pdf": None,
    }


# Found 2026-12-12 by web search restricted to marines.mil: each has an MCPEL page (the article
# path below), with the date shown there. Exact titles were cross-checked against the search
# snippets and, where available, Internet Archive copies of the same publication. Publications
# already in the catalogue as another service's alias (e.g. MCTP 12-10B on ATP 3-06) are left out,
# as are ones whose exact title couldn't be confirmed (MCWP 3-31, 3-40, 11-10; MCTP 3-31B, 13-10B;
# MCRP 3-10A.1, 3-10E.6, 7-20C.1).
LEVEL = {"MCDP": "fundamental", "MCWP": "doctrine", "MCTP": "tactics/techniques", "MCRP": "reference"}
MORE_USMC = [
    ("MCDP 1-1", "Strategy", 1997, "898677/mcdp-1-1/"),
    ("MCDP 4", "Logistics", 2023, "899840/mcdp-4/"),
    ("MCDP 5", "Planning", 1997, "899841/mcdp-5/"),
    ("MCWP 2-10", "Intelligence Operations", 2021, "899569/mcwp-2-10/",
     "https://www.marines.mil/Portals/1/Publications/MCWP%202-10.pdf"),
    ("MCWP 3-20", "Aviation Operations", 2008, "899781/mcwp-3-20/"),
    ("MCWP 3-30", "MAGTF Command and Control", 2023, "3580467/mcwp-3-30/"),
    ("MCWP 5-10", "Marine Corps Planning Process", 2020, "900553/mcwp-5-10-wch-1/"),
    ("MCWP 6-10", "Leading Marines", 2024, "899578/mcwp-6-10/"),
    ("MCWP 8-10", "Information in Marine Corps Operations", 2024, "3712860/mcwp-8-10/",
     "https://www.marines.mil/Portals/1/Publications/MCWP%208-10%20(SECURED).pdf?ver=c4OjkntxdXoXZ9RvGMaIIA%3D%3D"),
    ("MCTP 2-10A", "MAGTF Intelligence Collection", 2004, "899570/mctp-2-10a/"),
    ("MCTP 2-10B", "MAGTF Intelligence Production and Analysis", 2016, "899571/"),
    ("MCTP 2-10C", "MAGTF Intelligence Dissemination", None, "1779884/mctp-2-10c/"),
    ("MCTP 3-01A", "Scouting and Patrolling", 2020, "899780/mctp-3-01a/"),
    ("MCTP 3-01B", "Air Assault Operations", 2019, "1791144/mctp-3-01b/"),
    ("MCTP 3-01C", "Machine Guns and Machine Gun Gunnery", 2022, "900523/"),
    ("MCTP 3-01D", "Tactical Employment of Mortars", 2019, "1243741/mctp-3-01d/"),
    ("MCTP 3-03A", "Marine Air-Ground Task Force Civil-Military Operations", 2023, "3627436/mctp-3-03a/"),
    ("MCTP 3-03C", "MAGTF Interorganizational Coordination", 2015, "1676185/mctp-3-03c/"),
    ("MCTP 3-10E", "Artillery Operations", 2007, "899540/mctp-3-10e/"),
    ("MCTP 3-20A", "Aviation Logistics", 2012, "900169/mctp-3-20a-formerly-mcwp-3-212"),
    ("MCTP 3-20B", "Aviation Ground Support", 2021, "1676585/mctp-3-20b/"),
    ("MCTP 3-20C", "Antiair Warfare", 2021, "3390555/mctp-3-20c/"),
    ("MCTP 3-20E", "Assault Support", 2022, "899546/mctp-3-20e/"),
    ("MCTP 3-20G", "Air Reconnaissance", 2007, "899549/mctp-3-20g/"),
    ("MCTP 3-30C", "Rear Area Operations", 2026, "4518912/mctp-3-30c/"),
    ("MCTP 3-30E", "Combat and Operational Stress Control", 2011, "899535/mctp-3-30e/"),
    ("MCTP 3-32B", "Operations Security", 2017, "4610341/mctp-3-32b/"),
    ("MCTP 3-32F", "Deception", 2024, "3815472/mctp-3-32f/"),
    ("MCTP 3-40A", "Health Service Support Operations", 2025, "4291835/mctp-3-40a/"),
    ("MCTP 3-40B", "Tactical Logistics", 2025, "899787/mctp-3-40b/"),
    ("MCTP 3-40E", "Maintenance Operations", 2020, "2076116/mctp-3-40e/"),
    ("MCTP 3-40H", "MAGTF Supply Operations", 2019, "1127793/mctp-3-40h/"),
    ("MCTP 6-10A", "Sustaining the Transformation", 2024, "899773/mctp-6-10a/"),
    ("MCTP 13-10C", "Unit Embarkation Handbook", 2016, "899523/mctp-13-10c/"),
    ("MCTP 13-10D", "Maritime Prepositioning Force Operations", 2007, "899551/mctp-13-10d/"),
    ("MCRP 1-10.1", "Organization of the United States Marine Corps", 2023, "900696/mcrp-1-101-formerly-mcrp-5-12d/"),
    ("MCRP 2-10A.1", "Signals Intelligence", 2022, "899776/mcrp-2-10a1/"),
    ("MCRP 2-10B.1", "Intelligence Preparation of the Battlespace", 2023, "1654393/mcrp-2-10b1/"),
    ("MCRP 3-10A.4", "Marine Rifle Squad", 2020, "2472229/mcrp-3-10a4/"),
    ("MCRP 3-20F.2", "Marine Air Command and Control System Handbook", 2015, "900531/"),
    ("MCRP 3-32D.1", "Electronic Warfare", 2016, "899562/mcrp-3-32d1/"),
    ("MCRP 8-10B.2", "Rifle Marksmanship", 2012, "1114495/mcrp-8-10b2/"),
    ("MCRP 8-10B.3", "Pistol Marksmanship", 2003, "1130746/mcrp-8-10b3/"),
    ("MCRP 12-10A.1", "Small Unit Leader's Guide to Mountain Warfare Operations", 2025, "900592/"),
    ("MCRP 12-10A.2", "Mountain Leader's Guide to Winter Operations", 2026, "900593/"),
]


def more_usmc():
    out = []
    for designation, title, year, path, *pdf in MORE_USMC:
        e = usmc(designation, title, year, LEVEL[designation.split()[0]], topics_for(title) or ["general"],
                 MCPEL + path, pdf[0] if pdf else None)
        if designation == "MCTP 3-32B":
            e["also_published_as"] = ["NTTP 3-13.3M"]
        out.append(e)
    return out


ENTRIES = [
    usmc("MCDP 1", "Warfighting", 1997, "fundamental", ["theory of war", "maneuver warfare"], MCPEL + "899837/mcdp-1/",
         "https://www.marines.mil/Portals/1/Publications/MCDP%201%20Warfighting%20GN.pdf?ver=2019-01-31-110543-300"),
    usmc("MCDP 1-0", "Marine Corps Operations", 2011, "fundamental", ["operations", "maritime and amphibious"],
         MCPEL + "1323621/mcdp-1-0-w-ch-1-3/",
         "https://www.trngcmd.marines.mil/Portals/207/Docs/TBS/MCDP%201-0%20Marine%20Corps%20Operations.pdf"),
    usmc("MCDP 1-2", "Campaigning", 1997, "fundamental", ["strategy and campaigning"], MCPEL + "899834/mcdp-1-2/",
         "https://www.marines.mil/portals/1/Publications/MCDP%201-2.pdf"),
    usmc("MCDP 1-3", "Tactics", 1997, "fundamental", ["maneuver warfare", "small unit tactics"], MCPEL + "899836/mcdp-1-3/",
         "https://www.trngcmd.marines.mil/Portals/207/Docs/TBS/MCDP%201-3%20Tactics.pdf"),
    usmc("MCDP 1-4", "Competing", 2020, "fundamental", ["strategy and campaigning"], MCPEL + "2449338/mcdp-1-4/"),
    usmc("MCDP 2", "Intelligence", 1997, "fundamental", ["intelligence"], MCPEL + "899838/mcdp-2/"),
    usmc("MCDP 3", "Expeditionary Operations", 1998, "fundamental", ["maritime and amphibious", "operations"],
         MCPEL + "899839/mcdp-3/"),
    usmc("MCDP 6", "Command and Control", 1996, "fundamental", ["command and control"], MCPEL + "898678/mcdp-6/",
         "https://www.marines.mil/portals/1/publications/mcdp%206%20command%20and%20control.pdf"),
    usmc("MCDP 7", "Learning", 2020, "fundamental", ["training", "leadership"], MCPEL + "2129863/mcdp-7/"),
    usmc("MCDP 8", "Information", 2022, "fundamental", ["information"], MCPEL + "3077947/mcdp-8/"),
    usmc("MCWP 3-01", "Offensive and Defensive Tactics", 2025, "tactics/techniques",
         ["offensive operations", "defensive operations", "small unit tactics"], MCPEL + "2362952/mcwp-3-01/"),
    usmc("MCWP 3-10", "MAGTF Ground Operations", 2008, "doctrine", ["land operations", "maritime and amphibious"],
         "https://www.marines.mil/portals/1/Publications/MCWP%203-10.pdf?ver=2018-09-20-112713-937"),
    usmc("MCRP 3-10A.2", "Infantry Company Operations", 2024, "tactics/techniques", ["infantry", "small unit tactics"],
         MCPEL + "1780135/mcrp-3-10a2/"),
    usmc("MCTP 12-10A", "Mountain Warfare Operations", 2024, "tactics/techniques", ["special environments"],
         MCPEL + "900702/mctp-12-10a-formerly-mcwp-3-351/"),
    usmc("MCRP 12-10B.1", "Military Operations on Urbanized Terrain (MOUT)", None, "tactics/techniques",
         ["urban operations"], "https://www.marines.mil/Portals/1/Publications/MCRP%2012-10B.1%20GN.pdf?ver=2020-02-12-121429-267"),

    # --- Ukraine -----------------------------------------------------------------------------
    # Official Ukrainian guideline (General Staff doctrine directorate). The English PDF is hosted
    # by the Estonian Defence Forces; whether the translation is an official Ukrainian release is
    # unconfirmed, so distribution is "unknown".
    {
        "id": "ua-vp-3-00-116-120",
        "title": "Guidelines: Combined Arms Units to Combat Iranian-Made Strike UAVs Shahed-136 (Geran-2) and Lancet-2",
        "designation": "VP 3-00(116)120", "country": UA, "branch": "Joint", "doctrine_level": "tactics/techniques",
        "topics": ["unmanned systems", "air defense", "Russia-Ukraine war"], "language": "en", "year": 2023,
        "distribution_statement": "unknown", "status": "current",
        "source_url": "https://mil.ee/wp-content/uploads/2024/10/2023_Ukrainian-handbook-C-UAS-ON-IRANIAN-MADE-SHAHED-136-GERAN-2-AND-LANCET-2-ASSOCIATION-AIRCRAFT.pdf",
        "pdf_url": "https://mil.ee/wp-content/uploads/2024/10/2023_Ukrainian-handbook-C-UAS-ON-IRANIAN-MADE-SHAHED-136-GERAN-2-AND-LANCET-2-ASSOCIATION-AIRCRAFT.pdf",
        "local_pdf": None,
    },
    # Official English publications ABOUT Ukrainian combat experience (not Ukrainian-authored).
    {
        "id": "nato-deep-russian-war-against-ukraine-lessons-2023",
        "title": "Russian War Against Ukraine: Lessons Learned Curriculum Guide",
        "designation": "NATO DEEP Curriculum Guide", "country": "NATO", "branch": "Joint", "doctrine_level": "education",
        "topics": ["Russia-Ukraine war", "training"], "language": "en", "year": 2023,
        "distribution_statement": "public-release", "status": "current",
        "source_url": "https://www.nato.int/content/dam/nato/webready/documents/deep/231208-RusWar-Ukraine-Lessons-Curriculum-Guide-en.pdf",
        "pdf_url": "https://www.nato.int/content/dam/nato/webready/documents/deep/231208-RusWar-Ukraine-Lessons-Curriculum-Guide-en.pdf",
        "local_pdf": None,
    },
    {
        "id": "us-army-t2com-ukrainian-uas-tactics",
        "title": "Ukrainian Unmanned Aerial System Tactics",
        "designation": "T2COM OE product", "country": US, "branch": "Army", "doctrine_level": "analysis",
        "topics": ["unmanned systems", "Russia-Ukraine war"], "language": "en", "year": None,
        "distribution_statement": "unknown", "status": "current",
        "source_url": "https://oe.t2com.army.mil/product/ukrainian-unmanned-aerial-system-tactics/",
        "local_pdf": None,
    },
    # Official US Army lessons from the war, found by web search 2026-12-12. Posted on army.mil /
    # the Army War College site for the public, so recorded as public-release.
    {
        "id": "us-army-call-how-russia-fights-2025",
        "title": "How Russia Fights: A Compendium of Troika Observations on Russia's Special Military Operations",
        "designation": "CALL", "country": US, "branch": "Army", "doctrine_level": "analysis",
        "topics": ["Russia-Ukraine war", "threat and adversary"], "language": "en", "year": 2025,
        "distribution_statement": "public-release", "status": "current",
        "source_url": "https://www.army.mil/article/286922/how_russia_fights", "pdf_url": None, "local_pdf": None,
    },
    {
        # The file is published as "24-862_TDF CP Survivability (Feb 24) (Public).pdf".
        "id": "us-army-call-24-862",
        "title": "Ukrainian Territorial Defense Forces Command Post Survivability",
        "designation": "CALL 24-862", "country": US, "branch": "Army", "doctrine_level": "analysis",
        "topics": ["Russia-Ukraine war", "command and control", "protection and military police"],
        "language": "en", "year": 2024,
        "distribution_statement": "public-release", "status": "current",
        "source_url": "https://www.army.mil/article/273510", "pdf_url": None, "local_pdf": None,
    },
    {
        "id": "us-army-usawc-long-hard-year-2023",
        "title": "A Long Hard Year: Russia–Ukraine War Lessons Learned 2023",
        "designation": "USAWC Press", "country": US, "branch": "Army", "doctrine_level": "analysis",
        "topics": ["Russia-Ukraine war", "strategy and campaigning"], "language": "en", "year": 2024,
        "distribution_statement": "public-release", "status": "current",
        "source_url": "https://publications.armywarcollege.edu/News/Display/Article/3890256/a-long-hard-year-russia-ukraine-war-lessons-learned-2023/",
        "pdf_url": None, "local_pdf": None,
    },
]

# Seed entries replaced by the verified versions above.
DROP = ["usmc-mcdp-1-1997"]

if __name__ == "__main__":
    upsert(ENTRIES + more_usmc(), drop_ids=DROP)

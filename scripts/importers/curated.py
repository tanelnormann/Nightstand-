#!/usr/bin/env python3
"""Hand-curated entries for sources that can't be scraped (marines.mil and jcs.mil block automated
requests; Ukrainian material has no single index).

Every entry here was found via web search on 2026-12-11; its source_url is the URL the search
returned. Fields not confirmed by the source are left null / "unknown" rather than guessed.

    python3 scripts/importers/curated.py
"""

from common import upsert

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


ENTRIES = [
    usmc("MCDP 1", "Warfighting", 1997, "fundamental", ["theory of war", "maneuver warfare"], MCPEL + "899837/mcdp-1/",
         "https://www.marines.mil/Portals/1/Publications/MCDP%201%20Warfighting%20GN.pdf?ver=2019-01-31-110543-300"),
    usmc("MCDP 1-0", "Marine Corps Operations", 2011, "fundamental", ["operations", "maritime and amphibious"],
         MCPEL + "1323621/mcdp-1-0-w-ch-1-3/",
         "https://www.trngcmd.marines.mil/Portals/207/Docs/TBS/MCDP%201-0%20Marine%20Corps%20Operations.pdf"),
    usmc("MCDP 1-2", "Campaigning", None, "fundamental", ["strategy and campaigning"],
         "https://www.marines.mil/portals/1/Publications/MCDP%201-2.pdf"),
    usmc("MCDP 1-3", "Tactics", None, "fundamental", ["maneuver warfare", "small unit tactics"],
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
    usmc("MCWP 3-10", "MAGTF Ground Operations", None, "doctrine", ["land operations", "maritime and amphibious"],
         "https://www.marines.mil/portals/1/Publications/MCWP%203-10.pdf?ver=2018-09-20-112713-937"),
    usmc("MCRP 3-10A.2", "Infantry Company Operations", None, "tactics/techniques", ["infantry", "small unit tactics"],
         MCPEL + "1780135/mcrp-3-10a2/"),
    usmc("MCTP 12-10A", "Mountain Warfare Operations", None, "tactics/techniques", ["special environments"],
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
]

# Seed entries replaced by the verified versions above.
DROP = ["usmc-mcdp-1-1997"]

if __name__ == "__main__":
    upsert(ENTRIES, drop_ids=DROP)

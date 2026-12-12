#!/usr/bin/env python3
"""Hand-curated entries for sources that can't be scraped (jcs.mil blocks automated requests;
Ukrainian and Latvian material has no single index). Marine Corps doctrine comes from mcpel.py.

Every entry here was found via web search on 2026-12-11/12; its source_url is the URL the search
returned. Fields not confirmed by a source are left null, "unknown" or "TO FILL IN" rather than
guessed (the validator warns about each).

    python3 scripts/importers/curated.py
"""

from common import upsert

US, UA = "United States", "Ukraine"
TODO = "TO FILL IN"


ENTRIES = [
    # --- United States, outside the scraped indexes ---------------------------------------------
    # jcs.mil refuses automated requests, so the source page and release status are unconfirmed.
    {
        "id": "us-joint-jp-3-0-2022",
        "title": "Joint Campaigns and Operations",
        "designation": "JP 3-0", "country": US, "branch": "Joint", "doctrine_level": "doctrine",
        "topics": ["joint and multinational", "operations", "strategy and campaigning"], "language": "en",
        "year": 2022, "distribution_statement": "unknown", "status": "current",
        "source_url": TODO, "local_pdf": None,
    },
    # Superseded and no longer in the Army's index; a public copy is linked by copies.py.
    # FM 3-05.70 (May 2002) states that it supersedes FM 21-76, June 1992. Whether ATP 3-50.21
    # (2018) in turn replaced FM 3-05.70 isn't confirmed, so the chain stops there.
    {
        "id": "us-army-fm-21-76-1992",
        "title": "Survival",
        "designation": "FM 21-76", "country": US, "branch": "Army", "doctrine_level": "training",
        "topics": ["survival and personnel recovery", "terrain and navigation", "special environments"],
        "language": "en", "year": 1992, "distribution_statement": "A", "status": "superseded",
        "superseded_by": "FM 3-05.70",
        "source_url": TODO, "local_pdf": None,
    },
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
    # --- Latvia: PDFs on the National Armed Forces site (mil.lv), read 2026-12-12 -----------------
    # No series numbers, so both are shelved under the site's owner, the NBS (National Armed Forces).
    # Written by Vitālijs Rakstiņš with civil initiatives and the Latvian Hunters' Association, for
    # citizens who won't serve; it points would-be resisters to the National Guard (Zemessardze).
    # No date in the text; the year is the PDF's creation date.
    {
        "id": "lv-pretosanas-rokasgramata-2",
        "title": "Resistance Handbook 2.0: Non-Violent Civil Resistance (Pretošanās rokasgrāmata 2.0)",
        "designation": "NBS", "country": "Latvia", "branch": "Joint",
        "doctrine_level": "reference", "topics": ["homeland and resilience", "Russia-Ukraine war"],
        "language": "lv", "year": 2026, "distribution_statement": "public-release", "status": "current",
        "source_url": "https://www.mil.lv/sites/mil/files/document/Preto%C5%A1an%C4%81s%20rokasgr%C4%81mata_.pdf",
        "pdf_url": "https://www.mil.lv/sites/mil/files/document/Preto%C5%A1an%C4%81s%20rokasgr%C4%81mata_.pdf",
        "local_pdf": None,
    },
    # Title page: "Kapelāna rokasgrāmata, NBS Kapelānu dienests, Rīga, 2012" (the file name says 2011).
    {
        "id": "lv-nbs-kapelana-rokasgramata-2012",
        "title": "Chaplain's Handbook (Kapelāna rokasgrāmata)",
        "designation": "NBS", "country": "Latvia", "branch": "Joint",
        "doctrine_level": "reference", "topics": ["personnel and support"],
        "language": "lv", "year": 2012, "distribution_statement": "public-release", "status": "current",
        "source_url": "https://www.mil.lv/sites/mil/files/document/NBS_Kapelana_rokasgramata_2011.pdf",
        "pdf_url": "https://www.mil.lv/sites/mil/files/document/NBS_Kapelana_rokasgramata_2011.pdf",
        "local_pdf": None,
    },
]

if __name__ == "__main__":
    upsert(ENTRIES)

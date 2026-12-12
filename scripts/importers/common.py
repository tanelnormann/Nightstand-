"""Shared helpers for the catalogue importers (stdlib only)."""

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = ROOT / "catalogue.json"
CACHE = Path(os.environ.get("NIGHTSTAND_CACHE") or ROOT / ".cache")
# Says what it is; no browser impersonation.
USER_AGENT = "nightstand-catalogue-importer/1.0 (python-urllib)"
CLASSIFIED = {"CONFIDENTIAL", "SECRET", "TOP SECRET", "CLASSIFIED"}

SMALL_WORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with", "within", "vs"}
ACRONYMS = {
    "ABCT", "ADA", "AMD", "AO", "ARNG", "ARSOF", "BCT", "C2", "CA", "CASEVAC", "CBRN", "CEMA", "CI", "COIN",
    "CSS", "DOD", "DSCA", "EOD", "EW", "FA", "GEOINT", "HQ", "HUMINT", "IBCT", "IED", "IO", "ISR", "JTF",
    "LNO", "MASINT", "MEDEVAC", "MDMP", "MISO", "MP", "NATO", "NCO", "OPSEC", "OSINT", "PSYOP", "SBCT",
    "SFAB", "SIGINT", "SOF", "SOP", "STB", "TTP", "UAS", "UK", "US", "U.S.", "UXO", "WMD", "NBC", "POL", "AI",
    "PNT", "SHORAD", "UGS", "C-UAS", "IAMD", "BMD", "MCRP", "MCWP", "MCTP", "MCDP", "NTTP", "AFTTP", "CGTTP",
    "JP", "FM", "ATP", "ADP", "TC", "AR", "DA", "NF", "S//NF", "U", "FOO", "PA", "MTTP", "JTAC", "CAS", "IPB",
    "JFLCC", "MI", "DCGS-A", "ROE", "CMO", "FHP", "HN", "MOS", "GPS", "IW", "RF", "II", "III", "IV", "NTRP",
    "AFMAN", "USA", "FVEY", "USSOCOM", "CERFP", "HRF", "REL", "TS", "CUI", "FOUO", "SEAD", "J-SEAD", "MAGTF",
    "MOUT", "OE", "UAV", "MLRS", "HIMARS", "JADC2", "LSCO", "OPFOR", "T&R", "MACCS", "MX", "OSCAR", "MILSTRIP",
    "MARFOR", "TACC", "PQDR", "NLI", "IA", "NAVMC", "VI", "VII", "VIII", "IX",
}
# Equipment codes keep their capitals: KC-130J, MQ-9A, AV-8B, FA-18.
EQUIPMENT = re.compile(r"[A-Z]{1,4}-\d+[A-Z]?")


def fetch(url, cache_name=None, delay=0.7):
    """GET a URL, caching the body under .cache/ so reruns don't hit the server again."""
    if cache_name:
        path = CACHE / cache_name
        if path.exists():
            return path.read_text(encoding="utf-8", errors="replace")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read().decode("utf-8", errors="replace")
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 3:  # 4xx won't change on retry
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)
    if cache_name:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    time.sleep(delay)  # be polite to the server
    return body


def title_case(s):
    """'INFANTRY PLATOON AND SQUAD' -> 'Infantry Platoon and Squad', keeping known acronyms."""
    out = []
    for i, word in enumerate(s.split()):
        core = word.strip("(),:;")
        upper = core.upper()
        single_paren = word.startswith("(") and word.rstrip(".,;:").endswith(")")
        if upper in ACRONYMS or EQUIPMENT.fullmatch(upper) or ("/" in core and len(core) <= 10) or (single_paren and len(core) <= 8) or re.fullmatch(r"[A-Z]?\d[\w.\-]*", core):
            new = upper
        elif "/" in core:  # "(CERFP)/HOMELAND": case each side on its own
            new = "/".join(title_case(part) for part in core.split("/"))
        elif i > 0 and core.lower() in SMALL_WORDS:
            new = core.lower()
        else:
            new = "-".join(p[:1].upper() + p[1:].lower() for p in core.split("-"))
        out.append(word.replace(core, new, 1) if core else word)
    return " ".join(out)


# Keyword -> topic. Matched case-insensitively against the title.
TOPIC_RULES = [
    (r"law of (armed conflict|war)|law of land warfare|humanitarian law", "law of armed conflict"),
    (r"wargam|red team|experimentation|planning process|\bplanning\b", "planning and analysis"),
    (r"\bbands?\b|music|percussion|drum major|conductor|ceremon|\bdrill\b", "ceremonial and drill"),
    (r"physical (fitness|readiness)|holistic health|\bfitness\b", "physical fitness"),
    (r"russian|chinese|north korea|iranian|opposing force|threat|adversary", "threat and adversary"),
    (r"munitions|field feeding|food service|class (i|vii)\b|water support|requisition|milstrip|intermodal", "sustainment"),
    (r"recruiting|manpower|administration\b|community services", "personnel and support"),
    (r"communication strategy", "information"),
    (r"gunnery|firing tables|kill chain|conduct of fire|gun theory|gun tube|cannon|shotgun|claymore|javelin|\btow\b|pistol|grenade",
     "weapons and marksmanship"),
    (r"\bmines?\b|minefield", "explosive ordnance"),
    (r"antiair", "air defense"),
    (r"carpentry|concrete|masonry|earthmoving|waste management|welding|machine tools|shop mathematics", "engineering"),
    (r"embarkation|cargo|preservation and packing|ordnance materiel|vehicle operator", "sustainment"),
    (r"occupational therapy|pharmacy|sterile processing|nutrition care|hygiene", "medical"),
    (r"exercise design|plan an event|evaluations and assessments|after action review|\blearning\b", "training"),
    (r"warrior ethos|noncommissioned officer|soldier's guide|leading marines|employee engagement", "leadership"),
    (r"combatives", "physical fitness"),
    (r"rear (area|operations)|guard duty|access control|operations security|\bopsec\b", "protection and military police"),
    (r"remote sensor|situational awareness", "intelligence"),
    (r"meteorolog|oceanograph", "terrain and navigation"),
    (r"stabilization", "stability and irregular warfare"),
    (r"devotional", "personnel and support"),
    (r"engineman|marine electricity", "maritime and amphibious"),
    (r"cable and wire|grounding|electronics|hunt operations", "communications and cyber"),
    (r"^organization of", "echelons and formations"),
    (r"command center", "command and control"),
    (r"field sanitation", "medical"),
    (r"security cooperation", "joint and multinational"),
    (r"risk management|knowledge management|design methodology|report and message formats|regional support group", "command and control"),
    (r"operational terms", "doctrine and terminology"),
    (r"^tactics$", "small unit tactics"),
    (r"\bhospital|role 3|veterinar", "medical"),
    (r"motor transport|convoy|watercraft|container|deployment|redeployment|pre-positioned|reconstitution|base camp|mortuary|field services|aerial delivery|rail", "sustainment"),
    (r"\bpatriot|sentinel|an/tpy|\bthaad\b|avenger|stinger|counter-rocket", "air defense"),
    (r"\bpaladin|battlefield coordination|\bhimars|\bmlrs|fire direction|forward observer|spotter", "fires"),
    (r"banking|internal controls|ordering officer|emergency response program|pay agent|military history|write for release|band operations", "personnel and support"),
    (r"crowd control|working dog|protective services|site exploitation|biometric|embassy|\bsafety\b", "protection and military police"),
    (r"foot march", "small unit tactics"),
    (r"subterranean", "urban operations"),
    (r"obscuration|smoke", "CBRN"),
    (r"deep operations|tactical enabling|passage of lines|relief in place", "operations"),
    (r"military government|transitional governance|civil knowledge|civil reconnaissance", "stability and irregular warfare"),
    (r"source validation|preparation of the environment|biometric|exploitation", "intelligence"),
    (r"brevity codes|tactical radio|satellite communications", "communications and cyber"),
    (r"diving|port opening|harbor", "maritime and amphibious"),
    (r"environmental considerations|geospatial engineering|survey", "engineering"),
    (r"multi-service", "joint and multinational"),
    (r"\binfantry\b", "infantry"),
    (r"\barmor|armored|tank\b", "armor"),
    (r"\bstryker\b", "stryker"),
    (r"\bcavalry|reconnaissance|scout", "reconnaissance"),
    (r"\bsecurity operations|security force", "security operations"),
    (r"\bunmanned|uas\b|drone|counter-uas|c-uas", "unmanned systems"),
    (r"\bair (and missile )?defense|\bamd\b|missile defense|shorad|aircraft recognition", "air defense"),
    (r"\bfield artillery|fire support|\bfires\b|targeting|mortar|artillery", "fires"),
    (r"\bengineer|mobility|countermobility|survivability|breach|obstacle|explosive hazard|bridging|construction", "engineering"),
    (r"\bexplosive ordnance|\beod\b|\bied\b|unexploded", "explosive ordnance"),
    (r"\bcbrn|chemical|biological|radiological|nuclear|\bwmd\b|weapons of mass|decontamination", "CBRN"),
    (r"\bintelligence|\bisr\b|humint|sigint|geoint|osint|counterintelligence|collection|interrogation|ipb\b|preparation of the battlefield", "intelligence"),
    (r"\bsustainment|logistic|supply|maintenance|ammunition|petroleum|fuel|transportation|distribution|contracting|financial|property|movement", "sustainment"),
    (r"\bmedical|health|casualty|medevac|casevac|surgical|dental|veterinary|combat and operational stress|behavioral|preventive medicine", "medical"),
    (r"\bsignal|communications|network|spectrum|electromagnetic|electronic warfare|\bcyber|cyberspace", "communications and cyber"),
    (r"\binformation\b|psychological|\bmiso\b|public affairs|deception|influence|combat camera", "information"),
    (r"\bspecial operations|special forces|\bsof\b|ranger|unconventional|foreign internal defense|civil affairs|security force assistance", "special operations"),
    (r"\bstability|counterinsurgency|insurgenc|peace operations|civil-military|civil affairs|humanitarian|irregular", "stability and irregular warfare"),
    (r"\burban\b", "urban operations"),
    (r"\bsniper|marksman|small arms|\bweapons\b(?! of mass)|machine gun|mortar|rifle", "weapons and marksmanship"),
    (r"\bmilitary police|detention|police operations|law enforcement|corrections|criminal|protection\b|antiterrorism|physical security", "protection and military police"),
    (r"\bmountain|cold region|cold weather|desert|jungle|arctic|northern", "special environments"),
    (r"\bdivision|corps\b|brigade|battalion|theater|army service component|echelon", "echelons and formations"),
    (r"\bplatoon|squad|company|team\b|crew", "small unit tactics"),
    (r"\bcommand and control|mission command|command post|planning|orders|operations process|staff|military decision", "command and control"),
    (r"\bleader|leadership|counseling|profession|ethic|mentorship|talent", "leadership"),
    (r"\btraining|instructor|physical readiness|drill|education|formal school", "training"),
    (r"\bpersonnel|human resources|legal|religious|chaplain|band|finance|postal|casualty operations|equal opportunity|sexual", "personnel and support"),
    (r"\boffense|offensive|attack|raid|ambush", "offensive operations"),
    (r"(?<!air )(?<!missile )\bdefense\b(?! support)|defensive|retrograde", "defensive operations"),
    (r"\bjoint\b|multinational|unified action|interorganizational|allied", "joint and multinational"),
    (r"^operations$|multidomain|large-scale combat", "operations"),
    (r"\bmaritime|naval|amphibi(ous|an)|littoral|expeditionary (strike|force|advanced base)", "maritime and amphibious"),
    (r"\bspace\b|satellite", "space"),
    (r"\bland power|land operations", "land operations"),
    (r"terminology|symbols|primer|doctrine development|^(uk |allied |army )?(joint |defence )?(operations )?doctrine$", "doctrine and terminology"),
    (r"\bdetainee|enemy prisoner|captured", "detainee operations"),
    (r"\bsurvival|evasion|recovery|personnel recovery|resist", "survival and personnel recovery"),
    (r"\bnavigation|map reading|terrain|geospatial|weather", "terrain and navigation"),
    (r"\bresilience|homeland|defence support|civil authorities|disaster", "homeland and resilience"),
    (r"\bdeterrence|(?<!communication )strategy|strategic|campaign", "strategy and campaigning"),
]


# The allowed topics (scripts/topics.json). The validator rejects any other, so a typo or a one-off
# topic can't split a filter value. Every rule above must use one of them.
TOPICS = json.loads((ROOT / "scripts" / "topics.json").read_text(encoding="utf-8"))
_unknown = {t for _, t in TOPIC_RULES} - set(TOPICS)
if _unknown:
    raise SystemExit(f"TOPIC_RULES use topics missing from scripts/topics.json: {sorted(_unknown)}")


def topics_for(*texts):
    blob = " ".join(texts).lower()
    found = []
    for pattern, topic in TOPIC_RULES:
        if re.search(pattern, blob) and topic not in found:
            found.append(topic)
    return found or ["general"]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load():
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))


def save(data):
    CATALOGUE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# Publications left out on purpose (scripts/excluded.json): never written to the catalogue.
EXCLUDED = set(json.loads((ROOT / "scripts" / "excluded.json").read_text(encoding="utf-8"))["ids"])


def upsert(entries, drop_ids=(), owns=None):
    """Insert or replace entries by id in catalogue.json.

    Other entries are kept, except ids in drop_ids and, if `owns` is given, entries the importer
    owns (owns(entry) is true) that it did not produce this time, e.g. publications that left the
    source or are now filtered out. Ids in scripts/excluded.json are never kept."""
    skipped = [e for e in entries if e["id"] in EXCLUDED]
    if skipped:
        print(f"left out {len(skipped)} entries listed in scripts/excluded.json", flush=True)
    entries = [e for e in entries if e["id"] not in EXCLUDED]
    data = [e for e in load() if e["id"] not in EXCLUDED]
    new_ids = {e["id"] for e in entries}
    removed = [e["id"] for e in data if owns and owns(e) and e["id"] not in new_ids]
    if removed:
        print(f"removing {len(removed)} entries no longer produced: {', '.join(removed[:12])}"
              + (" ..." if len(removed) > 12 else ""), flush=True)
    drop = set(drop_ids) | set(removed)
    by_id = {e["id"]: e for e in data if e["id"] not in drop}
    added = updated = 0
    for e in entries:
        if e["id"] in by_id:
            updated += 1
            # copies.py adds links to public copies afterwards; keep them across re-imports.
            if "copies" in by_id[e["id"]] and "copies" not in e:
                e["copies"] = by_id[e["id"]]["copies"]
        else:
            added += 1
        by_id[e["id"]] = e
    out = sorted(by_id.values(), key=lambda e: (e["country"], e["branch"], e["id"]))
    save(out)
    print(f"catalogue.json: {added} added, {updated} updated, {len(out)} total", flush=True)

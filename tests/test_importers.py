"""Unit tests for the importer helpers: python3 -m unittest discover -s tests"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "importers"))

import common  # noqa: E402
from armypubs import distribution, split_title  # noqa: E402
from common import title_case, topics_for  # noqa: E402
from mcpel import base, level_of, navmc_included, topics_of  # noqa: E402
from mirror import apply as apply_mirror  # noqa: E402


class TitleCase(unittest.TestCase):
    def test_small_words_and_acronyms(self):
        self.assertEqual(title_case("INFANTRY RIFLE PLATOON AND SQUAD"), "Infantry Rifle Platoon and Squad")
        self.assertEqual(title_case("CBRN OPERATIONS"), "CBRN Operations")
        self.assertEqual(title_case("THE ARMY IN MULTIDOMAIN OPERATIONS"), "The Army in Multidomain Operations")

    def test_equipment_codes_keep_capitals(self):
        self.assertEqual(title_case("KC-130J TRAINING AND READINESS MANUAL"), "KC-130J Training and Readiness Manual")
        self.assertEqual(title_case("PATRIOT PAC-2/PAC-3 LAUNCHING STATION"), "Patriot PAC-2/PAC-3 Launching Station")
        self.assertEqual(title_case("MQ-9A T&R MANUAL"), "MQ-9A T&R Manual")

    def test_roman_numerals(self):
        self.assertEqual(title_case("MARINE CORPS CLASS VII IA HANDBOOK"), "Marine Corps Class VII IA Handbook")

    def test_hyphenated_words(self):
        self.assertEqual(title_case("LARGE-SCALE COMBAT"), "Large-Scale Combat")


class ArmyTitles(unittest.TestCase):
    def test_other_service_numbers_become_aliases(self):
        title, aliases = split_title("AIRSPACE CONTROL (MCRP 3-20F.4; NTTP 3-52.1; AFTTP 3-2.78)")
        self.assertEqual(title, "Airspace Control")
        self.assertEqual(aliases, ["MCRP 3-20F.4", "NTTP 3-52.1", "AFTTP 3-2.78"])

    def test_braced_aliases_and_trailing_dot(self):
        title, aliases = split_title("ENGINEER RECONNAISSANCE {MCTP 3-34A (MCWP 3-17.4)} .")
        self.assertEqual(title, "Engineer Reconnaissance")
        self.assertEqual(aliases, ["MCTP 3-34A", "MCWP 3-17.4"])

    def test_portion_markings_are_dropped(self):
        self.assertEqual(split_title("(U) SOME SYSTEM (S//NF)")[0], "Some System")
        self.assertEqual(split_title("(CUI) SOME SYSTEM")[0], "Some System")

    def test_non_service_parentheses_stay(self):
        self.assertEqual(split_title("MANEUVER SHORT-RANGE AIR DEFENSE (M-SHORAD) GUNNERY")[0],
                         "Maneuver Short-Range Air Defense (M-SHORAD) Gunnery")

    def test_distribution_code(self):
        self.assertEqual(distribution("A APPROVED FOR PUBLIC RELEASE; DISTRIBUTION IS UNLIMITED"), "A")
        self.assertEqual(distribution("C U.S. GOVERNMENT AGENCIES AND THEIR CONTRACTORS"), "C")
        self.assertEqual(distribution(""), "unknown")
        self.assertEqual(distribution(None), "unknown")


class Topics(unittest.TestCase):
    def test_air_defense_is_not_defensive_operations(self):
        topics = topics_for("Air Defense Artillery Brigade Techniques")
        self.assertIn("air defense", topics)
        self.assertNotIn("defensive operations", topics)

    def test_expeditionary_alone_is_not_maritime(self):
        self.assertEqual(topics_for("Expeditionary Food Service"), ["sustainment"])
        self.assertIn("maritime and amphibious", topics_for("Assault Amphibian Training"))

    def test_law_of_armed_conflict(self):
        self.assertEqual(topics_for("The Law of Land Warfare")[0], "law of armed conflict")

    def test_rule_topics_are_all_allowed(self):
        self.assertLessEqual({t for _, t in common.TOPIC_RULES}, set(common.TOPICS))

    def test_new_rules(self):
        self.assertEqual(topics_for("Pistol"), ["weapons and marksmanship"])
        self.assertEqual(topics_for("Foreign Mine Handbook (Asia)"), ["explosive ordnance"])
        self.assertNotIn("explosive ordnance", topics_for("Determine Requirements"))
        self.assertNotIn("fires", topics_for("Observer/Controller Training Guide"))

    def test_unknown_title_is_general(self):
        self.assertEqual(topics_for("Zzz"), ["general"])


class MarineCorps(unittest.TestCase):
    def test_change_suffixes_are_stripped(self):
        self.assertEqual(base("MCRP 12-10A.1 W/CH-1"), "MCRP 12-10A.1")
        self.assertEqual(base("MCDP 1-0 w/ CH 1-3"), "MCDP 1-0")

    def test_navmc_selection(self):
        self.assertTrue(navmc_included("NAVMC 3500.53D"))   # T&R manual
        self.assertTrue(navmc_included("NAVMC 2933"))       # martial arts handbook
        self.assertFalse(navmc_included("NAVMC 1710.11"))   # child and youth programme protocol
        self.assertFalse(navmc_included("NAVMC 2792"))      # bowling centre handbook

    def test_levels(self):
        self.assertEqual(level_of("MCDP 1", "Warfighting"), "fundamental")
        self.assertEqual(level_of("NAVMC 3500.53D", "KC-130J Training and Readiness Manual"), "training")
        self.assertEqual(level_of("NAVMC 4000.8", "Logistics Handbook"), "reference")

    def test_aircraft_manuals_are_aviation_and_training(self):
        self.assertEqual(topics_of("NAVMC 3500.53D", "KC-130J Training and Readiness Manual"), ["aviation", "training"])


class MirrorLinks(unittest.TestCase):
    def test_links_only_open_entries_and_drops_stale_ones(self):
        m = {"https://a/x.pdf": "https://github.com/o/r/releases/download/t/x.pdf"}
        data = [{"distribution_statement": "A", "pdf_url": "https://a/x.pdf"},
                {"distribution_statement": "C", "pdf_url": "https://a/x.pdf"},
                {"distribution_statement": "A", "pdf_url": "https://a/old.pdf", "mirror_url": "https://stale"}]
        self.assertEqual(apply_mirror(data, m), 1)
        self.assertEqual(data[0]["mirror_url"], m["https://a/x.pdf"])
        self.assertNotIn("mirror_url", data[1])
        self.assertNotIn("mirror_url", data[2])


class Upsert(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = common.CATALOGUE
        common.CATALOGUE = Path(self.tmp.name) / "catalogue.json"

    def tearDown(self):
        common.CATALOGUE = self.saved
        self.tmp.cleanup()

    def entry(self, id_, **kw):
        return {"id": id_, "country": "X", "branch": "Y", **kw}

    def test_keeps_copies_and_others_drops_what_it_owns(self):
        common.save([self.entry("a", copies=[{"url": "https://x", "year": None}]), self.entry("b"),
                     self.entry("mine-old")])
        common.upsert([self.entry("a", title="new")], owns=lambda e: e["id"].startswith("mine"))
        data = {e["id"]: e for e in common.load()}
        self.assertEqual(set(data), {"a", "b"})            # mine-old removed, b untouched
        self.assertEqual(data["a"]["title"], "new")
        self.assertEqual(data["a"]["copies"], [{"url": "https://x", "year": None}])  # copies kept

    def test_output_is_sorted_and_stable(self):
        common.save([])
        common.upsert([self.entry("b"), self.entry("a")])
        first = common.CATALOGUE.read_text()
        common.upsert([self.entry("a"), self.entry("b")])
        self.assertEqual(common.CATALOGUE.read_text(), first)
        self.assertEqual([e["id"] for e in json.loads(first)], ["a", "b"])


if __name__ == "__main__":
    unittest.main()

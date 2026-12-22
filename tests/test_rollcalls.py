"""harvester/rollcalls.py: parsing palegis floor and committee roll-call pages.

Run from the repository root: python -m unittest discover -s tests
The fixtures are palegis pages saved gzipped, as the harvester caches them.
"""
import argparse
import collections
import contextlib
import gzip
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harvester"))
import rollcalls as R  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "rollcalls"


def page(name):
    with gzip.open(FIX / f"{name}.html.gz", "rt", encoding="utf-8") as fh:
        return fh.read()


class FloorTest(unittest.TestCase):
    def test_house_final_passage(self):
        g = R.parse_floor(page("house-floor-416"), "house", "2025", 416)
        self.assertEqual(g["bill"], "hb1364")
        self.assertEqual(g["rc"]["date"], "2025-06-17")
        self.assertEqual(g["rc"]["motion"], "FINAL PASSAGE")
        self.assertEqual(len(g["voters"]), 203)
        votes = collections.Counter(v["vote"] for v in g["voters"])
        self.assertEqual((votes["Yea"], votes["Nay"]), (107, 96))
        abney = g["voters"][0]
        self.assertEqual((abney["bio_id"], abney["name"], abney["party"], abney["district"]),
                         ("1933", "Aerion Abney", "D", "19"))

    def test_amendment_vote_has_a_motion(self):
        g = R.parse_floor(page("house-floor-1054"), "house", "2025", 1054)
        self.assertEqual(g["bill"], "hb2186")
        self.assertEqual(g["rc"]["motion"], "Amendment A3220")

    def test_senate_vote_on_a_house_bill(self):
        g = R.parse_floor(page("senate-floor-300"), "senate", "2025", 300)
        self.assertEqual(g["bill"], "hb1651")
        self.assertEqual(len(g["voters"]), 50)
        self.assertEqual(collections.Counter(v["vote"] for v in g["voters"])["No Vote"], 3)
        self.assertTrue(all(v["vote"] in R.VOTE for v in g["voters"]))


class MasterRollCallTest(unittest.TestCase):
    def test_page_names_no_bill(self):
        g = R.parse_floor(page("house-floor-1539"), "house", "2025", 1539)
        self.assertEqual((g["rc"]["motion"], g["bill"], g["rc"]["date"]), (R.MASTER, None, "2026-10-20"))
        self.assertEqual(R.tally(g["voters"]), "203-0")

    def test_saving_keeps_rows_that_are_not_in_the_cache(self):
        def row(n, tally):
            return {"session": "2025", "chamber": "house", "rc_number": n, "date": "2026-10-20", "tally": tally,
                    "url": "u", "motion": R.MASTER}
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "m.csv")
            self.assertEqual(R.save_master([row(9, "1-0"), row(10, "2-0")], path), 2)
            self.assertEqual(R.save_master([row(10, "3-0")], path), 1)
            before = Path(path).read_text()
            self.assertEqual([x.split(",")[2:5:2] for x in before.splitlines()[1:]], [["9", "1-0"], ["10", "3-0"]])
            self.assertEqual(R.save_master([row(10, "3-0")], path), 0)
            self.assertEqual(Path(path).read_text(), before)


class CommitteeTest(unittest.TestCase):
    def test_committee_vote(self):
        g = R.parse_committee(page("house-cmte38-241"), "house", "2025", 38, 241)
        self.assertEqual(g["bill"], "hb1085")
        self.assertEqual(g["rc"]["date"], "2025-04-07")
        self.assertEqual(g["rc"]["motion"], "Report Bill As Committed (passed)")
        self.assertEqual(len(g["voters"]), 26)
        self.assertEqual(collections.Counter(v["party"] for v in g["voters"]), {"D": 14, "R": 12})
        self.assertTrue(all(v["vote"] == "Yea" for v in g["voters"]))


class HelpersTest(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(R.date_of("Tuesday Jun 17, 2025"), "2025-06-17")
        self.assertEqual(R.date_of("April 7, 2025"), "2025-04-07")
        self.assertIsNone(R.date_of("1:19 PM"))

    def test_bill_ids(self):
        self.assertEqual(R.bill_of('<a href="/legislation/bills/2025/hb1364">', "2025"), "hb1364")
        self.assertEqual(R.bill_of('<a href="/legislation/bills/2023/hb1?sessInd=1">', "2023"), "hb1-ss1")
        self.assertIsNone(R.bill_of('<a href="/legislation/bills/2023/hb1">', "2025"))


class EdgeCaseTest(unittest.TestCase):
    def test_session_with_no_votes_yet(self):
        self.assertEqual(R.floor_max("<title>Roll Calls - 2027-2028 Regular Session</title>", "house"), 0)
        with self.assertRaises(SystemExit):
            R.floor_max("<html>maintenance</html>", "house")

    def test_committee_names_match_action_bodies(self):
        self.assertEqual(R.norm("Tourism, Recreation & Economic Development"),
                         R.norm("TOURISM, RECREATION AND ECONOMIC DEVELOPMENT"))

    def members(self):
        m = R.Members.__new__(R.Members)
        m.session, m.learned, m.overrides = "2019", {}, []
        m.recs = {
            "smith": {"member_id": "smith", "full_name": "Jane Smith", "palegis_bio_id": "100",
                      "terms": [{"chamber": "house", "session_year": "2023", "district": "5"}]},
            "smith_h5": {"member_id": "smith_h5", "full_name": "Jane Smith",
                         "terms": [{"chamber": "house", "session_year": "2019", "district": "9"}]},
        }
        m.by_bio = {"100": "smith"}
        return m

    def test_bio_id_counts_only_within_the_session(self):
        m = self.members()
        v = {"bio_id": "100", "name": "Jane Smith", "party": "D", "district": "9", "vote": "Yea"}
        self.assertEqual(m.resolve("house", v), "smith_h5")
        self.assertEqual(m.learned, {}, "a bio ID another record has is never copied")

    def test_a_vote_palegis_lists_under_a_late_member_goes_to_the_successor(self):
        m = R.Members("2017")
        v = {"bio_id": "1641", "name": "Daniel McNeill", "party": "D", "district": "133", "vote": "Yea"}
        self.assertEqual(m.resolve("house", v, "2017-06-30"), "mcneill_daniel")
        self.assertEqual(m.resolve("house", v, "2018-01-22"), "mcneill")

    def test_votes_go_to_whoever_held_the_seat(self):
        v = {"bio_id": "86", "name": "Joseph Markosek", "party": "D", "district": "25", "vote": "Yea"}
        self.assertEqual(R.Members("2017").resolve("house", v, "2017-06-30"), "markosek_joseph")

    def test_voters_dropped_before_2026_12_22_now_match(self):
        """As palegis prints them: with a district on floor pages, without one on committee pages."""
        for session, bio, name, party, district, want in [
                ("2023", "1633", "Jordan Harris", "D", "186", "harris_jordan"),
                ("2023", "2020", "Keith Harris", "D", "195", "harris_keith"),
                ("2015", "1690", "Kristin Hill", "R", "93", "phillips_hill_h93"),
                ("2017", "1690", "Kristin Hill", "R", "93", "phillips_hill_h93"),
                ("2017", "1684", "Leslie Acosta", "D", "197", "acosta"),
                ("2017", "1164", "Dom Costa", "D", "21", "costa_h21"),
                ("2017", "49", "Paul Costa", "D", "34", "costa_h34"),
                ("2019", "1214", "Fred Keller", "R", "85", "keller_h85"),
                ("2019", "1020", "Mark Keller", "R", "86", "keller_h86")]:
            m = R.Members(session)
            for d in (district, None):
                with self.subTest(session=session, name=name, district=d):
                    self.assertEqual(m.resolve("house", {"bio_id": bio, "name": name, "party": party, "district": d}),
                                     want)


class ParseTest(unittest.TestCase):
    """The whole parse step, on one 2017 floor page and one committee page with both Costas on it, and only the
    Costas in members/, with no bio IDs: how the records stood when their committee votes were dropped."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        cache = root / "build" / "cache" / "rollcalls" / "2017"
        for d in (cache, root / "members", root / "bills" / "2017", root / "harvester"):
            d.mkdir(parents=True)
        for name in ("house-floor-898", "house-cmte44-1949"):
            shutil.copy(FIX / f"2017-{name}.html.gz", cache / f"{name}.html.gz")
        for mid in ("costa_h21", "costa_h34"):
            lines = (ROOT / "members" / f"{mid}.toml").read_text().splitlines(keepends=True)
            (root / "members" / f"{mid}.toml").write_text(
                "".join(x for x in lines if not x.startswith("palegis_bio_id")))
        for bid in ("hr606", "hb126"):
            (root / "bills" / "2017" / f"{bid}.toml").write_text(f'bill_id = "{bid}"\n')
        shutil.copy(ROOT / "harvester" / "voter_overrides.csv", root / "harvester")
        self.err = io.StringIO()
        with mock.patch.multiple(R, ROOT=str(root), save_master=lambda rows: 0), contextlib.redirect_stderr(self.err):
            R.parse(argparse.Namespace(session="2017", out=str(root / "out"), strict=False))

    def rows(self, sheet):
        return [json.loads(x) for x in (self.root / "out" / f"{sheet}.ndjson").read_text().splitlines()]

    def test_bio_ids_learned_on_floor_pages_match_committee_votes(self):
        rcs = {b["bill_id"]: b["roll_calls"][0] for b in self.rows("bills")}
        self.assertEqual(rcs["hb126"]["kind"], "committee")
        for bid in ("hr606", "hb126"):
            self.assertEqual(rcs[bid]["votes"], {"costa_h21": "Ayes", "costa_h34": "Ayes"})
        self.assertEqual({m["member_id"]: m["palegis_bio_id"] for m in self.rows("members")},
                         {"costa_h21": "1164", "costa_h34": "49"})

    def test_an_unmatched_voter_is_named_in_the_note_and_in_a_warning(self):
        note = next(b for b in self.rows("bills") if b["bill_id"] == "hb126")["roll_calls"][0]["note"]
        self.assertTrue(note.startswith("Vote not matched to a member record: "), note)
        self.assertIn("Jordan Harris (palegis bio 1633)", note)
        self.assertNotIn("Costa", note)
        self.assertIn("::warning::2017 house: 2 votes by Jordan Harris (palegis bio 1633, district 186)",
                      self.err.getvalue())


if __name__ == "__main__":
    unittest.main()

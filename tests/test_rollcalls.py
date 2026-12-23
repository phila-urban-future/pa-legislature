"""harvester/rollcalls.py: parsing palegis floor and committee roll-call pages.

Run from the repository root: python -m unittest discover -s tests
The fixtures are palegis pages saved gzipped, as the harvester caches them.
"""
import collections
import gzip
import sys
import tempfile
import unittest
from pathlib import Path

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
        m.session, m.learned = "2019", {}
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

    def test_a_vote_listed_under_a_member_who_died_goes_to_the_successor(self):
        m = self.members()
        fixes = R.overrides("2017")
        m.recs["mcneill"] = {"full_name": "Jeanne McNeill"}
        m.by_bio["1793"] = "mcneill"

        def moved(date, *bios):
            voters = [{"bio_id": b, "name": "x"} for b in bios]
            R.correct(voters, "house", date, fixes, m)
            return [v["bio_id"] for v in voters]
        self.assertEqual(moved("2018-02-05", "1641", "5"), ["1793", "5"])
        self.assertEqual(moved("2017-06-30", "1641"), ["1641"])
        self.assertEqual(moved("2018-02-05", "1641", "1793"), ["1641", "1793"])
        self.assertEqual(R.overrides("2025"), {})


if __name__ == "__main__":
    unittest.main()

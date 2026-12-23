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


class ParseTest(unittest.TestCase):
    """parse() on two 2019 pages: a committee vote on HB 195, which gives no districts, and a floor vote, which does."""

    KELLERS = {"keller_h85": ("F. Keller", "85"), "keller_h86": ("M. K. Keller", "86")}   # no bio IDs: not yet learned

    def parse(self, edit=lambda base, html: html):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for sub in ("members", "bills/2019", "scripts", "build/cache/rollcalls/2019"):
                (root / sub).mkdir(parents=True)
            for mid, (name, district) in self.KELLERS.items():
                (root / "members" / f"{mid}.toml").write_text(
                    f'member_id = "{mid}"\nfull_name = "{name}"\npalegis_names = ["{name.upper()}"]\n'
                    + f'[[terms]]\nchamber = "house"\ndistrict = "{district}"\nparty = "R"\nsession_year = "2019"\n')
            for bid in ("hb195", "hr1"):
                (root / f"bills/2019/{bid}.toml").write_text(f'bill_id = "{bid}"\nsession_year = "2019"\n')
            for f in (FIX / "2019").glob("*.html.gz"):
                with gzip.open(f, "rt", encoding="utf-8") as fh:
                    html = edit(f.name, fh.read())
                with gzip.open(root / "build/cache/rollcalls/2019" / f.name, "wt", encoding="utf-8") as fh:
                    fh.write(html)
            err = io.StringIO()
            with mock.patch.object(R, "ROOT", d), mock.patch.object(R, "save_master", lambda rows: 0), \
                    contextlib.redirect_stderr(err):
                R.parse(argparse.Namespace(session="2019", out=str(root / "out"), strict=False))
            bills = [json.loads(x) for x in (root / "out/bills.ndjson").read_text().splitlines()]
            return bills[0].get("roll_calls", []), err.getvalue()

    def test_a_floor_page_tells_two_namesakes_apart_for_the_committee_pages(self):
        (rc,), _ = self.parse()
        self.assertEqual(rc["kind"], "committee")
        self.assertEqual(rc["votes"], {"keller_h85": "Ayes"})
        self.assertNotIn("Keller", rc["note"])

    def test_an_unmatched_voter_is_not_reported_as_a_blank_vote(self):
        (rc,), err = self.parse()
        self.assertEqual(rc["tally"], "37-0")
        self.assertNotIn("No vote recorded", rc["note"])
        self.assertIn("not matched to a member record", rc["note"])
        self.assertEqual(rc["note"].count("(palegis bio "), 36)
        self.assertIn("::warning::unmatched: house", err)

    def test_a_vote_palegis_left_blank_is_reported_as_blank(self):
        def blank(name, html):
            if "cmte" not in name:
                return html
            at = html.index("bio/1214")
            return html[:at] + html[at:].replace("Yea", "", 2)     # the badge and its printed form
        # Fred Keller's was the one matched vote on the page, so with it blank there is nothing to store.
        self.assertEqual(self.parse(edit=blank)[0], [])
        self.assertEqual(R.note_of(["Fred Keller"], []), "No vote recorded for: Fred Keller.")
        self.assertEqual(R.note_of(["A B"], ["C D (palegis bio 9)"]),
                         "No vote recorded for: A B. Vote left out, voter not matched to a member record: "
                         "C D (palegis bio 9).")
        self.assertIsNone(R.note_of([], []))


if __name__ == "__main__":
    unittest.main()

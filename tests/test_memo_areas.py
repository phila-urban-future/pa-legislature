"""taxonomy/build_memo_areas.py and the committed memo_areas.csv. Needs only the standard library.

Run from the repository root: python -m unittest discover -s tests
"""
import csv
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAX = os.path.join(ROOT, "taxonomy")
sys.path.insert(0, TAX)
import build_areas as A  # noqa: E402
import build_memo_areas as M  # noqa: E402

ORDER = A.area_order()
BILLS = {("2025", "hb870"): {"area_id": "transport", "score": "5"}, ("2023", "sb329"): {"area_id": "labor", "score": "4"},
         ("2025", "sb12"): {"area_id": "education", "score": "2"}, ("2027", "hb5"): {"area_id": "env_energy", "score": "4"}}


def area(title, text="", **more):
    memo = {"session_year": "2027", "memo_id": "1", "title": title, "text": text, **more}
    votes, basis = M.votes_for(memo, BILLS)
    return A.pick(votes, ORDER)[0], basis


class PriorBill(unittest.TestCase):
    def prior(self, title, text=""):
        return M.prior_bill({"session_year": "2027", "title": title, "text": text}, BILLS)

    def test_the_ways_a_memo_names_its_earlier_bill(self):
        for title, text in (
            ("Roads (Prior HB 870, 2025-2026)", ""), ("Roads (Former HB870)", ""),
            ("Roads", "I plan to reintroduce House Bill 870 from last session."),
            ("Roads", "Last session, this legislation was introduced as House Bill 870."),
            ("Roads", "This measure was House Bill 870 in 2025-2026."),
        ):
            self.assertEqual(self.prior(title, text), BILLS[("2025", "hb870")], (title, text))

    def test_the_year_after_the_number_picks_the_session(self):
        self.assertEqual(self.prior("Wages", "Previous Introductions: SB329 (2023)"), BILLS[("2023", "sb329")])

    def test_a_bill_mentioned_in_passing_is_not_the_earlier_bill(self):
        self.assertIsNone(self.prior("Roads", "House Bill 870 would undermine this program."))

    def test_a_number_is_not_cut_short(self):
        self.assertIsNone(self.prior("Roads (Former HB 8701)"))

    def test_it_outweighs_words(self):
        self.assertEqual(area("Student safety (Former HB 870)", "Students in our schools need this.")[0], "transport")

    def test_unless_that_bills_own_area_was_a_guess(self):
        self.assertEqual(area("Hospital nursing standards (Former SB 12)", "Patients in hospitals wait.")[0], "health_human")


class Signals(unittest.TestCase):
    def test_an_introduced_memo_takes_its_bills_area(self):
        self.assertEqual(area("School buses", "Students ride buses.", introduced_as="hb5"), ("env_energy", ["bill"]))

    def test_a_named_law(self):
        self.assertEqual(area("A small fix", "This would amend the Vehicle Code.")[0], "transport")

    def test_days_are_ceremonial(self):
        for title in ("Women Veterans Day - June 12, 2027", 'Recognizing May 2027 as "Bike Month" in Pennsylvania', "Child Abuse Prevention Month"):
            self.assertEqual(area(title)[0], "ceremonial", title)

    def test_policy_that_sounds_like_an_honor_is_not(self):
        for title in ("Recognizing Poverty as a Public Health Crisis", "Honoring Donor Intent Act", "Making Election Day a Legal Holiday"):
            self.assertNotEqual(area(title)[0], "ceremonial", title)

    def test_a_stray_word_is_not_a_subject(self):
        self.assertEqual(area("Zzz", "Zzz for patients and tenants."), ("other", []))

    def test_words_that_only_look_like_housing(self):
        for title in ("Permitting Booth Rental in Salons", "Toll appeals for rental vehicles", "Banning the Housing of Juveniles in Adult Facilities"):
            self.assertNotEqual(area(title)[0], "housing_land", title)

    def test_nothing_to_go_on_is_other(self):
        self.assertEqual(area("Zzz", "Zzz."), ("other", []))


class Output(unittest.TestCase):
    """Every committed row is a memo and is what the rules give now. Memos loaded since the last build are only counted:
    the labels workflow adds them."""

    def test_the_file_is_current(self):
        now = {(r["session_year"], r["memo_id"]): r for r in M.classify(os.path.join(ROOT, "memos"), ORDER, M.read_bill_areas(os.path.join(TAX, "bill_areas.csv")))}
        with open(os.path.join(TAX, "memo_areas.csv"), newline="", encoding="utf-8") as fh:
            have = list(csv.DictReader(fh))
        self.assertTrue(have)
        self.assertEqual(len(have), len({(r["session_year"], r["memo_id"]) for r in have}))
        # A memo introduced since the last build now takes its bill's area; the workflow catches up with that too.
        stale = [r["memo_id"] for r in have if r != (n := now.get((r["session_year"], r["memo_id"]))) and (n or {}).get("basis") != "bill"]
        self.assertEqual(stale[:10], [], f"{len(stale)} rows are stale: rerun python taxonomy/build_memo_areas.py")
        print(f"\nmemo_areas.csv: {len(have)} rows; {len(now) - len(have)} newer memos not in it yet", file=sys.stderr)


if __name__ == "__main__":
    unittest.main()

import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "harvester"))
import reconcile  # noqa: E402
import rollcalls  # noqa: E402


def action(tally, date="2026-02-03", chamber="house", text="Third consideration and final passage"):
    return {"chamber": chamber, "date": date, "tally": tally, "action": text}


def roll_call(tally, date="2026-02-03", chamber="house", kind="floor"):
    return {"chamber": chamber, "date": date, "tally": tally, "kind": kind}


class Tally(unittest.TestCase):
    def run_bill(self, actions, roll_calls):
        return reconcile.check_bill("2025/hb1", {"actions": actions, "roll_calls": roll_calls})[:2]

    def test_each_roll_call_accounts_for_one_action(self):
        rows, found = self.run_bill([action("203-0"), action("203-0"), action("")], [roll_call("203-0")])
        self.assertEqual(rows, 2)
        self.assertEqual(found, [("2025/hb1|house|2026-02-03|203-0|1", "roll calls that day: floor 203-0")])

    def test_a_different_count_names_what_was_stored(self):
        _, found = self.run_bill([action("154-45")], [roll_call("152-45")])
        self.assertEqual(found[0][1], "roll calls that day: floor 152-45")

    def test_the_same_tally_on_another_day_or_chamber_does_not_count(self):
        _, found = self.run_bill([action("45-5")], [roll_call("45-5", date="2026-03-01"),
                                                    roll_call("45-5", chamber="senate")])
        self.assertEqual(len(found), 1)

    def test_an_undated_roll_call_matches_after_dated_ones(self):
        _, found = self.run_bill([action("10-0", date="2026-01-01"), action("10-0")],
                                 [roll_call("10-0"), roll_call("10-0", date="")])
        self.assertEqual(found, [])

    def test_the_master_roll_call_accounts_only_for_a_resolution_adopted_on_it(self):
        master = {("house", "2026-02-03", "203-0")}
        adopted = action("203-0", text="Adopted")

        def run(key, act, rcs=()):
            _, found, by_master = reconcile.check_bill(key, {"actions": [act], "roll_calls": list(rcs)}, master)
            return len(found), by_master
        self.assertEqual(run("2025/hr1", adopted), (0, 1))
        self.assertEqual(run("2023/hr1-ss1", adopted), (0, 1))
        self.assertEqual(run("2025/hb1", adopted), (1, 0), "a bill")
        self.assertEqual(run("2025/hr1", action("203-0")), (1, 0), "not an adoption")
        self.assertEqual(run("2025/hr1", action("202-0", text="Adopted")), (1, 0), "another tally")
        self.assertEqual(run("2025/hr1", action("203-0", date="2026-02-04", text="Adopted")), (1, 0), "another day")
        self.assertEqual(run("2025/hr1", adopted, [roll_call("202-1")]), (1, 0), "it has its own roll call")
        self.assertEqual(run("2025/hr1", adopted, [roll_call("203-0")]), (0, 0), "its own roll call comes first")

    def test_a_check_that_cannot_run_is_not_clean(self):
        with tempfile.TemporaryDirectory() as empty:
            p = subprocess.run([sys.executable, reconcile.__file__, "--bills", empty], capture_output=True)
        self.assertEqual(p.returncode, 2)


class MissingVoters(unittest.TestCase):
    def test_reads_the_notes_the_harvester_writes(self):
        self.assertIsNone(rollcalls.vote_note([], []))
        unmatched = [{"name": "J. P. Miranda", "bio_id": "9"}, {"name": "Kristin Hill", "bio_id": "1690"}]
        names = [n for n, _ in reconcile.missing_voters(rollcalls.vote_note(["Al Roe", "Bo Poe Jr."], unmatched))]
        self.assertEqual(names, ["Al Roe", "Bo Poe Jr.", "J. P. Miranda", "Kristin Hill"])
        self.assertEqual(reconcile.missing_voters(rollcalls.vote_note([], unmatched[1:])),
                         [("Kristin Hill", "votes dropped: palegis bio 1690 matches no member record")])
        self.assertEqual(reconcile.missing_voters("Motion text from another source."), [])

    def test_one_row_per_voter_however_many_roll_calls(self):
        rc = '[[roll_calls]]\nchamber = "house"\ndate = "2023-05-01"\ntally = "1-0"\nkind = "floor"\n' \
             'note = "No vote recorded for: Jordan Harris."\n'
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "2023"))
            for bill in ("hb1", "hb2"):
                with open(os.path.join(d, "2023", bill + ".toml"), "w") as fh:
                    fh.write(rc)
            results, _, counts = reconcile.check_bills(d)
        row = ("2023|house|Jordan Harris", reconcile.BLANK_DETAIL)
        self.assertEqual(results["voter"], (2, [row]))
        self.assertEqual(counts[row], 2)


if __name__ == "__main__":
    unittest.main()

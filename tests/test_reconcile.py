import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import reconcile  # noqa: E402


def action(tally, date="2026-02-03", chamber="house"):
    return {"chamber": chamber, "date": date, "tally": tally}


def roll_call(tally, date="2026-02-03", chamber="house", kind="floor"):
    return {"chamber": chamber, "date": date, "tally": tally, "kind": kind}


class Tally(unittest.TestCase):
    def run_bill(self, actions, roll_calls):
        return reconcile.check_bill("2025/hb1", {"actions": actions, "roll_calls": roll_calls})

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

    def test_a_check_that_cannot_run_is_not_clean(self):
        with tempfile.TemporaryDirectory() as empty:
            p = subprocess.run([sys.executable, reconcile.__file__, "--bills", empty], capture_output=True)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()

"""taxonomy/cap/: Temple (CAP) topic labels. Checks the committed files only; rebuilding needs scikit-learn.

Run from the repository root: python -m unittest discover -s tests
"""
import csv
import glob
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(ROOT, "taxonomy", "cap")


def rows(name):
    with open(os.path.join(CAP, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


CODES = {r["code"]: r["major"] for r in rows("topics.csv")}
BASES = ("temple", "model:title", "model:memo", "claude:title", "claude:memo")


class Labels(unittest.TestCase):
    def check(self, name, key, records):
        seen = set()
        for r in rows(name):
            k = (r["session_year"], r[key])
            self.assertNotIn(k, seen, f"{name}: {k} twice")
            seen.add(k)
            self.assertIn(k, records, f"{name}: {k} is not in the store")
            self.assertEqual(CODES.get(r["major"]), r["major"], f"{name}: {k} has unknown topic {r['major']}")
            if r["subtopic"]:
                self.assertEqual(CODES.get(r["subtopic"]), r["major"], f"{name}: {k} subtopic {r['subtopic']} is not under {r['major']}")
            self.assertTrue(r["basis"] in BASES or r["basis"].startswith("bill:"), f"{name}: {k} basis {r['basis']}")
            if r["basis"].startswith(("model:", "claude:")):
                float(r["score"])
            if r["basis"].startswith("claude:"):
                self.assertLess(float(r["score"]), 0, f"{name}: {k} Claude may only code what the model is unsure of")
        missing = len(records - seen)
        if missing:
            print(f"\n{name}: {missing} records loaded since the last build; run taxonomy/cap/build_cap.py to add them")

    def test_bills(self):
        have = {tuple(p.split(os.sep)[-2:]) for p in glob.glob(os.path.join(ROOT, "bills", "*", "*.toml"))}
        self.check("bill_topics.csv", "bill_id", {(s, f[:-5]) for s, f in have})

    def test_memos(self):
        have = {tuple(p.split(os.sep)[-2:]) for p in glob.glob(os.path.join(ROOT, "memos", "*", "*.toml"))}
        self.check("memo_topics.csv", "memo_id", {(s, f[:-5]) for s, f in have})

    def test_accuracy_is_recorded(self):
        self.assertTrue(rows("accuracy.csv"))


if __name__ == "__main__":
    unittest.main()

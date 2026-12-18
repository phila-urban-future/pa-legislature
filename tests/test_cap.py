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


class Issues(unittest.TestCase):
    """bill_issues.csv and memo_issues.csv must be exactly what the rules give now: change a rule, rebuild in the same
    commit. Records loaded since the last build are allowed and counted."""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, CAP)
        import build_issues
        cls.B = build_issues
        cls.ids = {r["issue_id"] for r in rows("issues.csv")}

    def check(self, name, sheet, key, text_of, labels):
        import tomllib
        got = {(r["session_year"], r[key]): r for r in rows(name)}
        missing = 0
        for path in glob.glob(os.path.join(ROOT, sheet, "*", "*.toml")):
            with open(path, "rb") as fh:
                rec = tomllib.load(fh)
            k = (rec["session_year"], rec[key])
            if k not in labels:
                missing += 1
                continue
            issues, flags, basis = self.B.tag(text_of(rec), labels[k] or "")
            want = (";".join(issues), ";".join(flags), ";".join(basis))
            have = got.pop(k, None)
            self.assertEqual(want, (have["issues"], have["flags"], have["basis"]) if have else ("", "", ""),
                             f"{name}: {k} is out of date; run taxonomy/cap/build_issues.py")
        self.assertFalse(got, f"{name}: rows for records not in the store: {list(got)[:5]}")
        for r in rows(name):
            for i in filter(None, r["issues"].split(";")):
                self.assertIn(i, self.ids, f"{name}: unknown issue {i}")
        if missing:
            print(f"\n{name}: {missing} records without a CAP label yet; run build_cap.py, then build_issues.py")

    def labels(self, name, key):
        confident = self.B.cap_labels(name, key)
        return {(r["session_year"], r[key]): confident.get((r["session_year"], r[key]), "") for r in rows(name)}

    def test_bills(self):
        self.check("bill_issues.csv", "bills", "bill_id", lambda b: b["title"], self.labels("bill_topics.csv", "bill_id"))

    def test_memos(self):
        self.check("memo_issues.csv", "memos", "memo_id", self.B.memo_text, self.labels("memo_topics.csv", "memo_id"))

    def test_every_issue_has_rules_and_a_name(self):
        self.assertEqual(self.ids, set(self.B.R.ISSUES))


if __name__ == "__main__":
    unittest.main()

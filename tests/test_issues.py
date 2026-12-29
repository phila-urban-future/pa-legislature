"""taxonomy/issues/: the issue rules and the committed files. Needs only the standard library.

Run from the repository root: python -m unittest discover -s tests
"""
import csv
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISSUES = os.path.join(ROOT, "taxonomy", "issues")
sys.path.insert(0, ISSUES)
import build_issues as B  # noqa: E402


def rows(name):
    with open(os.path.join(ISSUES, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Files(unittest.TestCase):
    """bill_issues.csv and memo_issues.csv must be exactly what the rules give now: change a rule, rebuild in the same
    commit. Records loaded since the last build are allowed, up to the number that were, and counted."""

    @classmethod
    def setUpClass(cls):
        cls.ids = {r["issue_id"] for r in rows("issues.csv")}
        cls.built = {(r["sheet"], r["session_year"]): int(r["records"]) for r in rows("built.csv")}

    def check(self, name, sheet, key, text_of):
        got = {(r["session_year"], r[key]): r for r in rows(name)}
        self.assertEqual(len(got), len(rows(name)), f"{name}: a record is listed twice")
        read, untagged = {}, {}
        for rec in B.records(sheet):
            k = (rec["session_year"], rec[key])
            read[k[0]] = read.get(k[0], 0) + 1
            issues, flags = B.tag(text_of(rec))
            have = got.pop(k, None)
            if have is None:
                if issues or flags:
                    untagged.setdefault(k[0], []).append(k[1])
                continue
            self.assertEqual((";".join(issues), ";".join(flags)), (have["issues"], have["flags"]),
                             f"{name}: {k} is out of date; run taxonomy/issues/build_issues.py")
        self.assertFalse(got, f"{name}: rows for records not in the store: {list(got)[:5]}")
        for s, ids in untagged.items():
            new = read[s] - self.built.get((sheet, s), 0)
            self.assertLessEqual(len(ids), new, f"{name}: {s} is missing rows ({ids[:5]}); run taxonomy/issues/build_issues.py")
            print(f"\n{name}: {len(ids)} of the {new} records loaded in {s} since the last build have issues or flags to add")
        for r in rows(name):
            for i in filter(None, r["issues"].split(";")):
                self.assertIn(i, self.ids, f"{name}: unknown issue {i}")
            for i in filter(None, r["flags"].split(";")):
                self.assertIn(i, {*B.R.NEW_ISSUES, "naming"}, f"{name}: unknown flag {i}")

    def test_bills(self):
        self.check("bill_issues.csv", "bills", "bill_id", lambda b: b["title"])

    def test_memos(self):
        self.check("memo_issues.csv", "memos", "memo_id", B.memo_text)

    def test_every_issue_has_rules_and_a_name(self):
        self.assertEqual(self.ids, set(B.R.ISSUES))


class Rules(unittest.TestCase):
    def test_issues_come_from_words(self):
        for text, want in (
            ("A Resolution directing a study of a Statewide housing accelerator.", ["zoning_supply"]),
            ("Expanding the Use and Scope of Specific Plans.", ["zoning_supply"]),
            ("An Act providing for equitable housing recovery.", ["affordable_housing"]),
            ("An Act amending the Manufactured Home Community Rights Act, further providing for damages.", ["landlord_tenant"]),
            ("An Act providing for metropolitan and rural planning organizations.", ["transit", "roads_highways"]),
            ("Permit Information Following a Sheriff\u2019s Sale", ["vacant_blight"]),
            ("Much municipal waste is construction or demolition waste, from construction and demolition sites.", []),
            ("A fund for the demolition of blighted property.", ["vacant_blight"]),
            ("A Resolution recognizing Transit Workers Awareness Day.", []),
        ):
            self.assertEqual(B.tag(text)[0], want, text)

    def test_the_files_owe_nothing_to_other_labels(self):
        """The issues are CC BY 4.0 because they rest on CPUF's own rules. Labels under another license stay out."""
        for name in ("build_issues.py", "issue_rules.py"):
            with open(os.path.join(ISSUES, name), encoding="utf-8") as f:
                text = f.read()
            for word in ("_topics.csv", "claude_labels", "subtopic", '"cap"'):
                self.assertNotIn(word, text, f"{name} reads {word}")


if __name__ == "__main__":
    unittest.main()

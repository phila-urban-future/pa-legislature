"""build_cap.py --new-only: labels new records, leaves the rest alone. Needs scikit-learn only to import the script,
so it is skipped where that is not installed. Uses a stand-in for the model and a small made-up store."""
import csv
import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(ROOT, "taxonomy", "cap")


@unittest.skipUnless(importlib.util.find_spec("sklearn"), "scikit-learn is not installed")
class NewOnly(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, CAP)
        import build_cap
        self.B = build_cap
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        for name, value in (("ROOT", self.root), ("HERE", self.root), ("temple_rows", lambda path: [])):
            p = mock.patch.object(build_cap, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.trained = 0

    def record(self, sheet, key, id_, **extra):
        os.makedirs(os.path.join(self.root, sheet, "2027"), exist_ok=True)
        fields = {"session_year": "2027", key: id_, "title": "t", **extra}
        with open(os.path.join(self.root, sheet, "2027", f"{id_}.toml"), "w") as f:
            f.writelines(f'{k} = "{v}"\n' for k, v in fields.items())

    def labels(self, bills, memos):
        self.B.write("bill_topics.csv", self.B.BILL_HEADER, bills)
        self.B.write("memo_topics.csv", self.B.MEMO_HEADER, memos)

    def run_it(self):
        def labeler(rows, codes):
            self.trained += 1
            return lambda texts: [("10", "1001", "0.50") for _ in texts]
        return self.B.add_new({"10": "10", "1001": "10"}, None, labeler)

    def rows(self, name):
        with open(os.path.join(self.root, name)) as f:
            return list(csv.reader(f))[1:]

    def test_labels_only_what_is_new(self):
        self.record("memos", "memo_id", "1")
        self.record("memos", "memo_id", "2")
        old = ["2027", "1", "14", "1402", "model:memo", "0.11"]
        self.labels([], [old])
        self.assertEqual(self.run_it(), (0, 1))
        self.assertEqual(self.rows("memo_topics.csv"), [old, ["2027", "2", "10", "1001", "model:memo", "0.50"]])

    def test_nothing_new_does_not_train(self):
        self.record("memos", "memo_id", "1")
        self.labels([], [["2027", "1", "14", "1402", "model:memo", "0.11"]])
        self.assertEqual(self.run_it(), (0, 0))
        self.assertEqual(self.trained, 0)

    def test_introduced_memo_takes_its_bills_label(self):
        self.record("bills", "bill_id", "hb1")
        self.record("memos", "memo_id", "1", introduced_as="hb1")
        self.labels([], [["2027", "1", "14", "1402", "model:memo", "0.11"]])
        self.assertEqual(self.run_it(), (1, 0))
        self.assertEqual(self.rows("bill_topics.csv"), [["2027", "hb1", "10", "1001", "model:title", "0.50"]])
        self.assertEqual(self.rows("memo_topics.csv"), [["2027", "1", "10", "1001", "bill:hb1", "0.50"]])

    def test_drops_rows_whose_record_is_gone(self):
        self.record("memos", "memo_id", "1")
        keep = ["2027", "1", "14", "1402", "model:memo", "0.11"]
        self.labels([], [keep, ["2027", "9", "14", "1402", "model:memo", "0.11"]])
        self.run_it()
        self.assertEqual(self.rows("memo_topics.csv"), [keep])


if __name__ == "__main__":
    unittest.main()

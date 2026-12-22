"""scripts/refresh.py: the scheduled refresh of the current session's bills.

Run from the repository root: python -m unittest discover -s tests
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import refresh as F  # noqa: E402


def bill_xml(number=1, sponsors=(("BROWN", "H", "1"),), actions=1, special="0", year="2027"):
    s = "".join(f'<sponsor sequenceNumber="{i}" party="D" body="{b}" districtNumber="{d}">{n}</sponsor>'
                for i, (n, b, d) in enumerate(sponsors, 1))
    a = "".join(f'<action sequence="{i}" actionChamber="H"><verb>Referred to</verb>'
                f'<fullAction>Referred to X, Jan. {i}, {year}</fullAction><date>01/{i:02d}/{year[2:]}</date></action>'
                for i in range(1, actions + 1))
    return (f'<bill><sessionYear>{year}</sessionYear><session>{special}</session><body>H</body>'
            f'<type description="House Bill">B</type><number>{number}</number><shortTitle>An Act.</shortTitle>'
            f'<sponsors>{s}</sponsors><printersNumberHistory/><actionHistory>{a}</actionHistory></bill>')


def export(*bills, total=None):
    total = len(bills) if total is None else total
    return f'<historyExport totalDocuments="{total}">{"".join(bills)}</historyExport>'.encode()


def zipped(xml):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("history.xml", xml)
    return b.getvalue()


def member(mid, name, district, year="2027", chamber="house"):
    return (f'member_id = "{mid}"\nfull_name = "{name}"\npalegis_names = ["{name}"]\n'
            f'[[terms]]\nchamber = "{chamber}"\ndistrict = "{district}"\nsession_year = "{year}"\n')


class Store(unittest.TestCase):
    """A scratch repository: members/, bills/<session>/ and an export on disk."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.out = self.root / "build" / "ndjson"
        (self.root / "members").mkdir()
        self.put("members/brown.toml", member("brown", "Amen Brown", "1"))
        quiet = contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())
        for q in quiet:
            q.__enter__()
            self.addCleanup(q.__exit__, None, None, None)

    def put(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def committed(self, bid="hb1", actions=1, extra=""):
        rows = "".join(f'[[actions]]\nseq = {i}\naction = "x"\nfull_action = "x"\n' for i in range(1, actions + 1))
        self.put(f"bills/2027/{bid}.toml", f'bill_id = "{bid}"\nsession_year = "2027"\n{extra}{rows}')

    def build(self, xml, **kw):
        p = self.root / "h.xml"
        p.write_bytes(xml)
        kw.setdefault("roster", lambda session: self.fail("the roster was fetched"))
        return F.build("2027", [p], self.out, root=self.root, today="2027-02-01", **kw)

    def rows(self, name="bills"):
        p = self.out / f"{name}.ndjson"
        return {r.get("bill_id") or r["member_id"]: r for r in map(json.loads, p.read_text().splitlines())} \
            if p.exists() else None


class Build(Store):
    def test_a_new_bill_is_stamped_and_matched_to_the_seated_member(self):
        self.build(export(bill_xml()))
        r = self.rows()["hb1"]
        self.assertEqual((r["first_seen"], r["prime_sponsor"], r["outcome"]), ("2027-02-01", "brown", "pending"))
        # only the printed name is added to the member; the seat and id are untouched
        self.assertEqual(self.rows("members")["brown"]["palegis_names"], ["Amen Brown", "BROWN"])
        self.assertEqual(len(self.rows("members")["brown"]["terms"]), 1)

    def test_roll_calls_and_first_seen_are_carried_over(self):
        self.committed(extra='first_seen = "2027-01-09"\n[[roll_calls]]\ntally = "1-0"\n')
        self.build(export(bill_xml(actions=2)))
        r = self.rows()["hb1"]
        self.assertEqual((r["first_seen"], r["roll_calls"]), ("2027-01-09", [{"tally": "1-0"}]))

    def test_an_older_record_without_first_seen_is_not_stamped(self):
        self.committed()
        self.build(export(bill_xml()))
        self.assertNotIn("first_seen", self.rows()["hb1"])

    def test_a_wrong_document_count_stops_the_run(self):
        with self.assertRaisesRegex(SystemExit, "documents"):
            self.build(export(bill_xml(), total=2))
        self.assertIsNone(self.rows())

    def test_losing_actions_or_a_bill_stops_the_run_unless_allowed(self):
        self.committed(actions=2)
        self.committed("hb2")
        with self.assertRaisesRegex(SystemExit, "history guard: 2"):
            self.build(export(bill_xml(actions=1)))
        self.assertIsNone(self.rows())
        self.build(export(bill_xml(actions=1)), allow_loss="palegis withdrew them")
        self.assertEqual(list(self.rows()), ["hb1"])

    def test_a_moved_first_seen_is_a_problem(self):
        old = {"hb1": {"first_seen": "2027-01-09"}}
        self.assertEqual(F.history_problems({"hb1": {"first_seen": "2027-02-01"}}, old),
                         ([], ["hb1: first_seen 2027-01-09 -> 2027-02-01"]))

    def test_no_files_writes_nothing_and_removes_stale_output(self):
        self.put("build/ndjson/bills.ndjson", "{}\n")
        self.assertEqual(F.build("2027", [], self.out, root=self.root), 0)
        self.assertIsNone(self.rows())

    def test_only_administrative_documents_so_far_writes_nothing(self):
        xml = export(bill_xml().replace(">B</type>", ">DR</type>"))
        self.assertEqual(self.build(xml), 0)
        self.assertIsNone(self.rows())

    def test_another_sessions_export_stops_the_run(self):
        with self.assertRaisesRegex(SystemExit, "holds bills of"):
            self.build(export(bill_xml(year="2025")), roster=lambda s: [])

    def test_a_special_election_winner_is_seated_from_the_roster(self):
        seat = {"chamber": "house", "district": "2", "full_name": "Jo Brown", "party": "D",
                "palegis_bio_id": "9", "session_year": "2027"}
        self.build(export(bill_xml(sponsors=(("J. BROWN", "H", "2"),))), roster=lambda session: [seat])
        self.assertEqual(self.rows()["hb1"]["prime_sponsor"], "brown_jo")     # "brown" belongs to someone else
        m = self.rows("members")["brown_jo"]
        self.assertEqual((m["terms"][0]["district"], m["palegis_names"]), ("2", ["J. BROWN", "Jo Brown"]))

    def test_a_sponsor_nobody_matches_stops_the_run(self):
        with self.assertRaisesRegex(SystemExit, "NOBODY"):
            self.build(export(bill_xml(sponsors=(("NOBODY", "H", "3"),))), roster=lambda session: [])
        self.assertIsNone(self.rows())


class Fetch(Store):
    def fetch(self, *bodies):
        it = iter(bodies)
        return F.fetch("2027", self.root / "history", get=lambda url: next(it), root=self.root)

    def test_a_session_file_that_does_not_exist_or_is_empty_is_nothing_to_do(self):
        for body in (None, b"", zipped(b""), zipped(export())):
            self.assertEqual(self.fetch(body), [], body)

    def test_but_not_once_bills_from_it_are_committed(self):
        self.committed()
        for body in (None, b"", zipped(export())):
            with self.assertRaisesRegex(SystemExit, "holds bills"):
                self.fetch(body)

    def test_the_regular_and_special_session_files_are_saved(self):
        xml = export(bill_xml())
        self.assertEqual([p.name for p in self.fetch(zipped(xml), zipped(xml), None)], ["2027_0.xml", "2027_1.xml"])

    def test_a_page_instead_of_a_zip_stops_the_run(self):
        with self.assertRaisesRegex(SystemExit, "did not send a ZIP"):
            self.fetch(b"<html>checking your browser</html>")


if __name__ == "__main__":
    unittest.main()

"""harvester/meetings.py: reading palegis's committee archive and schedule, and what a run does to the record.

The archive rows and the schedule feed are copies of real pages fetched 2026-12-23. No standing committee was on the
schedule that day, so the committee entries in ENTRY are made up in the feed's own layout."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "harvester"))
import meetings as M  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures")
NAMES = {("house", "transportation"): 38, ("house", "judiciary"): 60, ("senate", "transportation"): 19,
         ("house", "tourism recreation and economic development"): 55}
NOW, LATER = "2027-01-11T15:00:00Z", "2027-01-12T15:00:00Z"
ICS = "BEGIN:VCALENDAR\nEND:VCALENDAR"
ENTRY = """<rss xmlns:parss="https://www.legis.state.pa.us/RSS"><channel><item>
<description>{what} - Room 515 Irvis Office Building Harrisburg, PA</description>
<parss:MeetingDate>01/20/2027</parss:MeetingDate><parss:MeetingTime>{time}</parss:MeetingTime>
<parss:Location>Room 515 Irvis Office Building Harrisburg, PA</parss:Location><parss:Committee>{who}</parss:Committee><parss:Bills/>
</item></channel></rss>"""


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as fh:
        return fh.read()


def entry(what="Voting meeting on HB 12, 40 and SB 3", time="10:00 AM", who="TRANSPORTATION"):
    return M.parse_schedule(ENTRY.format(what=what, time=time, who=who), "house", NAMES)[0]


def archived(**kw):
    return {"meeting_id": "6000", "session_year": "2027", "chamber": "house", "committees": [{"chamber": "house", "code": 38}],
            "date": "2027-01-20", "time": "10:00 AM", "kind": "voting", "status": "scheduled",
            "url": "https://www.palegis.us/house/committees/meeting-archive?MeetingId=6000", **kw}


class Archive(unittest.TestCase):
    def test_joint_house_meeting(self):
        joint, chair = M.parse_archive(fixture("house_meeting_archive_rows.html"), "house")
        self.assertEqual([c["code"] for c in joint["committees"]], [60, 38])
        self.assertEqual((joint["date"], joint["time"], joint["kind"], joint["session_year"]), ("2026-09-28", "9:00 AM", "informational", "2025"))
        self.assertEqual(joint["location"], "Room 140, Main Capitol")
        self.assertIn("Flock cameras", joint["summary"])
        # "Call of Chair" sits where a clock time does, under a different icon.
        self.assertEqual(chair["time"], "Call of Chair")

    def test_senate_cancellation_and_bills(self):
        off, votes = M.parse_archive(fixture("senate_meeting_archive_rows.html"), "senate")
        self.assertEqual((off["status"], off["description"], off["kind"]), ("canceled", "(public hearing on aviation investment and reform)", "hearing"))
        self.assertEqual(votes["bills"], ["sb1466", "sb1476", "hb71", "hb593", "hb2336", "hb2437"])
        self.assertEqual(votes["kind"], "voting")

    def test_a_changed_page_stops_the_run(self):
        with self.assertRaises(ValueError):
            M.parse_archive('<div class="row border-bottom py-3 meetingRow" data-date="2026-01-01">', "house")


class Blocked(unittest.TestCase):
    """A block or outage page sent as a normal answer must stop the run, not read as "no meetings"."""
    PAGE = "<html><title>Access Denied</title><body>Checking your browser</body></html>"

    def test_archive(self):
        with self.assertRaises(ValueError):
            M.parse_archive(self.PAGE, "house")
        self.assertEqual(M.parse_archive("<p>No results found</p>", "house"), [])

    def test_schedule(self):
        with self.assertRaises(ValueError):
            M.parse_schedule(self.PAGE, "house", {})
        self.assertEqual(M.parse_schedule("<rss><channel/></rss>", "house", {}), ([], []))


class Notices(unittest.TestCase):
    def test_bills_named(self):
        for said, bills in [
            ("Voting meeting on HB 297 , SB 1217, HR 617 , and any other business", ["hb297", "sb1217", "hr617"]),
            ("(to consider Senate Bills No. 1466 and 1476 ; and House Bills No. 71 , 593 and 2437 )", ["sb1466", "sb1476", "hb71", "hb593", "hb2437"]),
            ("(meeting to consider Senate Bill No. 62 , 345 and 815 : and House Bill No. 96 )", ["sb62", "sb345", "sb815", "hb96"]),
            ("(to consider Senate Resolution No. 0211 )", ["sr211"]),
            ("Public hearing on House Bill 505 and Act 129 of 2008", ["hb505"]),
            ("Hearing on HB 5 and 10 a.m. tour", ["hb5"]),
            ("Public Budget Hearing - Department of Transportation", []),
        ]:
            self.assertEqual(M.bills_named(said), bills, said)

    def test_status(self):
        self.assertEqual(M.split_status("(a hearing)|C A N C E L E D"), ("(a hearing)", "canceled"))
        self.assertEqual(M.split_status("(a hearing) | POSTPONED"), ("(a hearing)", "postponed"))
        self.assertEqual(M.split_status("Hearing on canceled train service"), ("Hearing on canceled train service", "scheduled"))


class Schedule(unittest.TestCase):
    def test_real_feed_lists_only_other_bodies(self):
        found, others = M.parse_schedule(fixture("house_committee_schedule.xml"), "house", NAMES)
        self.assertEqual(found, [])
        self.assertIn("CENTER FOR RURAL PENNSYLVANIA", others)

    def test_committee_entry(self):
        (r,) = entry()
        self.assertEqual((r["date"], r["session_year"], r["bills"]), ("2027-01-20", "2027", ["hb12", "hb40", "sb3"]))
        self.assertEqual(r["description"], "Voting meeting on HB 12, 40 and SB 3")

    def test_joint_and_long_names(self):
        code = lambda who: [c["code"] for c in M.find_committees(who, "house", NAMES)]
        self.assertEqual(code("TOURISM, RECREATION & ECONOMIC DEVELOPMENT"), [55])
        self.assertEqual(code("JUDICIARY AND TRANSPORTATION"), [60, 38])
        self.assertEqual(code("HOUSE JUDICIARY|HOUSE TRANSPORTATION"), [60, 38])
        self.assertEqual(M.find_committees("HOUSE TRANSPORTATION AND SENATE TRANSPORTATION", "house", NAMES),
                         [{"chamber": "house", "code": 38}, {"chamber": "senate", "code": 19}])
        self.assertEqual(code("CENTER FOR RURAL PENNSYLVANIA"), [])


class Record(unittest.TestCase):
    def seen(self):
        records = {}
        M.merge(records, entry(), NOW, ahead=True)
        return records

    def test_first_sighting_and_a_quiet_rerun(self):
        records = self.seen()
        (key,) = records
        self.assertEqual((key, records[key]["first_seen_utc"]), ("2027-01-20-house-38", NOW))
        before = dict(records[key])
        M.merge(records, entry(), LATER, ahead=True)
        self.assertEqual(records, {key: before})

    def test_new_time(self):
        records = self.seen()
        M.merge(records, entry(time="1:00 PM"), LATER, ahead=True)
        (r,) = records.values()
        self.assertEqual((r["time"], r["previous_time"], r["changed_utc"]), ("1:00 PM", "10:00 AM", LATER))

    def test_canceled_on_the_schedule(self):
        records = self.seen()
        M.merge(records, entry(what="Voting meeting on HB 12 | C A N C E L E D"), LATER, ahead=True)
        (r,) = records.values()
        self.assertEqual((r["status"], r["changed_utc"]), ("canceled", LATER))

    def test_archive_entry_keeps_the_key(self):
        records = self.seen()
        M.merge(records, [archived(summary="Testimony.")], LATER, ahead=False)
        (key,) = records
        self.assertEqual((key, records[key]["meeting_id"], records[key]["first_seen_utc"]), ("2027-01-20-house-38", "6000", NOW))
        self.assertNotIn("changed_utc", records[key])
        M.merge(records, entry(), LATER, ahead=True)  # still on the schedule: one meeting, not two
        self.assertEqual(len(records), 1)

    def test_two_meetings_in_a_day(self):
        records = self.seen()
        M.merge(records, [archived(), archived(meeting_id="6001", time="Call of Chair")], LATER, ahead=False)
        self.assertEqual({k: r["meeting_id"] for k, r in records.items()}, {"2027-01-20-house-38": "6000", "2027-01-20-house-38.2": "6001"})

    def test_taken_off_the_schedule(self):
        records = self.seen()
        self.assertEqual(M.mark_removed(records, [], "house", "<html>error</html>", LATER), [])       # no calendar to confirm with
        self.assertEqual(M.mark_removed(records, [], "house", ICS + "DTSTART:20270120", LATER), [])   # still in the calendar
        self.assertEqual(M.mark_removed(records, entry(), "house", ICS, LATER), [])                   # still in the feed
        self.assertEqual(M.mark_removed(records, [], "house", ICS, "2027-01-20T15:00:00Z"), [])       # its own day: being held
        self.assertEqual(M.mark_removed(records, [], "house", ICS, LATER), ["2027-01-20-house-38"])
        M.merge(records, entry(), "2027-01-13T15:00:00Z", ahead=True)                                 # and put back
        self.assertEqual(records["2027-01-20-house-38"]["status"], "scheduled")


if __name__ == "__main__":
    unittest.main()

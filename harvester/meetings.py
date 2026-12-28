"""Harvest House and Senate committee meetings from palegis.us into NDJSON for the meetings sheet.

    python3 harvester/meetings.py [--sessions 2025,2027] [--full] [--out build/ndjson]

Two sources, both official:

schedule   /<chamber>/rss/committee/schedule lists what is coming up, with the date, time, room and
           committee in their own fields. This is the only notice before a meeting.
archives   /<chamber>/committees/committee-archives/archive-results lists meetings with palegis's
           MeetingId, the bills linked, cancellations marked, and a summary for some hearings.

An ordinary run reads each chamber's schedule and the newest 250 archive entries of the year, six requests.
--full asks for the archives of every year of the sessions one committee at a time, because palegis
shows at most 250 results per search; use it once per session to load the back record.

Every record already committed is kept and updated, so a run never drops a meeting. One the schedule
stops listing before its date becomes status "removed"; the iCalendar file is checked too, so one bad
feed cannot do that.

Standard library only (Python 3.11+).
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import sys
import time
import tomllib
import urllib.parse
import xml.etree.ElementTree as ET

from memos import BASE, CHAMBERS, EASTERN, ROOT, get

PARSS = "{https://www.legis.state.pa.us/RSS}"
CAP = 250  # palegis shows no more than this many results for one search


def session_of(date: str) -> str:
    """The year the session began: 2026-10-19 is in the session that began in 2025."""
    y = int(date[:4])
    return str(y if y % 2 else y - 1)


def text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\xa0", " ")).strip()


def iso(mdy: str) -> str:
    return dt.datetime.strptime(mdy.strip(), "%m/%d/%Y").date().isoformat()


# ---------------------------------------------------------------- reading a notice

OFF = [(r"c\s*a\s*n\s*c\s*e\s*l{1,2}\s*(?:l\s*)?e\s*d", "canceled"), (r"p\s*o\s*s\s*t\s*p\s*o\s*n\s*e\s*d", "postponed")]


def split_status(description: str) -> tuple[str, str]:
    """(description without the notice, status). palegis marks one "...)| C A N C E L E D" at the end."""
    for pattern, status in OFF:
        m = re.search(rf"\s*(?:\||^)\s*\W*{pattern}\W*$", description, re.I)
        if m:
            return description[:m.start()].strip(), status
    return description, "scheduled"


def kind_of(description: str) -> str:
    d = description.lower()
    if "voting meeting" in d:
        return "voting"
    if re.search(r"\bhearings?\b", d):
        return "hearing"
    if re.search(r"\binformational\b", d):
        return "informational"
    if re.search(r"\bto consider\b", d):
        return "voting"
    return "other"


WORDS = {"house bill": "hb", "senate bill": "sb", "house resolution": "hr", "senate resolution": "sr"}
MENTION = re.compile(
    r"\b(?P<kind>HB|SB|HR|SR|(?:House|Senate) (?:Bill|Resolution)s?)\.?\s*(?:Nos?\.)?\s*"
    r"(?P<nums>\d{1,4}\b(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s*&\s*)\d{1,4}\b(?!\s*[ap]\.?m\b|:\d))*)", re.I)


def bills_named(description: str) -> list[str]:
    """bill_ids in a notice, in order: "HB 297, SB 1217" and "Senate Bills No. 1466 and 1476" both."""
    out = []
    for m in MENTION.finditer(description):
        k = m["kind"].lower()
        prefix = k if len(k) == 2 else WORDS[k.rstrip("s")]
        out += [f"{prefix}{int(n)}" for n in re.findall(r"\d+", m["nums"])]
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- committees

def norm(name: str) -> str:
    return re.sub(r"[^a-z]+", " ", name.lower().replace("&", " and ")).strip()


def committee_names() -> dict[tuple[str, str], int]:
    """(chamber, normalized name) -> code, for every name a committee has had."""
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "committees", "*", "*.toml"))):
        with open(f, "rb") as fh:
            c = tomllib.load(fh)
        for s in c["sessions"]:
            out[(c["chamber"], norm(s["name"]))] = c["code"]
    return out


def find_committees(printed: str, chamber: str, names: dict) -> list[dict]:
    """The committees a schedule entry names, or [] for a body that is not one (a commission, a caucus).
    A joint meeting may be split by "|" or "and"; "and" is also inside names, so whole names are tried first."""
    def one(s: str) -> dict | None:
        s = norm(s)
        m = re.match(r"(house|senate)\s+(.+)", s)
        where, name = (m[1], m[2]) if m else (chamber, s)
        name = re.sub(r"\s+committee$", "", name)
        code = names.get((where, name))
        return {"chamber": where, "code": code} if code else None

    def many(s: str) -> list[dict]:
        hit = one(s)
        if hit:
            return [hit]
        for m in re.finditer(r"\s+(?:and|&)\s+|\s*[|;/]\s*", s, re.I):
            left = one(s[:m.start()])
            rest = many(s[m.end():]) if left else []
            if rest:
                return [left, *rest]
        return []
    return many(printed)


# ---------------------------------------------------------------- the two sources

ROW = re.compile(r'(?=<div class="row [^"]*meetingRow")')


def parse_archive(page: str, chamber: str) -> list[dict]:
    """Every meeting in a page of archive results. A page with none has to say so: a block or outage page doesn't."""
    out = []
    if not ROW.search(page) and "no results found" not in page.lower():
        raise ValueError(f"{chamber} archive: no meetings, and the page doesn't say there are none; "
                         "palegis may be blocking this, or the page format may have changed")
    for row in ROW.split(page)[1:]:
        mid = re.search(r"MeetingId=(\d+)", row)
        date = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', row)
        codes = re.findall(r"href=['\"]/(house|senate)/committees/(\d+)/", row)
        if not (mid and date and codes):
            raise ValueError(f"{chamber} archive: a row without an id, date or committee; the page format may have changed")
        # The second line of the first column: a clock time, "Call of Chair" or "Off the Floor".
        when = re.search(r"</i>\s*\d{1,2}/\d{1,2}/\d{4}\s*</div>\s*<div>\s*<i[^>]*></i>(.*?)</div>", row, re.S)
        block = lambda title: re.search(rf'title="{title}"[^>]*></i></div>\s*<div class="[^"]*">(.*?)</div>', row, re.S)
        desc, place, summary = block("Meeting Description"), block("Meeting Location"), block("Transcript Summary")
        description, status = split_status(text(desc[1]) if desc else "")
        session = session_of(date[1])
        # Bills palegis links, plus any it names without a link (about one hearing notice in fifty).
        linked = [f"{b[:2].lower()}{int(b[2:])}" for s, b in re.findall(r"/legislation/bills/(\d{4})/((?:hb|sb|hr|sr)\d+)['\"]", desc[1] if desc else "", re.I)
                  if s == session]
        path = re.search(r'href="(/[^"]*MeetingId=\d+)"', row)
        out.append(tidy({
            "meeting_id": mid[1], "session_year": session, "chamber": chamber,
            "committees": unique({"chamber": c, "code": int(n)} for c, n in codes),
            "date": date[1], "time": text(when[1]) if when else "", "location": text(place[1]) if place else "",
            "kind": kind_of(description), "status": status, "description": description,
            "summary": text(summary[1]) if summary else "", "bills": list(dict.fromkeys(linked + bills_named(description))),
            "url": BASE + html.unescape(path[1]),
        }))
    return out


def parse_schedule(xml: str, chamber: str, names: dict) -> tuple[list[dict], list[str]]:
    """(meetings, bodies that are not committees). The feed also lists state commissions and centers."""
    out, others = [], []
    root = ET.fromstring(xml.encode("utf-8"))
    if root.tag != "rss":
        raise ValueError(f"{chamber} schedule: palegis sent <{root.tag}>, not a feed")
    for item in root.iter("item"):
        field = lambda k: text(item.findtext(PARSS + k) or "")
        body, date, location = field("Committee"), iso(field("MeetingDate")), field("Location")
        committees = find_committees(body, chamber, names)
        if not committees:
            others.append(body)
            continue
        # <description> is "what it is for - where".
        description = text(item.findtext("description") or "")
        if location and description.endswith(location):
            description = description[:-len(location)].rstrip(" -")
        description, status = split_status(description)
        out.append(tidy({
            "session_year": session_of(date), "chamber": chamber, "committees": committees, "date": date,
            "time": field("MeetingTime"), "location": location, "kind": kind_of(description), "status": status,
            "description": description, "bills": bills_named(f"{description} {field('Bills')}"),
            "url": f"{BASE}/{chamber}/committees/meeting-schedule",
        }))
    return out, others


def unique(items) -> list:
    out = []
    for i in items:
        if i not in out:
            out.append(i)
    return out


def tidy(r: dict) -> dict:
    return {k: v for k, v in r.items() if v not in ("", None, [])}


# ---------------------------------------------------------------- merging into the record

def same_meeting(r: dict) -> tuple:
    return (r["date"], r["chamber"], tuple((c["chamber"], c["code"]) for c in sorted(r["committees"], key=lambda c: (c["chamber"], c["code"]))))


def new_key(r: dict, taken: dict) -> str:
    stem = f"{r['date']}-{r['chamber']}-" + "-".join(str(n) for n in sorted({c["code"] for c in r["committees"]}))
    n, key = 1, stem
    while key in taken:
        n += 1
        key = f"{stem}.{n}"
    return key


def match(r: dict, records: dict[str, dict]) -> str | None:
    """The key of the record this is, if we have it: the same MeetingId, or the same committees that day."""
    if r.get("meeting_id"):
        for k, old in records.items():
            if old.get("meeting_id") == r["meeting_id"]:
                return k
    # A schedule entry has no id, so it may match a record the archive has filled in. Two entries
    # that both have ids are two meetings.
    pool = [k for k, old in records.items() if same_meeting(old) == same_meeting(r)
            and not (r.get("meeting_id") and old.get("meeting_id"))]
    timed = [k for k in pool if records[k].get("time", "").lower() == r.get("time", "").lower()]
    if timed:
        return timed[0]
    return pool[0] if len(pool) == 1 else None


def merge(records: dict[str, dict], found: list[dict], now: str, ahead: bool) -> None:
    """Put `found` into `records`. `ahead` is True for the schedule, whose sightings are dated. Two meetings of
    one committee on one day are told apart by time, so a source's own entries are never merged together."""
    used = set()
    for r in found:
        key = match(r, {k: v for k, v in records.items() if k not in used})
        old = records.get(key) if key else None
        if old is None:
            key = new_key(r, records)
            rec = {"meeting_key": key, **r}
        else:
            # The archive is the fuller source: once it has the meeting, a schedule entry only changes its status.
            rec = {**old, **({"status": r["status"]} if ahead and old.get("meeting_id") else r)}
            retimed = old.get("time") and rec.get("time") and old["time"].lower() != rec["time"].lower()
            if retimed and old.get("first_seen_utc"):
                rec["previous_time"] = old["time"]
            if old["status"] != rec["status"] or (retimed and old.get("first_seen_utc")):
                rec["changed_utc"] = now
        if ahead and session_day(now) <= rec["date"]:
            rec.setdefault("first_seen_utc", now)
        records[key] = rec
        used.add(key)


def session_day(now: str) -> str:
    """The Eastern date of a UTC timestamp."""
    return dt.datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(EASTERN).date().isoformat()


def mark_removed(records: dict[str, dict], scheduled: list[dict], chamber: str, ics: str, now: str) -> list[str]:
    """Upcoming meetings of this chamber that neither the schedule nor the iCalendar file lists any more."""
    today, listed = session_day(now), {same_meeting(r) for r in scheduled}
    if "BEGIN:VCALENDAR" not in ics:
        return []
    gone = []
    for k, r in records.items():
        if (r["chamber"] == chamber and r["date"] > today and r.get("first_seen_utc") and not r.get("meeting_id")
                and r["status"] != "removed" and same_meeting(r) not in listed and r["date"].replace("-", "") not in ics):
            r["status"], r["changed_utc"] = "removed", now
            gone.append(k)
    return gone


def committed(sessions: list[str]) -> dict[str, dict]:
    out = {}
    for s in sessions:
        for f in glob.glob(os.path.join(ROOT, "meetings", s, "*.toml")):
            with open(f, "rb") as fh:
                r = tomllib.load(fh)
            out[r["meeting_key"]] = r
    return out


# ---------------------------------------------------------------- run

def archive_urls(chamber: str, year: int, full: bool, delay: float) -> list[str]:
    base = f"{BASE}/{chamber}/committees/committee-archives"
    if not full:
        return [f"{base}/archive-results?year={year}&keyword="]
    page = get(f"{base}?year={year}")
    time.sleep(delay)
    select = re.search(r'<select[^>]*id="committee-select"[^>]*name="(\w+)".*?</select>', page, re.S)
    if not select:
        raise ValueError(f"{chamber} {year}: no committee list on the archives page")
    values = [html.unescape(v) for v in re.findall(r'<option value="([^"]+)"', select[0])]
    return [f"{base}/archive-results?" + urllib.parse.urlencode({"year": year, "chamber": chamber[0].upper(), select[1]: v}) for v in values]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sessions", default="", help="years the sessions began, e.g. 2025,2027; default: the session of today and of 30 days ahead")
    ap.add_argument("--full", action="store_true", help="every committee's archive for every year of the sessions")
    ap.add_argument("--delay", type=float, default=1.0)
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "ndjson"))
    a = ap.parse_args()
    utc = dt.datetime.now(dt.timezone.utc)
    now, today = utc.strftime("%Y-%m-%dT%H:%M:%SZ"), utc.astimezone(EASTERN).date()
    sessions = sorted({s for s in a.sessions.split(",") if s}
                      or {session_of(today.isoformat()), session_of((today + dt.timedelta(days=30)).isoformat())})
    records, names = committed(sessions), committee_names()
    had = len(records)

    # The archive first, so the schedule can tell a meeting already filed from a new one.
    years = ([y for s in sessions for y in (int(s), int(s) + 1) if y <= today.year] if a.full else [today.year])
    for chamber in CHAMBERS:
        rows: dict[str, dict] = {}
        for year in years:
            for url in archive_urls(chamber, year, a.full, a.delay):
                found = parse_archive(get(url), chamber)
                if a.full and len(found) >= CAP:
                    print(f"::warning::{url} hit palegis's {CAP}-result limit; some meetings are missing", file=sys.stderr)
                rows.update({r["meeting_id"]: r for r in found})
                time.sleep(a.delay)
        kept = sorted((r for r in rows.values() if r["session_year"] in sessions), key=lambda r: (r["date"], int(r["meeting_id"])))
        merge(records, kept, now, ahead=False)
        print(f"{chamber} archive: {len(kept)} meetings", file=sys.stderr)

        scheduled, others = parse_schedule(get(f"{BASE}/{chamber}/rss/committee/schedule"), chamber, names)
        time.sleep(a.delay)
        ics = get(f"{BASE}/{chamber}/committees/webcalendar")
        time.sleep(a.delay)
        # The feed keeps past entries for weeks; the archive covers those.
        ahead = [r for r in scheduled if r["date"] >= today.isoformat() and r["session_year"] in sessions]
        merge(records, ahead, now, ahead=True)
        gone = mark_removed(records, scheduled, chamber, ics, now)
        print(f"{chamber} schedule: {len(ahead)} coming up, {len(gone)} taken off"
              + (f"; not committees: {', '.join(sorted(set(others)))}" if others else ""), file=sys.stderr)

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "meetings.ndjson"), "w", encoding="utf-8") as fh:
        for k in sorted(records):
            fh.write(json.dumps(records[k], ensure_ascii=False, sort_keys=True) + "\n")
    print(f"meetings: {len(records)} records ({had} already committed)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

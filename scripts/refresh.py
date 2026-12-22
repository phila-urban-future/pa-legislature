"""Refresh the current session's bills from palegis's Bill History export.

    python scripts/refresh.py fetch --session 2027
    python scripts/refresh.py build --session 2027
    python scripts/load.py build/ndjson --partitions 2027
    python taxonomy/build_areas.py

fetch
    Downloads the session's Bill History ZIP (the regular session, then any special sessions) into
    build/history/<session>/. A session file palegis hasn't published yet, or an empty one, is not an
    error until this repository holds bills from it.

build
    Writes build/ndjson/bills.ndjson (and members.ndjson when a sponsor adds to a member record) for
    scripts/load.py. It starts from the committed records, so a load keeps what the export doesn't have:
    roll calls, each bill's first_seen, and members' other terms. It stops, writing nothing, if a
    committed bill is missing from the export or has fewer actions there, or if a first_seen would move.
    ALLOW_HISTORY_LOSS="<reason>" lets the first two through for one run.

Standard library only (Python 3.11+). The workflow is .github/workflows/bills.yml.
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import sys
import time
import tomllib
import urllib.error
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "harvester"))
import import_palegis as I  # noqa: E402
import roster as R  # noqa: E402

URL = "https://www.palegis.us/data/file?documentType=BillHistoryData&session={session}_{special}"
EASTERN = ZoneInfo("America/New_York")
MAX_XML_BYTES = 200_000_000
UNMATCHED = "?"   # stands in for a member_id until every sponsor is matched; never written out


# ---------------------------------------------------------------------- fetch

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download(url: str) -> bytes | None:
    """The response body, or None if palegis has no such file (it redirects to /404). Anything else raises."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": R.UA})
    for attempt in range(3):
        try:
            with opener.open(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            location = e.headers.get("Location", "")
            if e.code == 404 or (e.code in (301, 302) and location.rstrip("/").endswith("/404")):
                return None
            err = f"HTTP {e.code} {location}".strip()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = str(e)
        if attempt < 2:
            time.sleep(20 * (attempt + 1))
    raise SystemExit(f"{url}: {err}")


def unpack(body: bytes) -> bytes | None:
    """The XML inside a Bill History ZIP, or None if it holds no documents yet."""
    if not body:
        return None
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".xml")]
            if not names and not z.namelist():
                return None
            if len(names) != 1:
                raise SystemExit(f"expected one XML file in the ZIP, found {z.namelist()}")
            if z.getinfo(names[0]).file_size > MAX_XML_BYTES:
                raise SystemExit(f"{names[0]} is larger than {MAX_XML_BYTES:,} bytes")
            xml = z.read(names[0])
    except zipfile.BadZipFile:
        raise SystemExit(f"palegis did not send a ZIP: it starts {body[:80]!r}")
    if not xml.strip():
        return None
    root = ET.fromstring(xml)
    if root.get("totalDocuments") == "0" and root.find(".//bill") is None:
        return None
    return xml


def committed_bills(session: str, root: Path = ROOT) -> dict[str, dict]:
    out = {}
    for f in sorted((root / "bills" / session).glob("*.toml")):
        r = tomllib.loads(f.read_text(encoding="utf-8"))
        out[r["bill_id"]] = r
    return out


def fetch(session: str, out: Path, get=download, root: Path = ROOT) -> list[Path]:
    """Save the session's XML files. An empty list means palegis has nothing for the session yet."""
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.xml"):
        old.unlink()
    have = committed_bills(session, root).values()
    held = {r.get("special_session", 0) for r in have}
    paths = []
    for special in range(10):
        body = get(URL.format(session=session, special=special))
        xml = None if body is None else unpack(body)
        if xml is None:
            what = f"the {session} session {special} file is " + ("not published" if body is None else "empty")
            if special in held:
                raise SystemExit(f"{what}, but bills/{session}/ holds bills from it")
            print(what)
            if body is None or special == 0:
                break
            continue
        path = out / f"{session}_{special}.xml"
        path.write_bytes(xml)
        paths.append(path)
        time.sleep(1)
    return paths


# --------------------------------------------------------------------- members

def surnames(member: dict) -> set[str]:
    return {I.name_parts(n)[1] for n in [member["full_name"], *member.get("palegis_names", [])]}


class Seated:
    """Matches a sponsor to a committed member who holds a seat this session. It never changes a member_id or a
    term; the only additions are a printed name, and a seat for someone the roster shows was seated later."""

    def __init__(self, members: dict[str, dict], session: str):
        self.recs = members
        self.session = session
        self.changed: set[str] = set()
        self.unmatched: set[tuple[str, str | None, str, str | None]] = set()
        # A session's export has about 100,000 signatures, so match each printed name once.
        self.found: dict[tuple[str, str | None, str], str | None] = {}

    def find(self, chamber: str, district: str | None, printed: str) -> str | None:
        key = (chamber, district, printed)
        if key not in self.found:
            self.found[key] = self._search(*key)
        return self.found[key]

    def _search(self, chamber: str, district: str | None, printed: str) -> str | None:
        first, last = I.name_parts(printed)
        cands = []
        for mid, r in self.recs.items():
            terms = [t for t in r["terms"] if t["chamber"] == chamber and t["session_year"] == self.session]
            if terms and last in surnames(r) and (not district or any(t.get("district") == district for t in terms)):
                cands.append(mid)
        if len(cands) > 1 and first:
            cands = [m for m in cands if I.name_parts(self.recs[m]["full_name"])[0] == first]
        return cands[0] if len(cands) == 1 else None

    def resolve(self, chamber, district, printed, party, session_year, bio_id=None):
        district = str(district or "") or None
        mid = self.find(chamber, district, printed)
        if not mid:
            self.unmatched.add((chamber, district, printed, party))
            return UNMATCHED
        if printed not in self.recs[mid]["palegis_names"]:
            self.recs[mid]["palegis_names"] = sorted({*self.recs[mid]["palegis_names"], printed})
            self.changed.add(mid)
        return mid

    def seat(self, seat: dict) -> None:
        """Add a roster seat (harvester/roster.py's shape) to the member it belongs to, or to a new one."""
        by_bio = [m for m, r in self.recs.items() if r.get("palegis_bio_id") == seat["palegis_bio_id"]]
        by_name = [m for m, r in self.recs.items() if r["full_name"].casefold() == seat["full_name"].casefold()]
        same = by_bio or by_name
        if len(same) > 1:
            raise SystemExit(f"{seat['full_name']}: more than one member record could be this person: {same}")
        if same:
            mid = same[0]
        else:
            first, last = I.name_parts(seat["full_name"])
            shared = any(m == last or m.startswith(f"{last}_") for m in self.recs)
            mid = f"{last}_{I.slug(seat['full_name'].split()[0])}" if shared else last
            if mid in self.recs:
                raise SystemExit(f"{seat['full_name']}: no free member_id ({mid} is taken)")
            self.recs[mid] = {"member_id": mid, "full_name": seat["full_name"],
                              "palegis_bio_id": seat["palegis_bio_id"], "palegis_names": [seat["full_name"]],
                              "terms": [], "note": f"First seated during the {self.session} session per palegis."}
        self.recs[mid]["terms"].append({"chamber": seat["chamber"], "district": seat["district"], "map": I.MAP_2022,
                                        "party": seat["party"], "session_year": self.session})
        self.changed.add(mid)
        self.found.clear()


def seated_roster(session: str) -> list[dict]:
    rows = []
    for chamber in R.SEATS:
        page = R.get(f"{R.BASE}/{chamber}/members?sessYr={session}&sessInd=0")
        time.sleep(1)
        if f"{session}-{int(session) + 1} Session" not in page:
            raise SystemExit(f"{chamber}: palegis did not serve the {session} session's roster")
        dropped = {bio for (ch, _), (bio, _) in R.overrides(session).items() if ch == chamber}
        rows += [r for r in R.parse(page, chamber, session) if r["palegis_bio_id"] not in dropped]
    return rows


# ----------------------------------------------------------------------- build

def merge(new: dict[str, dict], committed: dict[str, dict], today: str) -> dict[str, dict]:
    """Carry over what the export doesn't have. A bill seen for the first time is stamped with today's date;
    one already committed keeps its first_seen, or stays without one (it wasn't first seen today)."""
    for bid, rec in new.items():
        old = committed.get(bid)
        if old is None:
            rec["first_seen"] = today
            continue
        for field in ("first_seen", "roll_calls"):
            if field in old:
                rec[field] = old[field]
    return new


def history_problems(new: dict[str, dict], committed: dict[str, dict]) -> tuple[list[str], list[str]]:
    """(losses, moves): committed history the new records would lose, and first_seen dates they would change."""
    losses, moves = [], []
    for bid, old in sorted(committed.items()):
        if bid not in new:
            losses.append(f"{bid}: committed, but not in the export")
            continue
        before, after = len(old.get("actions", [])), len(new[bid].get("actions", []))
        if after < before:
            losses.append(f"{bid}: actions fell {before} -> {after}")
        if "first_seen" in old and new[bid].get("first_seen") != old["first_seen"]:
            moves.append(f"{bid}: first_seen {old['first_seen']} -> {new[bid].get('first_seen')}")
    return losses, moves


def build(session: str, paths: list[Path], out: Path, root: Path = ROOT, today: str | None = None,
          roster=seated_roster, allow_loss: str = "") -> int:
    out.mkdir(parents=True, exist_ok=True)
    for name in ("bills", "members"):    # a stale file would be loaded as if it were new
        (out / f"{name}.ndjson").unlink(missing_ok=True)
    if not paths:
        print(f"nothing from palegis for the {session} session yet")
        return 0

    members = {}
    for f in sorted((root / "members").glob("*.toml")):
        r = tomllib.loads(f.read_text(encoding="utf-8"))
        members[r["member_id"]] = r
    seated = Seated(members, session)
    skipped: Counter = Counter()

    def parse():
        skipped.clear()
        return I.load_history([str(p) for p in paths], None, seated, skipped)

    bills = parse()
    if seated.unmatched:
        # Someone seated since the session's seats were loaded, such as the winner of a special election.
        rows = roster(session)
        for chamber, district, printed, _ in sorted(seated.unmatched, key=str):
            if seated.find(chamber, district, printed):
                continue
            hits = [s for s in rows if s["chamber"] == chamber and s["district"] == district
                    and I.name_parts(s["full_name"])[1] == I.name_parts(printed)[1]]
            if len(hits) == 1:
                seated.seat(hits[0])
        seated.unmatched.clear()
        bills = parse()
    if seated.unmatched:
        raise SystemExit("sponsors that match no seated member: " +
                         "; ".join(f"{p} ({c} {d})" for c, d, p, _ in sorted(seated.unmatched, key=str)))

    wrong = sorted({year for year, _ in bills if year != session})
    if wrong:
        raise SystemExit(f"the export for {session} holds bills of {wrong}")
    committed = committed_bills(session, root)
    new = merge({bid: rec for (_, bid), rec in bills.items()}, committed,
                today or dt.datetime.now(EASTERN).date().isoformat())
    if not new and not committed:    # only administrative documents so far
        print(f"no bills or resolutions in the {session} export yet")
        return 0
    losses, moves = history_problems(new, committed)
    if losses and allow_loss:
        print(f"history loss allowed, ALLOW_HISTORY_LOSS={allow_loss!r}:", file=sys.stderr)
        for line in losses:
            print(f"  {line}", file=sys.stderr)
        losses = []
    if losses or moves:
        for line in (losses + moves)[:50]:
            print(f"  {line}", file=sys.stderr)
        raise SystemExit(f"history guard: {len(losses) + len(moves)} problem(s); nothing written")

    I.write_ndjson(out / "bills.ndjson", (new[k] for k in sorted(new)))
    if seated.changed:
        I.write_ndjson(out / "members.ndjson", (seated.recs[m] for m in sorted(seated.changed)))
    print(f"{session}: {len(new)} bills ({len(set(new) - set(committed))} new), "
          f"{len(seated.changed)} member records to update")
    if skipped:
        print(f"skipped {sum(skipped.values())} administrative documents: {dict(skipped)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=["fetch", "build"])
    ap.add_argument("--session", required=True, help="year the session began, e.g. 2027")
    ap.add_argument("--history", type=Path, help="default: build/history/<session>")
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "ndjson")
    a = ap.parse_args(argv)
    history = a.history or ROOT / "build" / "history" / a.session
    if a.cmd == "fetch":
        paths = fetch(a.session, history)
        print(f"{len(paths)} session file(s) in {history}")
        return 0
    return build(a.session, sorted(history.glob("*.xml")), a.out,
                 allow_loss=os.environ.get("ALLOW_HISTORY_LOSS", "").strip())


if __name__ == "__main__":
    sys.exit(main())

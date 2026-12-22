#!/usr/bin/env python3
"""Cross-check member roll calls against the tallies in each bill's action history, and list voters whose votes are
missing from them. Report only: it changes nothing and fetches nothing.

    python scripts/reconcile.py                     # report, marking what is not in the baseline
    python scripts/reconcile.py --json out.json     # the same, as a verdict a script can read
    python scripts/reconcile.py --update-baseline   # accept today's exceptions as known

The two come from different palegis publications: action tallies from the Bill History export
(scripts/import_palegis.py), member votes from the roll-call pages (harvester/rollcalls.py). A row is an action
with a tally that no stored roll call of the same chamber, day and tally accounts for. Each roll call accounts for
one action. A roll call stored without a date can match any day.

The House adopts uncontested resolutions on the day's master roll call, whose palegis page names no bill. So an
adopted resolution with no roll call of its own is accounted for when its tally equals the tally of that chamber's
master roll call that day (scripts/master_roll_calls.csv, from harvester/rollcalls.py). That is weaker evidence than a
roll call on the resolution: the counts agree, but no page says the resolution was adopted on it. How many rest on
it is printed.

The second check, "voter", has a row for each person named as missing in a roll call's note, per session and chamber:
the harvester could not match them to a member record, so their votes were dropped, or palegis left the vote blank.
The number of roll calls is printed, not put in the row, so a row does not change as a session goes on.

The baseline (scripts/reconcile_baseline.csv) lists exceptions already known. Being listed there does not mean a
row has been explained. The exit status is 0 however many exceptions there are, and 2 if the check could not run.
"""
from __future__ import annotations

import argparse
import collections
import csv
import glob
import json
import os
import re
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BILLS = os.path.join(ROOT, "bills")
BASELINE = os.path.join(ROOT, "scripts", "reconcile_baseline.csv")
MASTER = os.path.join(ROOT, "scripts", "master_roll_calls.csv")
COLUMNS = ["check", "key", "detail"]


def check_bill(bill_key: str, bill: dict, master=frozenset()) -> tuple[int, list[tuple[str, str]], int]:
    """(actions with a tally, [(key, detail)], tallies accounted for by a master roll call) for one bill record.
    `master` holds the (chamber, date, tally) of each master roll call."""
    rcs = bill.get("roll_calls", [])
    free = collections.Counter((r["chamber"], str(r.get("date") or ""), r["tally"]) for r in rcs)
    resolution = re.search(r"/[hs]r\d", bill_key)
    tallies = [(a["chamber"], str(a.get("date") or ""), re.sub(r"\s", "", a["tally"]),
                bool(resolution and re.match(r"adopted\b", a.get("action", ""), re.I)))
               for a in bill.get("actions", []) if a.get("tally")]
    # Dated matches first, so an undated roll call is not used up by an action that has its own.
    unmatched = []
    for *k, adopted in tallies:
        if free[tuple(k)]:
            free[tuple(k)] -= 1
        else:
            unmatched.append((*k, adopted))
    out, nth, by_master = [], collections.Counter(), 0
    for chamber, date, tally, adopted in unmatched:
        if free[chamber, "", tally]:
            free[chamber, "", tally] -= 1
            continue
        own = any(r["chamber"] == chamber and r.get("kind") == "floor" and str(r.get("date") or "") == date
                  for r in rcs)
        if adopted and not own and (chamber, date, tally) in master:
            by_master += 1
            continue
        nth[chamber, date, tally] += 1
        same_day = sorted(f"{r.get('kind', '?')} {r['tally']}" for r in rcs
                          if r["chamber"] == chamber and str(r.get("date") or "") == date)
        detail = "roll calls that day: " + ", ".join(same_day) if same_day else "no roll call that day"
        out.append((f"{bill_key}|{chamber}|{date}|{tally}|{nth[chamber, date, tally]}", detail))
    return len(tallies), out, by_master


BLANK = re.compile(r"No vote recorded for: (.*?)\.(?= Vote not matched|$)")
UNMATCHED = re.compile(r"Vote not matched to a member record: (.*)\.$")
# Until 2026-12-22 the harvester wrote the first note for both cases.
BLANK_DETAIL = "named in roll-call notes as having no vote recorded"


def missing_voters(note: str) -> list[tuple[str, str]]:
    """(name, detail) for each person a roll call's note (harvester/rollcalls.py, vote_note) says is missing."""
    out = []
    if m := BLANK.search(note):
        out += [(name, BLANK_DETAIL) for name in m[1].split(", ")]
    if m := UNMATCHED.search(note):
        for person in m[1].split("; "):
            name, _, bio = person.rstrip(")").rpartition(" (palegis bio ")
            out.append((name, f"votes dropped: palegis bio {bio} matches no member record"))
    return out


def check_bills(bills_dir: str, master=frozenset()) -> tuple[dict, int, collections.Counter]:
    """({check: (rows, [(key, detail)])}, tallies accounted for by a master roll call, roll calls per voter row)"""
    rows, out, by_master = 0, [], 0
    roll_calls, voters = 0, collections.Counter()
    for path in sorted(glob.glob(os.path.join(bills_dir, "*", "*.toml"))):
        with open(path, "rb") as fh:
            bill = tomllib.load(fh)
        session, name = path[:-len(".toml")].split(os.sep)[-2:]
        n, found, m = check_bill(f"{session}/{name}", bill, master)
        rows += n
        out += found
        by_master += m
        for rc in bill.get("roll_calls", []):
            roll_calls += 1
            voters.update((f"{session}|{rc['chamber']}|{name}", detail)
                          for name, detail in missing_voters(rc.get("note", "")))
    return {"tally": (rows, out), "voter": (roll_calls, sorted(voters))}, by_master, voters


def compare(results: dict, baseline: set[tuple]) -> list[dict]:
    """One verdict per check. `new` is not in the baseline; `gone` is in the baseline and no longer found."""
    verdicts = []
    for check, (rows, found) in results.items():
        now = {(check, k, d) for k, d in found}
        known = {b for b in baseline if b[0] == check}
        new, gone = sorted(now - known), sorted(known - now)
        verdicts.append({
            "check": check, "status": "new exceptions" if new else "no new exceptions", "rows": rows,
            "exceptions": len(now), "new": [dict(zip(COLUMNS, x)) for x in new],
            "gone": [dict(zip(COLUMNS, x)) for x in gone],
        })
    return verdicts


def read(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--bills", default=BILLS)
    ap.add_argument("--baseline", default=BASELINE)
    ap.add_argument("--master", default=MASTER)
    ap.add_argument("--json", help="also write the verdicts here")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    try:
        master = {(r["chamber"], r["date"], r["tally"]) for r in read(args.master)}
        results, by_master, voters = check_bills(args.bills, master)
    except (OSError, KeyError, tomllib.TOMLDecodeError) as e:
        print(f"reconcile: cannot run: {e!r}", file=sys.stderr)
        return 2
    if not results["tally"][0]:
        print("reconcile: nothing to check for tally", file=sys.stderr)
        return 2

    if args.update_baseline:
        with open(args.baseline, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(COLUMNS)
            w.writerows(sorted((c, k, d) for c, (_, found) in results.items() for k, d in found))

    baseline = ({tuple(r[c] for c in COLUMNS) for r in read(args.baseline)}
                if os.path.exists(args.baseline) else set())
    print(f"{by_master:,} adopted resolutions accounted for only by the day's master roll call")
    for v in (verdicts := compare(results, baseline)):
        print(f"{v['check']}: {v['rows']:,} checked, {v['exceptions']} exceptions, "
              f"{len(v['new'])} new, {len(v['gone'])} gone")
        for label in ("new", "gone"):
            for x in v[label][:20]:
                print(f"  {label}: {x['key']}  {x['detail']}")
            if len(v[label]) > 20:
                print(f"  ... {len(v[label]) - 20} more {label}")
    if voters:
        print("votes missing, by voter:")
    for (key, detail), n in voters.most_common():
        print(f"  {n:,}  {key}  {detail}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(verdicts, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

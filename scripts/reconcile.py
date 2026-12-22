#!/usr/bin/env python3
"""Cross-check member roll calls against the tallies in each bill's action history. Report only: it changes
nothing and fetches nothing.

    python scripts/reconcile.py                     # report, marking what is not in the baseline
    python scripts/reconcile.py --json out.json     # the same, as a verdict a script can read
    python scripts/reconcile.py --update-baseline   # accept today's exceptions as known

The two come from different palegis publications: action tallies from the Bill History export
(scripts/import_palegis.py), member votes from the roll-call pages (harvester/rollcalls.py). A row is an action
with a tally that no stored roll call of the same chamber, day and tally accounts for. Each roll call accounts for
one action. A roll call stored without a date can match any day.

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
COLUMNS = ["check", "key", "detail"]


def check_bill(bill_key: str, bill: dict) -> tuple[int, list[tuple[str, str]]]:
    """(actions with a tally, [(key, detail)]) for one bill record."""
    rcs = bill.get("roll_calls", [])
    free = collections.Counter((r["chamber"], str(r.get("date") or ""), r["tally"]) for r in rcs)
    tallies = [(a["chamber"], str(a.get("date") or ""), re.sub(r"\s", "", a["tally"]))
               for a in bill.get("actions", []) if a.get("tally")]
    # Dated matches first, so an undated roll call is not used up by an action that has its own.
    unmatched = []
    for k in tallies:
        if free[k]:
            free[k] -= 1
        else:
            unmatched.append(k)
    out, nth = [], collections.Counter()
    for chamber, date, tally in unmatched:
        if free[chamber, "", tally]:
            free[chamber, "", tally] -= 1
            continue
        nth[chamber, date, tally] += 1
        same_day = sorted(f"{r.get('kind', '?')} {r['tally']}" for r in rcs
                          if r["chamber"] == chamber and str(r.get("date") or "") == date)
        detail = "roll calls that day: " + ", ".join(same_day) if same_day else "no roll call that day"
        out.append((f"{bill_key}|{chamber}|{date}|{tally}|{nth[chamber, date, tally]}", detail))
    return len(tallies), out


def check_tally(bills_dir: str) -> tuple[int, list[tuple[str, str]]]:
    rows, out = 0, []
    for path in sorted(glob.glob(os.path.join(bills_dir, "*", "*.toml"))):
        with open(path, "rb") as fh:
            bill = tomllib.load(fh)
        session, name = path[:-len(".toml")].split(os.sep)[-2:]
        n, found = check_bill(f"{session}/{name}", bill)
        rows += n
        out += found
    return rows, out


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
    ap.add_argument("--json", help="also write the verdicts here")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    try:
        results = {"tally": check_tally(args.bills)}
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
    for v in (verdicts := compare(results, baseline)):
        print(f"{v['check']}: {v['rows']:,} checked, {v['exceptions']} exceptions, "
              f"{len(v['new'])} new, {len(v['gone'])} gone")
        for label in ("new", "gone"):
            for x in v[label][:20]:
                print(f"  {label}: {x['key']}  {x['detail']}")
            if len(v[label]) > 20:
                print(f"  ... {len(v[label]) - 20} more {label}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(verdicts, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

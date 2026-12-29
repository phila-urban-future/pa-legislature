"""Issues for Pennsylvania bills and co-sponsorship memos: bill_issues.csv and memo_issues.csv.

    python taxonomy/issues/build_issues.py

Reads the records and the rules in issue_rules.py, and nothing else. Needs only the standard library.

A row is written only for a record with at least one issue or flag. A record can have more than one issue. A resolution
that only recognizes someone gets no row. built.csv says how many records were read, session by session.
"""
import csv
import glob
import os
import re
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import issue_rules as R  # noqa: E402

MEMO_WORDS = 60  # the opening, where a memo says what it does; later words wander to background


def rx(patterns):
    return re.compile(r"\b(?:" + "|".join(patterns) + r")\b", re.I) if patterns else None


WORDS = {k: rx(v["words"]) for k, v in R.ISSUES.items()}
NOT = {k: rx(v["not"]) for k, v in R.ISSUES.items()}
NEW = {k: rx(v) for k, v in R.NEW_ISSUES.items()}
NAMING = re.compile(R.NAMING, re.I)
CEREMONIAL = re.compile(R.CEREMONIAL, re.I)
STRIP = rx(R.STRIP)


def tag(text):
    """(issues, flags) for one record."""
    text = text.replace("\u2019", "'")  # memos use a curly apostrophe; the patterns are written with a straight one
    if CEREMONIAL.search(text):
        return [], []
    text = STRIP.sub(" ", text)
    naming = bool(NAMING.search(text))
    flags = [k for k, r in NEW.items() if r.search(text)]
    if naming:
        flags.append("naming")
    issues = []
    for k in R.ISSUES:
        if naming and k in R.NAMING_BLOCKS:
            continue
        if WORDS[k].search(text) and not (NOT[k] and NOT[k].search(text)):
            issues.append(k)
    return issues, flags


def memo_text(m):
    return m["title"] + ". " + " ".join(m.get("text", "").split()[:MEMO_WORDS])


def records(sheet):
    for f in sorted(glob.glob(os.path.join(ROOT, sheet, "*", "*.toml"))):
        with open(f, "rb") as fh:
            yield tomllib.load(fh)


def build(sheet, key, text_of, out_name):
    rows, read = [], {}
    for r in records(sheet):
        k = (r["session_year"], r[key])
        read[k[0]] = read.get(k[0], 0) + 1
        issues, flags = tag(text_of(r))
        if issues or flags:
            rows.append([k[0], k[1], ";".join(issues), ";".join(flags)])
    rows.sort(key=lambda x: (x[0], x[1]))
    with open(os.path.join(HERE, out_name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["session_year", key, "issues", "flags"])
        w.writerows(rows)
    return rows, [[sheet, s, n] for s, n in sorted(read.items())]


def main():
    bills, bills_read = build("bills", "bill_id", lambda b: b["title"], "bill_issues.csv")
    memos, memos_read = build("memos", "memo_id", memo_text, "memo_issues.csv")
    with open(os.path.join(HERE, "built.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["sheet", "session_year", "records"])
        w.writerows(bills_read + memos_read)
    for name, rows in (("bills", bills), ("memos", memos)):
        counts = {}
        for r in rows:
            for k in filter(None, r[2].split(";") + r[3].split(";")):
                counts[k] = counts.get(k, 0) + 1
        print(name, len(rows), "tagged:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()

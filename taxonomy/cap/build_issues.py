"""CPUF issues for Pennsylvania bills and co-sponsorship memos: bill_issues.csv and memo_issues.csv.

    python taxonomy/cap/build_issues.py

Reads the records, the Temple (CAP) labels in this folder and the rules in issue_rules.py. Needs only the standard
library. Run build_cap.py first when bills or memos have been added, so every record has a CAP label.

A row is written only for a record with at least one issue or flag. A record can have more than one issue. A resolution
that only recognizes someone gets no row.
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
SUBTOPICS = {k: set(v["subtopics"]) for k, v in R.ISSUES.items()}
NEW = {k: rx(v) for k, v in R.NEW_ISSUES.items()}
NAMING = re.compile(R.NAMING, re.I)
CEREMONIAL = re.compile(R.CEREMONIAL, re.I)
STRIP = rx(R.STRIP)


def cap_labels(name, key):
    """{(session_year, id): subtopic} for labels that are Temple's own or a confident guess."""
    out = {}
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["subtopic"] and (r["basis"] == "temple" or r["basis"].startswith("bill:") or float(r["score"] or 0) >= 0):
                out[(r["session_year"], r[key])] = r["subtopic"]
    return out


def tag(text, subtopic):
    """(issues, flags, basis) for one record."""
    if CEREMONIAL.search(text):
        return [], [], []
    text = STRIP.sub(" ", text)
    naming = bool(NAMING.search(text))
    flags = [k for k, r in NEW.items() if r.search(text)]
    if naming:
        flags.append("naming")
    issues, basis = [], []
    for k in R.ISSUES:
        if naming and k in R.NAMING_BLOCKS:
            continue
        by_words = bool(WORDS[k].search(text)) and not (NOT[k] and NOT[k].search(text))
        by_cap = subtopic in SUBTOPICS[k]
        if by_words or by_cap:
            issues.append(k)
            basis.append(f"{k}:" + "+".join(b for b, on in (("words", by_words), ("cap", by_cap)) if on))
    return issues, flags, basis


def memo_text(m):
    return m["title"] + ". " + " ".join(m.get("text", "").split()[:MEMO_WORDS])


def records(sheet):
    for f in sorted(glob.glob(os.path.join(ROOT, sheet, "*", "*.toml"))):
        with open(f, "rb") as fh:
            yield tomllib.load(fh)


def build(sheet, key, text_of, labels, out_name):
    rows = []
    for r in records(sheet):
        k = (r["session_year"], r[key])
        issues, flags, basis = tag(text_of(r), labels.get(k, ""))
        if issues or flags:
            rows.append([k[0], k[1], ";".join(issues), ";".join(flags), ";".join(basis)])
    rows.sort(key=lambda x: (x[0], x[1]))
    with open(os.path.join(HERE, out_name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["session_year", key, "issues", "flags", "basis"])
        w.writerows(rows)
    return rows


def main():
    bills = build("bills", "bill_id", lambda b: b["title"], cap_labels("bill_topics.csv", "bill_id"), "bill_issues.csv")
    memos = build("memos", "memo_id", memo_text, cap_labels("memo_topics.csv", "memo_id"), "memo_issues.csv")
    for name, rows in (("bills", bills), ("memos", memos)):
        counts = {}
        for r in rows:
            for k in filter(None, r[2].split(";") + r[3].split(";")):
                counts[k] = counts.get(k, 0) + 1
        print(name, len(rows), "tagged:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()

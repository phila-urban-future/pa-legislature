"""One subject area per co-sponsorship memo: taxonomy/memo_areas.csv.

    python taxonomy/build_memo_areas.py

Same areas as the bills (shared_areas.csv), from rules.py. Run build_areas.py first: a memo that brings back an earlier
bill takes that bill's area from bill_areas.csv.

Signals, strongest first:
  bill    the memo has been introduced: it takes its bill's area, and nothing else votes
  honor   it only recognizes a person, day or group
  prior   the earlier bill it says it brings back ("Former HB 2080", "I plan to reintroduce Senate Bill 438")
  law     a law it names in the opening ("the Vehicle Code"): three votes
  words   words in the title: two votes for each of the first two areas
  text    words in the opening: one vote for each area, and one more for the area with the most of them
A tie goes to the area listed first in shared_areas.csv. A memo with no area at two votes is `other`.
"""
import collections
import csv
import glob
import os
import re
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_areas as B  # noqa: E402
import rules as R  # noqa: E402

FIELDS = ["session_year", "memo_id", "area_id", "area2_id", "score", "basis"]
OPENING = 80  # words. Later paragraphs wander to background and co-sponsor lists

KIND = {"house bill": "hb", "senate bill": "sb", "house resolution": "hr", "senate resolution": "sr"}
BILL = r"(House Bill|Senate Bill|House Resolution|Senate Resolution|[HS]\.?\s?[BR]\.?)\s*(?:No\.?\s*)?(\d{1,4})(?!\d)"
# The ways a memo says "this is that bill again". A bill mentioned any other way may be somebody else's.
PRIOR = [re.compile(p, re.I) for p in (
    r"\b(?:former(?:ly)?|prior|previous(?:ly)?|reintro\w*|re-intro\w*)\b[^.\n]{0,60}?\b" + BILL,
    r"\bprior co-?sponsors[^.\n]{0,20}?\b" + BILL,
    r"\bprevious introductions?:?\s*" + BILL,
    r"\bthis (?:legislation|measure|bill|proposal|resolution) was (?:previously )?(?:introduced as )?" + BILL,
    r"\blast session\b[^.\n]{0,80}?\b(?:as|was)\s+" + BILL,
    r"\b" + BILL + r"\s*(?:of|from|in|during) (?:the )?(?:last|previous|prior|2\d{3})",
)]
YEAR = re.compile(r"\b(20[12]\d)\b")


def prior_bill(memo, bill_areas):
    """The area row of the earlier bill a memo brings back, or None."""
    this = int(memo["session_year"])
    for text in (memo["title"], memo["text"]):
        hits = [m for p in PRIOR for m in [p.search(text)] if m]
        for m in sorted(hits, key=lambda x: x.start(1)):
            kind = re.sub(r"[.\s]", "", m.group(1).lower()) if len(m.group(1)) < 6 else KIND[re.sub(r"\s+", " ", m.group(1).lower())]
            # The session is the one printed just after the number, or else the last one.
            y = YEAR.search(text[m.end(2):m.end(2) + 30])
            year = int(y.group(1)) if y else this - 2
            year -= 1 - year % 2  # sessions begin in odd years
            row = bill_areas.get((str(year), f"{kind}{int(m.group(2))}"))
            if row and year < this:
                return row
    return None


WORDS = {}
for _rx, _area in R.MEMO_WORD_RULES + R.TITLE_RULES:
    WORDS.setdefault(_area, []).append(_rx)
WORDS = {a: re.compile("|".join(p), re.I) for a, p in WORDS.items()}


def word_areas(text):
    """[(area, how many different words of that area)], most first, then where the area first comes up."""
    text = R.MEMO_NOT_HOUSING.sub(" ", R.ACTORS.sub(" ", text))
    found = []
    for area, rx in WORDS.items():
        hits = list(rx.finditer(text))
        if hits:
            found.append((area, len({h.group(0).lower() for h in hits}), hits[0].start()))
    return [(a, n) for a, n, _ in sorted(found, key=lambda x: (-x[1], x[2]))]


def votes_for(memo, bill_areas):
    votes, basis = collections.Counter(), []
    if memo.get("introduced_as"):
        row = bill_areas.get((memo["session_year"], memo["introduced_as"]))
        if row and row["area_id"] != "other":
            votes[row["area_id"]] = int(row["score"])
            return votes, ["bill"]
    title = memo["title"]
    opening = " ".join(memo["text"].split()[:OPENING])
    if R.MEMO_HONOR.search(title) and not R.MEMO_NOT_HONOR.search(title):
        votes["ceremonial"] += R.HONOR_VOTES
        basis.append("honor")
    row = prior_bill(memo, bill_areas)
    if row and row["area_id"] != "other":
        votes[row["area_id"]] += R.PRIOR_BILL if int(row["score"]) >= 3 else R.PRIOR_BILL_WEAK
        basis.append("prior")
    for rx, area in R.MEMO_LAW_RULES:
        if re.search(r"\b(?:" + rx + ")", f"{title}. {opening}", re.I):
            votes[area] += R.STRONG
            basis.append("law")
            break
    for area, _ in word_areas(title)[:2]:
        votes[area] += 2
        basis.append("words")
    found = word_areas(opening)
    for i, (area, n) in enumerate(found):
        clear = i == 0 and (len(found) == 1 or n > found[1][1])
        votes[area] += 2 if clear else 1
        basis.append("text")
    if max(votes.values(), default=0) < 2:  # a stray word or two in the opening is not a subject
        return collections.Counter(), []
    return votes, list(dict.fromkeys(basis))


def read_bill_areas(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return {(r["session_year"], r["bill_id"]): r for r in csv.DictReader(fh)}


def classify(memos_dir, order, bill_areas):
    """One row per memo record, values as strings, by session and memo id."""
    rows = []
    for path in glob.glob(os.path.join(memos_dir, "*", "*.toml")):
        with open(path, "rb") as fh:
            m = tomllib.load(fh)
        votes, basis = votes_for(m, bill_areas)
        area, area2, score = B.pick(votes, order)
        rows.append({"session_year": m["session_year"], "memo_id": m["memo_id"], "area_id": area, "area2_id": area2,
                     "score": str(score), "basis": ";".join(basis)})
    return sorted(rows, key=lambda r: (r["session_year"], int(r["memo_id"])))


def main():
    rows = classify(os.path.join(HERE, "..", "memos"), B.area_order(), read_bill_areas(os.path.join(HERE, "bill_areas.csv")))
    if not rows:
        raise SystemExit("no memo records found")
    with open(os.path.join(HERE, "memo_areas.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    c = collections.Counter(r["area_id"] for r in rows)
    print(f"{len(rows)} memos: " + ", ".join(f"{k} {n}" for k, n in c.most_common()))


if __name__ == "__main__":
    main()

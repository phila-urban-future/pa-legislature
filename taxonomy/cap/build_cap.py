"""Comparative Agendas Project (CAP) topics for Pennsylvania bills and co-sponsorship memos.

Temple University's Pennsylvania Policy Database Project coded every bill and resolution from 1979 through
2016 to the CAP topic codes. This script learns those codes from Temple's one-line bill descriptions and
labels what Temple did not reach: bills from 2017 on and the co-sponsorship memos. Bills Temple coded keep
Temple's code.

It is built in passes. Each row says what it rests on (`basis`), so a later pass can replace a guess with
better evidence without changing the files' shape:

  temple       Temple's own code for the bill
  bill:<id>    a memo that was introduced as a bill takes that bill's label
  model:title  the model read the bill's title
  model:memo   the model read the memo's title and opening words

Every run tests the model on the 2015-16 session first (trained on 1979-2014 only, so it has never seen those
bills) and adds the result to accuracy.csv, so passes can be compared.

    pip install -r taxonomy/cap/requirements.txt
    python taxonomy/cap/build_cap.py [--temple path/to/bills.csv] [--note "what changed"]

Temple's file (45 MB) is downloaded and checked against a fingerprint if --temple is not given; it is not
stored in this repository. Outputs, in this folder, CC BY-NC-SA 4.0 like Temple's codes:
bill_topics.csv, memo_topics.csv, accuracy.csv.
"""
import argparse
import csv
import datetime
import glob
import hashlib
import os
import re
import sys
import tomllib
import urllib.request

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TEMPLE_URL = ("https://minio.la.utexas.edu/compagendas/datasetfiles/"
              "AlltopicsBillsandResolutionsRegularSessions1979_2019_11132019_CAP.csv")
TEMPLE_SHA256 = "0d9909058b2f00d6005840484d5fb711930e039c49b060dd6d48e2ba4d1bded3"
TEST_YEARS = {"2015", "2016"}  # the one session Temple coded that is also in this repository
MEMO_WORDS = 150  # memo title plus this many words of the memo; more did not help in testing


def temple_rows(path):
    if not path:
        path = os.path.join(os.path.expanduser("~"), ".cache", "pa-legislature-data", "temple_cap_bills.csv")
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            print("downloading Temple's coded bills ...", file=sys.stderr)
            urllib.request.urlretrieve(TEMPLE_URL, path)
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if digest != TEMPLE_SHA256:
        sys.exit(f"{path} is not the file this was built from (sha256 {digest}). If Temple has published a new "
                 "version, check it and update TEMPLE_SHA256.")
    csv.field_size_limit(10**8)
    with open(path, encoding="utf-8", errors="replace") as f:
        return [r for r in csv.DictReader(f) if r["nuc"].strip() and r["subtopic"] not in ("", "null")]


def model(texts, labels):
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=400000)
    X = vec.fit_transform(texts)
    return vec, LinearSVC(C=0.5, random_state=0).fit(X, labels)


class Labeler:
    """A topic model and a subtopic model trained on the same text."""

    def __init__(self, rows, codes):
        texts = [r["nuc"] for r in rows]
        self.vec, self.major = model(texts, [r["majortopic"] for r in rows])
        self.sub = LinearSVC(C=0.5, random_state=0).fit(self.vec.transform(texts), [r["subtopic"] for r in rows])
        self.codes = codes

    def __call__(self, texts):
        X = self.vec.transform(texts)
        scores = self.major.decision_function(X)
        majors = self.major.classes_[scores.argmax(axis=1)]
        sub_scores = self.sub.decision_function(X)
        sub_major = [self.codes.get(str(c)) for c in self.sub.classes_]
        out = []
        for i, (m, sc) in enumerate(zip(majors, scores.max(axis=1))):
            # the best subtopic under the chosen topic; codes missing from the codebook are never chosen
            best = max((j for j, mj in enumerate(sub_major) if mj == m), key=lambda j: sub_scores[i, j], default=None)
            s = str(self.sub.classes_[best]) if best is not None else ""
            out.append((str(m), s, f"{sc:.2f}"))
        return out


def load(sheet):
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, sheet, "*", "*.toml"))):
        with open(f, "rb") as fh:
            out.append(tomllib.load(fh))
    return out


def memo_text(m):
    return m["title"] + ". " + " ".join(m.get("text", "").split()[:MEMO_WORDS])


def evaluate(rows, codes, note):
    train = [r for r in rows if r["year"] not in TEST_YEARS]
    test = [r for r in rows if r["year"] in TEST_YEARS]
    got = Labeler(train, codes)([r["nuc"] for r in test])
    n = len(test)
    major = sum(g[0] == r["majortopic"] for g, r in zip(got, test)) / n
    sub = sum(g[1] == r["subtopic"] for g, r in zip(got, test)) / n
    sure = [(g, r) for g, r in zip(got, test) if float(g[2]) >= 0]
    sure_acc = sum(g[0] == r["majortopic"] for g, r in sure) / len(sure)
    unsure_acc = sum(g[0] == r["majortopic"] for g, r in zip(got, test) if float(g[2]) < 0) / max(1, n - len(sure))
    row = {"date": datetime.date.today().isoformat(), "test": "Temple 2015-16 bills, model trained on 1979-2014",
           "n": n, "topic_match": f"{major:.3f}", "subtopic_match": f"{sub:.3f}",
           "share_score_0_or_more": f"{len(sure) / n:.3f}", "topic_match_score_0_or_more": f"{sure_acc:.3f}",
           "topic_match_score_below_0": f"{unsure_acc:.3f}", "note": note}
    print(f"held-out 2015-16: topic {major:.1%}, subtopic {sub:.1%}; score>=0 on {len(sure) / n:.0%} of bills "
          f"({sure_acc:.1%}), below 0 ({unsure_acc:.1%})", file=sys.stderr)
    return row


def claude_labels(codes):
    """{(kind, session_year, id): (major, subtopic)} from claude_labels.csv: Claude's codes for the bills and memos the
    model is unsure of. Used only where the model's score is below 0; a confident model label is never overruled."""
    path = os.path.join(HERE, "claude_labels.csv")
    out = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, encoding="utf-8")):
            if codes.get(r["subtopic"]):
                out[(r["kind"], r["session_year"], r["id"])] = (codes[r["subtopic"]], r["subtopic"])
    return out


def write(name, header, rows):
    with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--temple", help="Temple's coded bills CSV; downloaded if not given")
    ap.add_argument("--note", default="", help="what changed in this pass, for accuracy.csv")
    a = ap.parse_args()

    codes = {r["code"]: r["major"] for r in csv.DictReader(open(os.path.join(HERE, "topics.csv"), encoding="utf-8"))}
    rows = temple_rows(a.temple)
    acc = evaluate(rows, codes, a.note)
    label = Labeler(rows, codes)
    claude = claude_labels(codes)

    temple = {r["bill_id"]: r for r in rows}
    bills = load("bills")
    guesses = label([b["title"] for b in bills])
    bill_out, by_bill = [], {}
    for b, g in zip(bills, guesses):
        t = temple.get(b.get("palegis_id", ""))
        if t:
            sub = t["subtopic"] if codes.get(t["subtopic"]) == t["majortopic"] else ""
            row = (t["majortopic"], sub, "temple", "")
        elif float(g[2]) < 0 and ("bill", b["session_year"], b["bill_id"]) in claude:
            row = (*claude[("bill", b["session_year"], b["bill_id"])], "claude:title", g[2])
        else:
            row = (g[0], g[1], "model:title", g[2])
        by_bill[(b["session_year"], b["bill_id"])] = row
        bill_out.append([b["session_year"], b["bill_id"], *row])
    bill_out.sort(key=lambda r: (r[0], r[1][:2], int(re.sub(r"\D", "", r[1]) or 0)))
    write("bill_topics.csv", ["session_year", "bill_id", "major", "subtopic", "basis", "score"], bill_out)

    memos = load("memos")
    guesses = label([memo_text(m) for m in memos])
    memo_out = []
    for m, g in zip(memos, guesses):
        bill = by_bill.get((m["session_year"], m.get("introduced_as", "")))
        if bill:
            memo_out.append([m["session_year"], m["memo_id"], bill[0], bill[1], f"bill:{m['introduced_as']}", bill[3]])
        elif float(g[2]) < 0 and ("memo", m["session_year"], m["memo_id"]) in claude:
            memo_out.append([m["session_year"], m["memo_id"], *claude[("memo", m["session_year"], m["memo_id"])],
                             "claude:memo", g[2]])
        else:
            memo_out.append([m["session_year"], m["memo_id"], g[0], g[1], "model:memo", g[2]])
    memo_out.sort(key=lambda r: (r[0], int(r[1])))
    write("memo_topics.csv", ["session_year", "memo_id", "major", "subtopic", "basis", "score"], memo_out)

    path = os.path.join(HERE, "accuracy.csv")
    old = list(csv.DictReader(open(path, encoding="utf-8"))) if os.path.exists(path) else []
    fields = list(dict.fromkeys([k for r in old for k in r] + list(acc)))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(old + [acc])
    print(f"{len(bill_out)} bills ({sum(r[4] == 'temple' for r in bill_out)} Temple's own), {len(memo_out)} memos",
          file=sys.stderr)


if __name__ == "__main__":
    main()

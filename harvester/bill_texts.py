"""Harvest bill text from palegis.us into NDJSON for the bill_texts sheet.

    python3 harvester/bill_texts.py fetch --session 2025 [--delay 6] [--limit N] [--kinds hb,sb]
    python3 harvester/bill_texts.py parse --session 2025 [--out build/ndjson]

fetch
    Reads bills/<session>/*.toml, takes every printer's number (PN) in each
    bill's action history, and downloads that print's PDF unless it is already
    cached. Everything lands in build/cache/bill_texts/<session>/ (git-ignored).
    Requests are spaced --delay seconds apart; palegis's older site asks for a
    5-second crawl delay, so the default is 6. A PN that returns an error is
    logged to missing-v2.txt in the cache and skipped, not retried in a loop.
    Re-running picks up where it stopped.

parse
    Reads the cache and writes build/ndjson/bill_texts.ndjson, one record per
    print, ready for scripts/load.py. It makes no requests. Needs PyMuPDF.

Marks are read from lines drawn on the PDF page: a thin line through a word is
a deletion, a thin line under it is an addition. Resolutions are skipped unless
named in --kinds.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import time
import tomllib
import urllib.error
import urllib.request

BASE = "https://www.palegis.us"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 "
      "CPUF-pa-legislature-data (+https://github.com/phila-urban-future/pa-legislature-data)")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cache_dir(session):
    return os.path.join(ROOT, "build", "cache", "bill_texts", session)


def pdf_url(session, bill_id, pn):
    # palegis wants the bill number zero-padded to 4 digits (HB0104, not HB104);
    # the unpadded form 404s for any bill numbered below 1000.
    m = re.match(r"([a-z]+)(\d+)$", bill_id)
    padded = f"{m.group(1).upper()}{int(m.group(2)):04d}" if m else bill_id.upper()
    return f"{BASE}/legislation/bills/text/PDF/{session}/0/{padded}/PN{pn}"


def prints(session, kinds):
    """(bill_id, pn) for every printer's number in each bill's actions."""
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "bills", session, "*.toml"))):
        bill_id = os.path.basename(f)[:-5]
        if not any(bill_id.startswith(k) and bill_id[len(k):].isdigit() for k in kinds):
            continue
        with open(f, "rb") as fh:
            rec = tomllib.load(fh)
        for pn in dict.fromkeys(a["pn"] for a in rec.get("actions", []) if a.get("pn")):
            out.append((bill_id, pn))
    return out


def fetch(args):
    d = cache_dir(args.session)
    os.makedirs(d, exist_ok=True)
    kinds = args.kinds.split(",")
    todo = [(b, p) for b, p in prints(args.session, kinds)
            if not os.path.exists(os.path.join(d, f"{b}-pn{p}.pdf"))]
    skip_file = os.path.join(d, "missing-v2.txt")
    known_missing = set(open(skip_file).read().split()) if os.path.exists(skip_file) else set()
    todo = [(b, p) for b, p in todo if f"{b}-pn{p}" not in known_missing]
    print(f"{len(todo)} prints to fetch", file=sys.stderr)
    if args.limit:
        todo = todo[:args.limit]
    for i, (b, p) in enumerate(todo, 1):
        req = urllib.request.Request(pdf_url(args.session, b, p), headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if not data.startswith(b"%PDF"):
                raise ValueError("not a PDF")
            with open(os.path.join(d, f"{b}-pn{p}.pdf"), "wb") as fh:
                fh.write(data)
        except (urllib.error.URLError, ValueError, TimeoutError) as e:
            print(f"  {b} PN{p}: {e}", file=sys.stderr)
            with open(skip_file, "a") as fh:
                fh.write(f"{b}-pn{p}\n")
        if i % 25 == 0:
            print(f"  {i}/{len(todo)}", file=sys.stderr)
        time.sleep(args.delay)


# ---------------------------------------------------------------------- parse

ENACT = re.compile(r"hereby\s+enacts?\s+as\s+follows:?|hereby\s+resolves?", re.I)
GUTTER = re.compile(r"^\d{1,2}$")
FOOTER = re.compile(r"^\d{4,5}[A-Z]{2}\d+PN\d+|^- \d+ -$")


def read_pdf(path):
    """Return (text with marks, page count). Strike -> [-word-], underline -> {+word+}."""
    import pymupdf
    doc = pymupdf.open(path)
    lines = []
    for pg in doc:
        rules = [d["rect"] for d in pg.get_drawings() if d["rect"].height < 2.5 and d["rect"].width > 3]
        rows = {}
        for x0, y0, x1, y1, t, b, l, _ in pg.get_text("words"):
            h = y1 - y0
            over = lambda r: r.x0 <= x1 - 1 and r.x1 >= x0 + 1
            strike = any(over(r) and y0 + h * .3 < (r.y0 + r.y1) / 2 < y1 - h * .25 for r in rules)
            under = any(over(r) and y1 - h * .25 <= (r.y0 + r.y1) / 2 < y1 + 2.5 for r in rules)
            rows.setdefault((b, l), []).append((x0, f"[-{t}-]" if strike else f"{{+{t}+}}" if under else t))
        for k in sorted(rows):
            line = " ".join(t for _, t in sorted(rows[k]))
            plain = re.sub(r"\{\+|\+\}|\[-|-\]", "", line).strip()
            if GUTTER.match(plain) or FOOTER.match(plain):
                continue
            lines.append(line)
    return "\n".join(lines), len(doc)


def clean(text):
    """Keep the text from the enacting clause on; merge adjacent marked words into runs."""
    m = ENACT.search(re.sub(r"\{\+|\+\}|\[-|-\]", "", text))
    if m:
        # find the same point in the marked text by counting plain characters
        plain_pos, i = 0, 0
        while plain_pos < m.end() and i < len(text):
            if text.startswith(("{+", "+}", "[-", "-]"), i):
                i += 2
                continue
            plain_pos += 1
            i += 1
        text = text[i:]
    text = re.sub(r"\+\}(\s+)\{\+", r"\1", text)
    text = re.sub(r"-\](\s+)\[-", r"\1", text)
    return text.strip()


def parse(args):
    d = cache_dir(args.session)
    os.makedirs(args.out, exist_ok=True)
    n = bad = 0
    with open(os.path.join(args.out, "bill_texts.ndjson"), "w", encoding="utf-8") as out:
        for path in sorted(glob.glob(os.path.join(d, "*.pdf"))):
            m = re.match(r"(.+)-pn(\d+)\.pdf$", os.path.basename(path))
            bill_id, pn = m.groups()
            try:
                raw, pages = read_pdf(path)
            except Exception as e:
                print(f"  {os.path.basename(path)}: {e}", file=sys.stderr)
                bad += 1
                continue
            text = clean(raw)
            if not text:
                print(f"  {os.path.basename(path)}: no text", file=sys.stderr)
                bad += 1
                continue
            rec = {
                "bill_id": bill_id, "session_year": args.session, "pn": pn,
                "url": pdf_url(args.session, bill_id, pn),
                "print_style": "amended" if "<--" in raw else "introduced",
                "pages": pages,
                "n_additions": len(re.findall(r"\{\+", text)),
                "n_deletions": len(re.findall(r"\[-", text)),
                "text": text,
            }
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    print(f"wrote {n} records, {bad} unreadable", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--session", required=True)
    f.add_argument("--delay", type=float, default=6.0)
    f.add_argument("--limit", type=int, default=0)
    f.add_argument("--kinds", default="hb,sb")
    p = sub.add_parser("parse")
    p.add_argument("--session", required=True)
    p.add_argument("--out", default=os.path.join(ROOT, "build", "ndjson"))
    args = ap.parse_args()
    {"fetch": fetch, "parse": parse}[args.cmd](args)


if __name__ == "__main__":
    main()

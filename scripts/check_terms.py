"""Flag a sponsor with no term in the bill's session and chamber.

    python scripts/check_terms.py <dir with bills.ndjson and members.ndjson>

A member with no term is left out of that session's rankings, and harvester/rollcalls.py drops their votes,
with nothing else looking wrong. The JSON Schema can't catch it, because it sees one record at a time.
Run by scripts/check.sh on its export. Exits 1 if any sponsor is flagged.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


def missing_terms(bills, members) -> dict[tuple[str, str, str, str], list[str]]:
    """{(session_year, chamber, member_id, role): [bill_id]} for each sponsor with no matching term."""
    held = {(t["session_year"], t["chamber"], m["member_id"]) for m in members for t in m["terms"]}
    out = defaultdict(list)
    for b in bills:
        roles = {s["member_id"]: s["role"] for s in b.get("sponsors", [])}
        if b.get("prime_sponsor"):
            roles[b["prime_sponsor"]] = "prime"
        for mid, role in roles.items():
            if (b["session_year"], b["chamber"], mid) not in held:
                out[(b["session_year"], b["chamber"], mid, role)].append(b["bill_id"])
    return dict(out)


def read(path: Path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def main(src: str) -> int:
    found = missing_terms(read(Path(src, "bills.ndjson")), read(Path(src, "members.ndjson")))
    for (session, chamber, mid, role), bids in sorted(found.items()):
        print(f"::error::{mid} is {role} sponsor of {len(bids)} {session} {chamber} bill(s) but has no {session} "
              f"{chamber} term in members/{mid}.toml: {', '.join(sorted(bids)[:5])}")
    if not found:
        print("sponsors: every one has a term in the bill's session and chamber")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

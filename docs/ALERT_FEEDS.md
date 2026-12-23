# Alert feeds

The site publishes what happened as data, so an alert tool can match it to what people follow. Both files hold the
last 90 days and are rebuilt with the site.

| File | Covers | Format |
|---|---|---|
| `/alerts/events.json` and `/alerts/<issue>.xml` | Bills and memos on a CPUF issue or flag. The weekly roundup reads this | `cpuf-alerts/1` |
| `/alerts/all.json` | Every bill and memo | `cpuf-alerts/2` |

They are separate because readers of the first expect every event to have an issue. An event in both has the same `id`.

## What a person could follow in `all.json`

| Follow | Match on | Example |
|---|---|---|
| A bill | `bill` | `pa/2025/hb2227` |
| A memo | `memos` (on the memo, and on every event of the bill it became) | `pa/memo/2025/48047` |
| A legislator | `people` (lead sponsor), `cosponsors` | `burns` |
| A district | `places` (the lead sponsor's) | `pa-house-72` |
| A committee | `committees` (where it happened) | `pa-house-committee-38` |
| An issue | `topics` (matched by computer, sometimes wrong) | `transit` |

Committee numbers are palegis's codes, in `committees/`.

## Rules for readers

- Remember the `id`s already sent, and mark everything as sent on the first run. This record has no `baseline` field.
- A bill's first referral is part of `introduced`, which carries that committee. Later ones are `referred`.
- `tally` and `vote_url` are on the event the vote decided. They can arrive an hour or more after the event, as roll
  calls load separately. Other votes, such as amendments, are their own `vote` events.

## Not covered

How each member voted, committee hearings (not in this record), and when a co-sponsor joined (the record has no date).

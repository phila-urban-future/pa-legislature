# Alert feeds

The site publishes what happened as data, so an alert tool can match it to what people follow. These files hold the
last 90 days and are rebuilt with the site.

| File | Covers | Format |
|---|---|---|
| `/alerts/events.json` and `/alerts/<issue>.xml` | Bills and memos on an issue or flag | `cpuf-alerts/1` |
| `/alerts/<subject>.xml` | Bills and memos in a broad subject, such as `health_human` or `education` | RSS |
| `/alerts/all.json` | Every bill, memo and upcoming committee meeting | `cpuf-alerts/2` |
| `/alerts/votes.json` | How each member voted on every roll call | `cpuf-votes/1` |

The first two are separate because readers of the first expect every event to have an issue. An event in both has the same `id`.

## What a person could follow in `all.json`

| Follow | Match on | Example |
|---|---|---|
| A bill | `bill`, or `bills` on a committee meeting | `pa/2025/hb2227` |
| A memo | `memos` (on the memo, and on every event of the bill it became) | `pa/memo/2025/48047` |
| A legislator | `people` (lead sponsor), `cosponsors` | `burns` |
| A district | `places` (the lead sponsor's) | `pa-house-72` |
| A committee | `committees` (where it happened) | `pa-house-committee-38` |
| A broad subject | `areas`: the main one first, then a second if there is one | `health_human` |
| An issue | `topics` (matched by computer, sometimes wrong) | `transit` |

Committee numbers are palegis's codes, in `committees/`.

## Broad subjects

There are 11: `housing_land`, `business_econ`, `tax_budget`, `transport`, `env_energy`, `safety_justice`, `health_human`,
`education`, `labor`, `govt_ethics` and `parks_arts`. Names are in `taxonomy/shared_areas.csv`, and City Council's record uses
the same ids. Nearly every bill and memo has one. Honors and unclassified items have none, and neither do meetings.

A subject's RSS feed has the last two weeks of events, however many that is, and at least 100. `events.json` leaves
subjects out, since its readers expect a housing or transportation issue on every event.

## Is the feed current?

Each JSON feed starts with these. They tell a quiet week from a broken update.

| Field | Meaning |
|---|---|
| `last_successful_harvest_at` | Every source below was read without an error at or after this time |
| `stale_after` | Five days after that. Once it has passed, say updates may have stopped, not that nothing happened |
| `sources` | The same time for each source: `bills`, `memos`, `meetings` and `roll_calls` |
| `generated_at` | When the site was built |
| `newest` | The date of the newest activity (not on `votes.json`). It can be old during a recess |

Compare `stale_after` with the clock. If a field is `null` or missing, the last check is unknown: say so. The times
are the start of the last scheduled run that succeeded, as of the last site build, so they can run a day or so behind.

CPUF finds out too: the City Council repository's `feed-alarm` job reads these feeds four times a day and opens an issue once
`stale_after` has passed, or if a feed can't be read (`scripts/feed_alarm.py`).

`source_url` on an event is the official record on palegis.us; `url` is CPUF's page. On `votes.json` the official page
is `vote_url`.

## Rules for readers

- Remember the `id`s already sent, and mark everything as sent on the first run. This record has no `baseline` field.
- A bill's first referral is part of `introduced`, which carries that committee. Later ones are `referred`.
- A committee meeting is `meeting_scheduled` when a check first sees it on palegis's schedule. `meeting_off` is one
  canceled, postponed, or taken off the schedule before its date; palegis does not say when one was moved instead.
- `roll_call` on an event is the `id` in `votes.json`, where `votes` lists member ids under palegis's words: Ayes, Nays,
  Excused, Not voting. To follow how one legislator votes, look for their id there.
- `tally` and `vote_url` are on the event the vote decided. They can arrive an hour or more after the event, as roll
  calls load separately. Other votes, such as amendments, are their own `vote` events.

- A new memo or bill can reach `all.json` a little before it gets its `topics` and `areas`. To follow an issue, read `events.json`,
  where an event appears once it has one, or remember only the `id`s you sent.

## Not covered

When a co-sponsor joined (the record has no date).

# Issues

Housing and transportation subjects, named the way people who work on them talk: renters' rights, zoning, property tax relief, transit, street safety. The [subject areas](../README.md) give each bill one broad subject; a bill or memo can have several issues. They drive the site's issue pages and its alert feeds.

| File | What it is |
|---|---|
| `issues.csv` | The nine issues, six on housing and three on transportation, and what belongs in each. Philadelphia's City Council site uses the same ones |
| `issue_rules.py` | The phrases that put a bill or memo in an issue, written to be read |
| `build_issues.py` | Applies them: `python taxonomy/issues/build_issues.py` (standard library only) |
| `bill_issues.csv`, `memo_issues.csv` | Which issues and flags each bill or memo has. Only records with at least one are listed |
| `built.csv` | How many records the last build read, session by session |

## How a bill gets an issue

Only from words: a phrase in `issue_rules.py` that matches a bill's title, or a memo's title and its first 60 words. Nothing is trained on, copied from or read from anyone else's labels.

**Flags** mark newer subjects (`short_term_rentals`, `data_centers`, `ai`, `broadband`, `cannabis`, `covid`) and bills that only name a road, bridge or building after someone (`naming`). A naming bill does not count toward Roads & highways. A resolution that only recognizes a person, day or group gets no row.

The phrases have been checked against samples of each issue, not by hand against a full list, so some bills are missed and some are wrong. The tests check that the files are exactly what the rules give, so a rule change must be rebuilt in the same commit.

[`.github/workflows/labels.yml`](../../.github/workflows/labels.yml) applies the rules to new records after each memos or bills run on `main`, and once a day.

## License

Data is CC BY 4.0, code is Apache-2.0, as in the rest of this repository.

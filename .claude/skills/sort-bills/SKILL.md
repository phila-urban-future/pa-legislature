---
name: sort-bills
description: Sort Pennsylvania bills and co-sponsorship memos into subjects. Use when relabeling after new bills or memos load, adding or changing a CPUF issue or flag, checking why a bill landed where it did, or testing a new labeling pass (Temple/CAP topics, subject areas, CPUF issues).
---

# Sorting bills and memos into subjects

This repository has three subject layers. Know which one you are touching before you change anything.

| Layer | Files | Built by | License |
|---|---|---|---|
| Subject areas (13, shared with the Philadelphia Council site) | `taxonomy/bill_areas.csv`, `taxonomy/rules.py` | `python taxonomy/build_areas.py` | CC BY |
| Temple (CAP) topics and subtopics | `taxonomy/cap/bill_topics.csv`, `memo_topics.csv`, `accuracy.csv` | `python taxonomy/cap/build_cap.py` (needs scikit-learn) | CC BY-NC-SA |
| CPUF issues and flags | `taxonomy/cap/issues.csv`, `issue_rules.py`, `bill_issues.csv`, `memo_issues.csv` | `python taxonomy/cap/build_issues.py` | CC BY-NC-SA |

Read `taxonomy/README.md` and `taxonomy/cap/README.md` first; they say how each layer works and how far to trust it.

## House rules

- **Never write to `bills/` or `memos/`.** The records stay raw; labels live in separate files keyed on (`session_year`, id).
- **Anything built from Temple's codes stays in `taxonomy/cap/`**, under its license. Nothing in `taxonomy/` outside `cap/` may be trained on, copied from or tuned against Temple's codes.
- **A new pass is kept only if it does better on the held-out test** (Temple's 2015-16 codes, model trained on 1979-2014). Record every pass in `accuracy.csv` with a note, and say in the README what was tried and not kept.
- **Change a rule, rebuild in the same commit.** The tests compare the committed files with what the rules give now.
- Commits, issues and docs carry no partner names, product plans or personal notes.

## When new bills or memos load

`.github/workflows/labels.yml` does this for topics and issues on its own, with `build_cap.py --new-only`. Do it by hand after a rule change, a new pass or a large back load:

1. `python taxonomy/build_areas.py`
2. `python taxonomy/cap/build_cap.py` (downloads Temple's file once, about 100 MB, and checks its hash)
3. `python taxonomy/cap/build_issues.py` (after step 2: issues read the CAP labels)
4. `python -m unittest discover -s tests`
5. Compare issue counts before and after. A jump in one issue usually means a new act or chapter name is tripping a pattern: sample it (below).

## Adding or changing an issue or flag

1. Write the pattern in `taxonomy/cap/issue_rules.py`; add a new issue to `issues.csv` too (id, group, name, what belongs).
2. Rebuild, then **read a random sample of 10-12 matches with the words around the match**, for bills and for memos. Never judge a pattern by counts alone.
3. Tighten and repeat until the sample is clean. Then sample the issues next to it, since a change can push bills between them.

### What we learned the hard way

- **Match whole words at both ends.** "transit" matched "Transition"; write `\w*` only where a word may go on (`evict\w*`).
- **Prefer narrow phrases to broad words.** "buses" pulled in school buses; "transit bus" does not. A NOT pattern blocks the whole issue for that text, so use it sparingly: narrowing the pattern is usually better.
- **Chapter and act names are where a change goes, not what it is about.** "rules of the road in general" is a Title 75 chapter; it goes in `STRIP`. But an act name can be the best signal there is ("Landlord and Tenant Act"): only strip names that mislead.
- **Ceremonial resolutions get no issue** ("Transit Workers Awareness Day"). Resolutions **memorializing** Congress are not ceremonial: in Pennsylvania they ask Congress to act.
- **Naming bills** (a bridge or road named for someone) are flagged `naming` and kept out of Roads & highways. There are hundreds.
- **Memos:** read the title and the first 60 words only. Later paragraphs are background and wander (a driver's license memo mentions roads).
- **Temple subtopics help only where they line up.** Highway subtopic 1002 also holds licensing, DUI and registration bills, so Roads & highways uses words only. Elderly and veterans housing (1407, 1408) mostly codes nursing and veterans' homes.
- **Hiking trails are parks**, not street safety: use "rail-trail" and "multi-use trail".

## New subjects

Temple's codebook stops in 2016 and has no place for data centers, AI, short-term rentals and the like. When a new subject keeps showing up, **don't guess an issue for it**: add a flag in `NEW_ISSUES`, tell the user what you found with a few example bills, and let them decide whether it becomes an issue.

## Using Claude to code bills

Tested on 300 of Temple's 2015-16 bills (see `taxonomy/cap/README.md`): Claude coding from titles is **worse** than the title model overall (78% vs 90% topic agreement) but **better on the bills the model is unsure of** (63% vs 52%). So:

- Use Claude only where the model's `score` is below 0, never to overrule a confident label.
- Give it the topic and subtopic names and these conventions: code the policy subject, not the procedure or agency; a bill amending a big code (Administrative, Fiscal, Vehicle, School) is coded by what the change does; **resolutions are coded by their cause** ("Cancer Prevention Month" is Health, a veterans' day is Defense); 2030/2031 only when there is no policy subject at all. Getting the resolution rule wrong cost 18 points in the first test.
- Ask for a confidence (high, medium, low) and keep it: "high" was right 81% of the time on unsure bills.
- Record the label's basis as Claude's (for example `claude:title`), never as Temple's or the model's, and keep the held-out test numbers in `accuracy.csv`.
- Give coders only the bills and the code list. Never let them see the answer key.
- Claude's codes live in `taxonomy/cap/claude_labels.csv` (kind, session_year, id, subtopic, confidence) and `build_cap.py` applies them. When new bills load, code only the new rows with a score below 0, in batches of about 200 per agent, then check every key came back with a valid code before rebuilding. If a retrained model becomes sure of a bill, the model's label wins.

## How good can this get?

Research on this coding scheme finds trained human coders disagree on roughly one bill in ten, more often on housing (an unpublished draft; do not cite it in anything public). The title model's 89% topic agreement with Temple is near that ceiling. Gains now come from better evidence (bill text, memo-to-bill links) and from CPUF issues that fit how people actually work on the subject, not from more tuning.

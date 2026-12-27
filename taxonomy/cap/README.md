# Comparative Agendas Project topics (Temple University)

**This folder is licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), not CC BY like the rest of the repository.** It is built from Temple University's Pennsylvania topic codes, which are published under that license. See [`LICENSE.md`](LICENSE.md).

The [Comparative Agendas Project](https://comparativeagendas.net/) (CAP) codes are used by political scientists to compare what governments work on, across countries, states and decades. Under Joseph P. McLaughlin, Temple University's [Pennsylvania Policy Database Project](https://liberalarts.temple.edu/node/65811) coded every Pennsylvania bill and resolution from 1979 through 2016: 21 topics (Energy, Health, Transportation…) and about 220 subtopics (Electricity and Hydroelectricity, Natural Gas and Oil…). This folder carries those codes forward, to newer bills and to co-sponsorship memos, so the site's subjects line up with that research.

The default subject on every bill is still `area_id` in [`../bill_areas.csv`](../bill_areas.csv). It is CC BY, rule-based and owes nothing to this folder, so people who cannot use non-commercial material can leave this folder out.

| File | What it is |
|---|---|
| `topics.csv` | The codes and their names, from Temple's [Policy Topics Codebook](https://minio.la.utexas.edu/compagendas/codebookfiles/II._Policy_Topics_Coding_061719_1.pdf). `major` is the topic a code belongs to; topics are their own `major` |
| `bill_topics.csv` | One row per bill in this repository (2015-16 on): `major`, `subtopic`, `basis`, `score` |
| `memo_topics.csv` | One row per co-sponsorship memo, the same columns |
| `claude_labels.csv` | Claude's codes for the bills and memos the model is unsure of, with Claude's confidence (high, medium, low). The build uses one only where the model's score is below 0 |
| `accuracy.csv` | One row per build: how often the model agrees with Temple on bills it has not seen |
| `issues.csv` | CPUF's issues: housing and transportation subjects named the way people who work on them talk |
| `bill_issues.csv`, `memo_issues.csv` | Which issues and flags each bill or memo has. Only records with at least one are listed |
| `issue_rules.py`, `build_issues.py` | The issue rules, and the script that applies them: `python taxonomy/cap/build_issues.py` (standard library only) |
| `build_cap.py` | Builds the three label files. `pip install -r taxonomy/cap/requirements.txt`, then `python taxonomy/cap/build_cap.py`. With `--new-only` it labels just the records that have no row yet |

## Keeping up with new records

[`.github/workflows/labels.yml`](../../.github/workflows/labels.yml) runs after each memos or bills run on `main` (and once a day). It labels records that have no row yet with `build_cap.py --new-only`, reapplies the issue rules and rebuilds the site. Existing labels stay as they are, except that a memo takes its bill's label once it is introduced, and no row is added to `accuracy.csv`, because the model is the same one. New records the model is unsure of keep the model's guess (`score` below 0) until someone has Claude code them.

## Where each label comes from

`basis` says what a row rests on:

- **`temple`**: Temple's own code. 5,363 of the 5,366 bills in the 2015-16 session.
- **`model:title`**: a guess from the bill's title, for bills from 2017 on.
- **`model:memo`**: a guess from the memo's title and its first 150 words.
- **`claude:title`**, **`claude:memo`**: where the model's guess scored below 0, Claude's code from the same title or memo opening. `score` stays the model's, so these are still marked as less certain. 3,820 bills and 430 memos.
- **`bill:<id>`**: a memo that has been introduced as a bill takes that bill's label. This applies once that session's bills are loaded.

The guesses come from a simple text model (word and word-pair frequencies, with a linear classifier), trained on Temple's one-line descriptions of its 102,000 coded bills. It looks at words only. It knows nothing about who sponsored a bill or which committee got it. `score` is how far ahead the winning topic was: **0 or more is a confident guess and below 0 is close to a coin flip**. Temple's own codes have no score.

## How much to trust it

Every build first trains the model on 1979–2014 alone and tests it on the 2015-16 session, which it has never seen, against Temple's own codes. In the first pass:

| | Agrees with Temple |
|---|---|
| Topic (21) | 89% |
| Subtopic (about 220) | 76% |
| Topic, where `score` is 0 or more (89% of bills) | 94% |
| Topic, where `score` is below 0 | 53% |

About 7% of Temple's 2015-16 subtopic codes are not in its published codebook, so they can't be matched. That accounts for much of the subtopic gap.

**Memos are harder.** They are persuasive letters, not bill descriptions, and Temple never coded any. There is no answer key, so the memo numbers above don't apply. About a quarter of memo labels score below 0, and the site marks those as low confidence. Against lists CPUF picked by hand for its blog charts, the model put 28 of 30 energy-supply memos and 12 of 17 utility-bill memos under Energy.

**The codes have gaps.** The codebook predates data centers and artificial intelligence, so it has no place for them. Property tax relief is split by Temple's own rules: local tax policy (2404), state taxes (107), and senior rebates under elderly assistance (1303).

## Passes

The labels are rebuilt in passes as better evidence comes in:

1. **Bill titles and memo openings** (this pass).
2. **Bill text**, once it is in the store. It should help the bills whose titles say little, such as "amending the Administrative Code".
3. **Memos introduced as bills** take the bill's label (`bill:<id>`). The build already does this for any bill that is loaded.

`accuracy.csv` gains a row each time, with a note on what changed, so passes can be compared. A pass that does worse on the held-out test isn't kept.

**Claude as a coder (tested, December 2026).** Six Claude agents coded 300 of the 2015-16 bills blind, from the bill's official title and the list of topic and subtopic names (Temple's codebook PDF could not be downloaded, so they had names but not definitions). Half were bills the title model is sure of, half bills it is unsure of. Against Temple's codes, weighted back to all 2015-16 bills:

| | Title model | Claude | Model where sure, Claude where unsure |
|---|---|---|---|
| Topic, all bills | 90% | 78% | 92% |
| Topic, bills the model is unsure of (11%) | 52% | 63% | 63% |
| Subtopic, all bills | 81% | 52% | 81% |

The model knows Temple's house style, learned from 102,000 of its codes; Claude does not, and loses on the bills the model is sure of. On the bills the model is unsure of, Claude is right more often, by 11 points (150 bills, so give or take about 6). Claude's own confidence means something: 81% right where it said "high" on those bills. A first run that told Claude to code awareness-day resolutions as observances scored 60%: Temple codes them by their cause ("Cancer Prevention Month" is Health). So a pass that has Claude code only the unsure bills and memos passes the rule above, and it is now in the labels (`claude_labels.csv`): Claude changed the topic of 2,121 of the 3,820 unsure bills and 213 of the 430 unsure memos. CPUF issues use only confident subtopics, so they did not change.

**Tried and not kept.** Adding the committee a bill was referred to, and whether it is a bill or a resolution, to the title model. On the 2015-16 bills (five-fold cross-validation) it agreed with Temple on 89.6% of topics against 89.4% for titles alone, and on 54.4% against 52.9% of the bills the title model is unsure of. Too small a gain for the extra moving part.

## CPUF issues

Temple's topics are built to compare governments across decades, so they don't split housing and transportation the way people working on them do: renters' rights, zoning and property tax relief sit in different places or in none. `issues.csv` lists nine CPUF issues, six on housing and three on transportation, with the Philadelphia Council site's subjects in mind. A bill or memo can have several.

An issue comes from **words** (patterns in `issue_rules.py`, matched against a bill's title, or a memo's title and its first 60 words) or from **Temple's subtopic** where one lines up (zoning 1402, low-income and rural housing 1404 and 1406, homelessness 1409, mass transit 1001, alternative transportation 1008). A subtopic counts when it is Temple's own code or a confident guess (score 0 or more). `basis` says which, issue by issue: `zoning_supply:words+cap`.

**Flags** mark subjects that are new since Temple stopped coding in 2016 (`short_term_rentals`, `data_centers`, `ai`, `broadband`, `cannabis`, `covid`) and bills that only name a road, bridge or building after someone (`naming`, 531 bills). A naming bill does not count toward Roads & highways. A resolution that only recognizes a person, day or group gets no row.

The rules have been checked against samples of each issue, not by hand against a full list. The tests check that the files are exactly what the rules give, so a rule change must be rebuilt in the same commit.

## Credit

When you use these files, credit both:

> Pennsylvania Policy Database Project, Temple University (Joseph P. McLaughlin, principal investigator). Pennsylvania Bills and Resolutions, 1979–2016. Comparative Agendas Project, https://comparativeagendas.net/pennsylvania. CC BY-NC-SA 4.0.
>
> Center for Philadelphia's Urban Future, Pennsylvania General Assembly legislative record: topic labels for 2017 onward and for co-sponsorship memos, built from the above. https://github.com/phila-urban-future/pa-legislature-data. CC BY-NC-SA 4.0.

The CAP master codebook: Jones, Baumgartner, Theriault, Epp, Khandekar and Little (2025), Policy Agendas Project: Codebook, at https://compagendas.la.utexas.edu/pages/master-codebook. See the [CAP copyright and legal page](https://compagendas.la.utexas.edu/pages/Copyright-and-Legal).

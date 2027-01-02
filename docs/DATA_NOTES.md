# Data notes

Caveats that travel with the data. Read these before drawing conclusions.

## Coverage

- **Bills.** Every regular session from 2015-16 through 2025-26 is loaded (about 31,500 bills and resolutions),
  plus the 2023-24 special session on Victims of Sexual Abuse. Sessions before 2015-16 are not loaded.
  - The 2025-26 session is a snapshot of the General Assembly's Bill History file as of 2026-11-30. The earlier
    sessions are closed and final. 2027-28 is refreshed hourly on weekdays once palegis publishes its file.
  - `first_seen` is the Eastern date the refresh first saw a bill, not the date it was introduced. Bills loaded
    before the refresh began don't have it.
  - Bills are filed under the year their session began: `bills/2023/` holds 2023 and 2024.
  - The Bill History file also lists a few administrative documents each session (discharge and regulatory-review
    resolutions and similar). They have no title and are left out; the loader prints how many it skipped.
- **Roll calls.** Member-by-member floor and committee roll calls come from palegis's roll-call pages, harvested
  by `harvester/rollcalls.py` and the `rollcalls` workflow one session at a time, 2025-26 first. A session not
  yet harvested has only the 43 roll calls on 15 bills collected earlier by PA Housing Votes and Transit Forward
  Philly; its other votes are tallies in each bill's action history. 2027-28 is harvested hourly on weekdays
  once it has votes.
  - The House adopts uncontested resolutions on the day's master roll call. palegis's page for it names no
    resolution, so those resolutions have a tally but no member votes here. The master roll calls themselves are
    listed, with tallies only, in `scripts/master_roll_calls.csv`.
- **Members.** Legislators who sponsored or voted on a bill in the store, plus every member seated for 2027-28.
- **Committees.** Every committee palegis lists for 2023-24 and
  2025-26, in both chambers: 56 committees. Committee membership isn't in
  the store yet.

## Members

- Names were matched to a single roster snapshot, Transit Forward Philly's
  2025–26 legislators. The order:
  1. palegis bio ID;
  2. chamber and district, if the surname agreed;
  3. chamber and surname, if that was unique.
- **Twelve people aren't in that snapshot,** because they left before it
  was taken. Examples are Siegel, DiSanto, Grove and Ecker. They're kept by
  the name palegis printed, and each record has a `note` saying so. One has
  no `palegis_bio_id`.
- Terms list the sessions a member was seen in, not start and end dates.
- **Every sponsor has a term** in the bill's session and chamber. `scripts/check_terms.py`, run by `scripts/check.sh`,
  fails if one doesn't. The harvester drops the votes of a member with no term, and their page leaves out that session.
- **Jordan and Keith Harris, 2023-24.** Until 2026-12-22 neither had a 2023 term, so 2,417 of Jordan Harris's votes
  and 178 of Keith Harris's were missing. They were restored from the difference between each roll call's stored
  tally and its stored votes. 38 of those roll calls were compared with palegis's pages and all matched.
- **Relatives in one seat.** palegis's sponsor lists print a surname only, so a
  seat that passes between relatives looks like one person. Until 2026-12-22,
  Brandon Markosek (palegis bio 1825) had the 2015-16 and 2017-18 record of his
  father, Joseph F. Markosek (bio 86). They are now `markosek` and
  `markosek_joseph`. Four other pairs were separated the same day:
  - House 35: Marc Gergely (`gergely_marc`) and his brother Matthew (`gergely`).
  - House 159: Thaddeus Kirkland (`kirkland_thaddeus`) and his nephew Brian
    (`kirkland`).
  - House 133: Daniel McNeill (`mcneill_daniel`) and his wife Jeanne (`mcneill`).
    Both served in 2017-18. palegis's bill pages link `McNEILL` to Daniel and
    `J. McNEILL` to Jeanne, so `scripts/sponsor_names.csv` does too. Some bills
    introduced after Daniel's death still list him as a sponsor.
  - House 190: Vanessa Lowery Brown (`brown_h190`) and Amen Brown (`brown_amen`),
    who aren't known to be related.

  The importer matches a name to whoever held the seat in that
  session, and stops if nothing shows who did.

## Bills

- `status` is the last action's text, without its date. It doesn't say
  which chamber the bill is in. Read `actions` for that.
- `outcome`:
  - `passed` means the bill was approved by the Governor or became an Act,
    or a resolution was adopted.
  - `vetoed` means a veto appears in the actions.
  - `passed-both-chambers` means a proposed constitutional amendment that both
    chambers passed. These are numbered as bills but never go to the Governor.
    palegis files them as a "Pamphlet Laws Resolution".
  - `approved-by-voters` means the same, and palegis lists the approval by the
    electorate. It doesn't always, so some `passed-both-chambers` amendments
    may also have won at the ballot.
  - `died` means the session ended, on November 30 of its second year, before
    the bill passed. The site shows these as "Didn't pass", "Didn't become law"
    or similar. The code stays `died` so files that use it keep working.
  - `pending` means anything else while its session is open. A bill already
    presented to the Governor stays `pending` for 30 more days.
- Actions by the Governor ("Approved by the Governor", "Act No.") have
  `chamber = "governor"`. palegis marks them `E`.

## Bill text

- **Coverage.** House and Senate bills of 2025-26, one record per print: 5,063 of the 5,069 printer's numbers
  in the bills' action histories (4,202 introduced prints and 861 amended). Resolutions and other sessions are
  not loaded.
- **Missing.** palegis returned no PDF for six prints: HB 200 PN 0561 and PN 2916, HB 2124 PN 2744,
  HB 2359 PN 3629, HB 2649 PN 3752 and HB 2880 PN 4096.
- **Source.** Each record's `url` is the PDF it was read from. The text runs from the enacting clause on, with
  line numbers and page footers removed.
- **Marks.** `{+added+}` and `[-deleted-]` are read from lines drawn on the page, so they are a best-effort
  reading, not the Legislative Reference Bureau's own markup. They have not been checked print by print.
  - Introduced prints show deletions in plain `[square brackets]`, left as printed and not counted in
    `n_deletions`. A whole new section is often not underlined.
  - Amended prints also set new text in capitals and flag changed lines with `<--`. Both are left as printed.
- **Not the official text.** Quote from the PDF, not from these records.

## Roll calls

- **Where they come from.** Floor roll calls are numbered from 1 in each
  chamber and session (palegis's "RCS No."), stored as `rc_number`. Committee
  roll calls are found from each committee's vote list and identified by
  palegis's numeric `committee_code` and roll call id (`rc_number`).
- **Committee vote lists stop at 100.** palegis lists a committee's 100 most
  recent roll calls and ignores paging. For a committee at that cap the
  harvester lists each meeting day separately, taking the days from the bills'
  action histories. A vote on a day with no recorded action on any bill (a
  failed motion, say) can still be missed. Each run prints how many ids in the
  chamber's committee roll-call range it didn't find.
- **Special sessions aren't harvested** (the 2023-24 special session, for
  example).
- **A vote needs its bill.** A roll call is stored on its bill, so a vote
  harvested before the bill refresh has loaded that bill is skipped. The next
  harvest picks it up from the cache.
- **Only votes on a bill or resolution are kept.** A floor vote on a
  procedural motion or an election, with no bill attached, has nowhere to go
  in the bills sheet and is skipped. The harvester prints how many.
- **Committee roll calls** now carry a date: palegis added one to the
  roll-call page. The 2025-26 harvest has it; roll calls loaded earlier from
  PA Housing Votes may not. `motion` is palegis's "Type of Motion" plus the
  result, e.g. "Report Bill As Committed (passed)". To name the committee, join
  `(chamber, committee_code)` to `committees/<chamber>/<code>.toml` and
  take the name from the session that matches the bill's `session_year`.
- **Vote values.**
  - Yea and Nay are stored as `Ayes` and `Nays`, Philly's words.
  - palegis's "No Vote" (or "Not Voting") is stored as `Not voting`.
    Philly has no equivalent.
  - The House's "Leave" is stored as `Excused`.
- `tally` is Yea-Nay counted from palegis's page. It counts everyone listed there, matched to a member or not, so
  a tally higher than the votes stored means a vote is missing here.
- **A vote missing from a roll call** is explained in its `note`. "No vote recorded for" means palegis left it blank.
  "Vote left out, voter not matched to a member record" means the harvester couldn't tell who it was: a gap here, to
  be fixed in `members/`. `scripts/reconcile.py` lists these, and a new one opens the `reconcile` issue. Until 2026-12-23 both had the first wording.
- **Votes restored on 2026-12-23.** The harvester had dropped these votes and noted that none was recorded:
  - Kristin Phillips-Hill, House 93, 2015-16 and 2017-18 (`phillips_hill_h93`): all her House votes. palegis's House
    pages call her Kristin Hill, under a different bio ID (1690) from her Senate one (1801).
  - Dom and Paul Costa in 2017-18, Fred and Mark Keller in 2019-20: committee votes. Committee pages give no
    district, and the harvester read them before the floor pages that tell two members with one surname and party apart.
  - Leslie Acosta: three votes on January 3, 2017, all on leave. She had no 2017 term. palegis's 2017-18 roster lists
    her in House 197 along with Emilio Vazquez, who succeeded her.

  Where every missing vote on a roll call went the same way, it was worked out from the tally. The other 135 roll calls were
  read from palegis's pages. 137 of the roll calls settled by tally were also compared with their pages, and all matched.
- Harvested roll calls don't repeat each member's printed name
  (`palegis_names`): every vote points to a `members/` record, which has it.
  Roll calls loaded earlier from PA Housing Votes keep theirs until the
  harvest replaces them.
- **One correction to palegis.** Its 2018 floor roll calls list Daniel McNeill in
  House 133, but he died in September 2017 and Jeanne McNeill held the seat from
  January 2, 2018. Those votes are stored as hers.
  `harvester/rollcall_overrides.csv` holds corrections like this, with reasons.
- One SB 121 roll call left a senator's vote blank on palegis. That vote is
  skipped, with a `note` on the roll call.
- The `motion` text on five floor votes comes from Transit Forward Philly's
  transcription of the palegis roll call.

## Committees

- Records come from palegis's committee list pages,
  `/{house|senate}/committees/committee-list?sessyr=<year>`, one per
  chamber and session.
- **A code belongs to one chamber.** Join on `chamber` and `code`
  together, never on `code` alone.
- **Codes held steady from 2023-24 to 2025-26; names did not always.**
  The name is stored per session, in `sessions[]`. Changes between the
  two sessions:
  - House 65 was renamed, from "Tourism & Economic & Recreational
    Development" to "Tourism, Recreation & Economic Development".
  - House 8 (Environmental Resources & Energy) and House 59 (The
    Committee To Provide Justice To Otherwise Barred Victims Of
    Childhood Sexual Abuse) appear only in 2023-24.
  - House 68 to 71 and Senate 72 appear only in 2025-26.
  - palegis doesn't say whether House 69 (Energy) and House 70
    (Environmental & Natural Resource Protection) replaced House 8.
    Don't assume they did.
- Subcommittees aren't included. The list pages don't show them.
- A committee that is dropped keeps its record. It just has no entry
  for later sessions.
- palegis has committee lists back to at least 2001-02. Whether codes
  stayed the same that far back hasn't been checked.

## Districts

- **Population.**
  - Each municipality's ACS 2023 5-year population is split among its
    districts by 2020 Census block population. House districts run from
    60,214 to 67,970 people.
  - An earlier build split by land area, which put Philadelphia's House
    districts between 18k and 168k. Don't use district files from before
    2026-11-12.
- **Population change** exists only at the municipality level, so every
  district inside one city shows that city's rate.
- **Permits:**
  - Census Building Permits Survey for most of the state.
  - Philadelphia and Pittsburgh use their own permits, placed by address.
  - Other cities that span districts split their totals by population.
- **Income, home value and cost burden** come from census tracts, weighted
  into each district.
- **Shapes** are simplified for web maps. Use the Census TIGER files for
  precise spatial joins.

## palegis Bill History export

- The 2023–24 export spells the sponsor attribute `distictNumber`, where
  2025–26 uses `districtNumber`. The import accepts both. Expect other
  quirks in older sessions.
- The export has roll-call tallies only, not member votes.
- A few actions have no date.

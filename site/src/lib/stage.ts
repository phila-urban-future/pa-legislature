// Where a bill stands, computed from its action history. palegis's own
// `status` is the last action's text; this turns the action list into a
// position on the path every bill takes, so bills can be grouped and
// compared. It reads the action text and nothing else.

import { type Bill, type Chamber, cap, isResolution, titleCase } from "./data";

export type Tone = "law" | "active" | "warm" | "stalled" | "dead";
export interface Stage {
  /** Short label, e.g. "In Senate Urban Affairs and Housing". */
  label: string;
  /** 0 introduced · 1 in committee · 2 reported to the floor · 3 passed one chamber · 4 passed both · 5 law. */
  step: number;
  tone: Tone;
  /** Chamber the bill is in now (the last chamber with an action). */
  where?: Chamber;
  committee?: string;
  /** Chambers it passed and that didn't then undo the vote. */
  passed: Chamber[];
  /** Its own chamber's committee sent it to the floor at some point, wherever it is now. */
  reported: boolean;
  /** A proposed constitutional amendment that voters approved. */
  approved?: boolean;
}

// "Third consideration and defeated on final passage" and "Vote on final passage reconsidered" also say "final passage".
// A defeat isn't a passage, and a reconsidered vote no longer stands: only a later vote can pass the bill.
const FINAL = /final passage/i;
const UNDONE = /reconsider/i;
const LOST = /defeated/i;
/** True when this action's text records the bill passing a chamber. */
export const isPassage = (text: string) => FINAL.test(text) && !UNDONE.test(text) && !LOST.test(text);
/** A committee sending the bill to the floor. "Reported with request to re-refer to" only hands it to another committee. */
export const isReport = (text: string) => /^Reported/i.test(text) && !/request to re-refer/i.test(text);
/** A proposed constitutional amendment. It's numbered like a bill, but it never goes to the governor: it has to pass both
 *  chambers in two sessions in a row and then win a statewide vote. */
export const isAmendment = (b: Bill) => !isResolution(b) && /^\s*A Joint Resolution\b/i.test(b.title);
const REFER = /^(Referred to|Re-referred to|Re-committed to)/i;
const REPORT = /^(Reported|Re-reported)/i;
const TABLE = /^Laid on the table/i;
const UNTABLE = /^Removed from table/i;

export function stageOf(b: Bill): Stage {
  const actions = [...(b.actions ?? [])].sort((x, y) => x.seq - y.seq);
  const passed: Chamber[] = [];
  let where: Chamber | undefined;
  let committee: string | undefined;
  let reported = false;
  let tabled = false;
  let lost = false;
  let everReported = false;
  for (const a of actions) {
    const text = a.action ?? a.full_action;
    if (a.chamber === "house" || a.chamber === "senate") {
      if (a.chamber !== where) { where = a.chamber; committee = undefined; reported = false; tabled = false; lost = false; }
      if (a.chamber === b.chamber && isReport(text)) everReported = true;
      if (REFER.test(text)) { committee = a.body; reported = false; }
      else if (REPORT.test(text)) { committee = undefined; reported = true; }
      else if (TABLE.test(text)) tabled = true;
      else if (UNTABLE.test(text)) tabled = false;
      if (isPassage(text)) { lost = false; if (!passed.includes(a.chamber)) passed.push(a.chamber); }
      else if (FINAL.test(text) && a.action !== "Undefined Action") { // "Motion to reconsider" alone changes nothing
        lost = LOST.test(text) && !UNDONE.test(text);
        if (passed.includes(a.chamber)) passed.splice(passed.indexOf(a.chamber), 1);
      }
      if (isResolution(b) && /^Adopted/i.test(text) && !passed.includes(a.chamber)) passed.push(a.chamber);
    }
  }
  const resolution = isResolution(b);
  const facts = { where, passed, reported: everReported };

  if (b.outcome === "passed") {
    return { label: resolution ? "Adopted" : `Became law${b.act_number ? ` · Act ${b.act_number}` : ""}`, step: 5, tone: "law", ...facts };
  }
  if (b.outcome === "vetoed") return { label: "Vetoed", step: 4, tone: "dead", ...facts };

  // Constitutional amendments. Step 4, not 5: an amendment isn't an act, and "became law" counts leave it out.
  if (b.outcome === "approved-by-voters") return { label: "Approved by voters", step: 4, tone: "law", approved: true, ...facts };
  if (b.outcome === "passed-both-chambers") return { label: "Passed both chambers", step: 4, tone: "active", ...facts };

  let label: string;
  let step: number;
  let tone: Tone;
  const W = where ? cap(where) : "";
  if (lost) { label = `Defeated on the ${W} floor`; step = passed.length ? 3 : 2; tone = "dead"; }
  else if (passed.length >= 2) { label = "Passed both chambers"; step = 4; tone = "active"; }
  else if (committee) {
    label = `${passed.length ? `Passed ${cap(passed[0])}, in ` : "In "}${W} ${titleCase(committee)}`;
    step = passed.length ? 3 : 1; tone = passed.length ? "active" : "stalled";
  } else if (passed.length === 1 && where && !passed.includes(where)) {
    label = `Passed ${cap(passed[0])}, in ${W}`; step = 3; tone = "active";
  } else if (passed.length === 1) {
    label = `Passed ${cap(passed[0])}`; step = 3; tone = "active";
  } else if (tabled) { label = `On the ${W} table`; step = 2; tone = "warm"; }
  else if (reported) { label = `On the ${W} floor`; step = 2; tone = "warm"; }
  else { label = actions.length ? `Introduced in ${cap(b.chamber)}` : "Introduced"; step = 0; tone = "stalled"; }

  // The session ended first. "Didn't pass · passed House" would contradict itself, so a bill that got through a chamber says something else.
  const ended = !passed.length ? "Didn't pass" : resolution ? "Not adopted" : isAmendment(b) ? "Didn't reach voters" : "Didn't become law";
  if (b.outcome === "died") return { label: `${ended} · ${label.charAt(0).toLowerCase()}${label.slice(1)}`, step, tone: "dead", committee, ...facts };
  return { label, step, tone, committee, ...facts };
}

export const STEP_LABELS_BILL = ["Introduced", "Committee", "Floor", "Passed one chamber", "Passed both", "Law"];
export const STEP_LABELS_AMENDMENT = [...STEP_LABELS_BILL.slice(0, 5), "Approved by voters"];
export const STEP_LABELS_RES = ["Introduced", "Committee", "Floor", "Adopted"];

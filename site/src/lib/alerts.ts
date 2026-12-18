// What happened on a CPUF issue, newest first: bills introduced, reported out of committee, passed a chamber or
// signed, and co-sponsorship memos circulated. Read from each bill's action history, so a feed changes whenever
// the site is rebuilt with new records. Feeds (issues/cpuf/<id>/feed.xml) and the issue pages share it.
import { type Bill, billLabel, cap, getStore, isResolution, memos } from "./data";
import { cpufBill, cpufIssues, cpufMemo } from "./cpuf";

export type EventKind = "memo" | "introduced" | "reported" | "passed" | "law";
export interface IssueEvent {
  /** Stable id for the feed's guid. */
  id: string;
  date: string;
  kind: EventKind;
  /** Short headline, e.g. "HB 2023 passed the House". */
  title: string;
  /** The bill or memo title. */
  about: string;
  /** Site path below the base, e.g. "/bills/2025/hb2023/". */
  path: string;
  issues: string[];
}

const REPORT = /^(Reported|Re-reported)/i;
const FINAL = /final passage/i;
const SIGNED = /^Approved by the Governor/i;

function billEvents(b: Bill, issues: string[]): IssueEvent[] {
  const label = billLabel(b.bill_id);
  const res = isResolution(b);
  const path = `/bills/${b.session_year}/${b.bill_id}/`;
  const key = `${b.session_year}/${b.bill_id}`;
  const ev = (kind: EventKind, date: string | undefined, title: string, suffix = ""): IssueEvent[] =>
    date ? [{ id: `${key}/${kind}${suffix}`, date, kind, title, about: b.title, path, issues }] : [];
  const acts = [...(b.actions ?? [])].filter((a) => a.date).sort((x, y) => x.date!.localeCompare(y.date!) || x.seq - y.seq);
  const out: IssueEvent[] = [];
  out.push(...ev("introduced", acts[0]?.date, `${label} introduced in the ${cap(b.chamber)}`));
  // Only the first time out of committee in each chamber; later re-reports are routine.
  const seen = new Set<string>();
  for (const a of acts) {
    const text = a.action ?? a.full_action;
    const ch = a.chamber === "house" || a.chamber === "senate" ? a.chamber : undefined;
    if (ch && REPORT.test(text) && !seen.has(`r${ch}`)) { seen.add(`r${ch}`); out.push(...ev("reported", a.date, `${label} out of committee in the ${cap(ch)}`, `/${ch}`)); }
    if (ch && (FINAL.test(text) || (res && /^Adopted/i.test(text))) && !seen.has(`p${ch}`)) {
      seen.add(`p${ch}`); out.push(...ev("passed", a.date, `${label} ${res ? "adopted by" : "passed"} the ${cap(ch)}`, `/${ch}`));
    }
    if (a.chamber === "governor" && SIGNED.test(a.full_action)) out.push(...ev("law", a.date, `${label} signed into law${b.act_number ? ` (Act ${b.act_number})` : ""}`));
  }
  return out;
}

let cache: IssueEvent[] | null = null;
/** Every event on any CPUF issue or flag, newest first. */
export function allIssueEvents(): IssueEvent[] {
  if (cache) return cache;
  const out: IssueEvent[] = [];
  for (const b of getStore().bills) {
    const t = cpufBill(b.session_year, b.bill_id);
    const tags = [...t.issues, ...t.flags];
    if (tags.length) out.push(...billEvents(b, tags));
  }
  for (const m of memos()) {
    const t = cpufMemo(m.session_year, m.memo_id);
    const tags = [...t.issues, ...t.flags];
    if (!tags.length || !m.circulated_date) continue;
    out.push({ id: `memo/${m.session_year}/${m.memo_id}`, date: m.circulated_date.slice(0, 10), kind: "memo", title: `New memo: ${m.title}`,
      about: m.title, path: `/memos/${m.session_year}/${m.memo_id}/`, issues: tags });
  }
  const order: Record<EventKind, number> = { law: 0, passed: 1, reported: 2, introduced: 3, memo: 4 };
  cache = out.sort((a, b) => b.date.localeCompare(a.date) || order[a.kind] - order[b.kind] || a.id.localeCompare(b.id));
  return cache;
}

/** Events for one issue or flag id, or for a group ("housing", "transportation"). */
export function issueEvents(tag: string): IssueEvent[] {
  const group = cpufIssues().filter((i) => i.group === tag).map((i) => i.id);
  const want = group.length ? new Set(group) : new Set([tag]);
  return allIssueEvents().filter((e) => e.issues.some((i) => want.has(i)));
}

export const KIND_NAMES: Record<EventKind, string> = { law: "Signed into law", passed: "Passed a chamber", reported: "Out of committee", introduced: "Introduced", memo: "New memo" };

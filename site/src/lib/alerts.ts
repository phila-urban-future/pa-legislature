// Alert events: what happened on a CPUF issue, newest first. Bills introduced, out of committee, passed a chamber
// or signed, and co-sponsorship memos circulated, read from each bill's action history, so the events change
// whenever the site is rebuilt with new records. Published as /alerts/events.json (a format shared with CPUF's other
// sites, so one reader can follow an issue across them) and as one RSS feed per issue, /alerts/<issue>.xml.
import { type Bill, billLabel, cap, getStore, isResolution, memos, termFor } from "./data";
import { CPUF_FLAGS, cpufBill, cpufIssues, cpufMemo } from "./cpuf";
import { PASS, UNPASS } from "./stage";

export type EventKind = "memo" | "introduced" | "out_of_committee" | "passed_chamber" | "signed";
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
  /** CPUF issue and flag ids. */
  topics: string[];
  /** Districts, e.g. "pa-house-54" for the prime sponsor's seat. */
  places: string[];
  /** Member ids: the prime sponsor. */
  people: string[];
  /** 1 routine … 5 big. */
  weight: number;
}
const WEIGHT: Record<EventKind, number> = { memo: 1, introduced: 1, out_of_committee: 2, passed_chamber: 3, signed: 5 };

const REPORT = /^(Reported|Re-reported)/i;
const SIGNED = /^Approved by the Governor/i;

function billEvents(b: Bill, topics: string[]): IssueEvent[] {
  const prime = b.prime_sponsor;
  const term = prime ? termFor(getStore().members.get(prime), b.session_year, b.chamber) : undefined;
  const places = term?.district ? [`pa-${term.chamber}-${term.district}`] : [];
  const people = prime ? [prime] : [];
  const label = billLabel(b.bill_id);
  const res = isResolution(b);
  const path = `/bills/${b.session_year}/${b.bill_id}/`;
  const key = `${b.session_year}/${b.bill_id}`;
  const ev = (kind: EventKind, date: string | undefined, title: string, suffix = ""): IssueEvent[] =>
    date ? [{ id: `pa/${key}/${kind}${suffix}`, date, kind, title, about: b.title, path, topics, places, people, weight: WEIGHT[kind] }] : [];
  const acts = [...(b.actions ?? [])].filter((a) => a.date).sort((x, y) => x.date!.localeCompare(y.date!) || x.seq - y.seq);
  const out: IssueEvent[] = [];
  out.push(...ev("introduced", acts[0]?.date, `${label} introduced in the ${cap(b.chamber)}`));
  // Only the first time out of committee in each chamber; later re-reports are routine.
  const seen = new Set<string>();
  // The date each chamber first passed it. A defeat or reconsideration sets `stands` to false, and a later passage sets it
  // back, so a bill passed again keeps its one event and its first date. Only passages that still stand become events.
  const passed = new Map<string, { date: string; stands: boolean }>();
  for (const a of acts) {
    const text = a.action ?? a.full_action;
    const ch = a.chamber === "house" || a.chamber === "senate" ? a.chamber : undefined;
    if (ch && REPORT.test(text) && !seen.has(`r${ch}`)) { seen.add(`r${ch}`); out.push(...ev("out_of_committee", a.date, `${label} out of committee in the ${cap(ch)}`, `/${ch}`)); }
    if (ch && UNPASS.test(text)) { const p = passed.get(ch); if (p) p.stands = false; }
    else if (ch && (PASS.test(text) || (res && /^Adopted/i.test(text)))) passed.set(ch, { date: passed.get(ch)?.date ?? a.date!, stands: true });
    if (a.chamber === "governor" && SIGNED.test(a.full_action) && !seen.has("signed")) seen.add("signed"), out.push(...ev("signed", a.date, `${label} signed into law${b.act_number ? ` (Act ${b.act_number})` : ""}`));
  }
  for (const [ch, p] of passed) if (p.stands) out.push(...ev("passed_chamber", p.date, `${label} ${res ? "adopted by" : "passed"} the ${cap(ch)}`, `/${ch}`));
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
    const lead = m.sponsors.find((s) => s.seq === 0) ?? m.sponsors[0];
    out.push({ id: `pa/memo/${m.session_year}/${m.memo_id}`, date: m.circulated_date.slice(0, 10), kind: "memo", title: `New memo: ${m.title}`,
      about: m.title, path: `/memos/${m.session_year}/${m.memo_id}/`, topics: tags,
      places: lead?.district ? [`pa-${m.chamber}-${lead.district}`] : [], people: lead?.member_id ? [lead.member_id] : [], weight: WEIGHT.memo });
  }
  const order: Record<EventKind, number> = { signed: 0, passed_chamber: 1, out_of_committee: 2, introduced: 3, memo: 4 };
  cache = out.sort((a, b) => b.date.localeCompare(a.date) || order[a.kind] - order[b.kind] || a.id.localeCompare(b.id));
  return cache;
}

/** Events for one issue or flag id, or for a group ("housing", "transportation"). */
export function issueEvents(tag: string): IssueEvent[] {
  const group = cpufIssues().filter((i) => i.group === tag).map((i) => i.id);
  const want = group.length ? new Set(group) : new Set([tag]);
  return allIssueEvents().filter((e) => e.topics.some((i) => want.has(i)));
}

export const KIND_NAMES: Record<EventKind, string> = { signed: "Signed into law", passed_chamber: "Passed a chamber", out_of_committee: "Out of committee", introduced: "Introduced", memo: "New memo" };
/** Every feed: the two groups, each issue, and the newer subjects (not road namings). */
export function feedTags(): string[] {
  return ["housing", "transportation", ...cpufIssues().map((i) => i.id), ...Object.keys(CPUF_FLAGS).filter((k) => k !== "naming")];
}

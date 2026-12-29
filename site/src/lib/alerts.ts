// Alert events: what happened on an issue, newest first. Bills introduced, out of committee, passed a chamber
// or signed, and co-sponsorship memos circulated, read from each bill's action history, so the events change
// whenever the site is rebuilt with new records. Published as /alerts/events.json (a format shared with CPUF's other
// sites, so one reader can follow an issue across them) and as one RSS feed per issue, /alerts/<issue>.xml. Broad subjects
// (taxonomy/shared_areas.csv) have RSS feeds too, /alerts/<subject>.xml, but are not in events.json.
import { type Bill, type Memo, areaOf, areaOfMemo, areas, billLabel, cap, getStore, isResolution, isSubject, memos, subjectIds, termFor } from "./data";
import { CPUF_FLAGS, cpufBill, cpufIssues, cpufMemo } from "./cpuf";
import { isPassage, isReport } from "./stage";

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
  /** The official record, on palegis.us. */
  source_url: string;
  /** Issue and flag ids. */
  topics: string[];
  /** Districts, e.g. "pa-house-54" for the prime sponsor's seat. */
  places: string[];
  /** Member ids: the prime sponsor. */
  people: string[];
  /** 1 routine … 5 big. */
  weight: number;
}
export const WEIGHT: Record<EventKind, number> = { memo: 1, introduced: 1, out_of_committee: 2, passed_chamber: 3, signed: 5 };

const SIGNED = /^Approved by the Governor/i;

/** One bill's events. The wide feed (follow.ts) builds on these, so an event has the same id in both files. */
export function billEvents(b: Bill, topics: string[]): IssueEvent[] {
  const prime = b.prime_sponsor;
  const term = prime ? termFor(getStore().members.get(prime), b.session_year, b.chamber) : undefined;
  const places = term?.district ? [`pa-${term.chamber}-${term.district}`] : [];
  const people = prime ? [prime] : [];
  const label = billLabel(b.bill_id);
  const res = isResolution(b);
  const path = `/bills/${b.session_year}/${b.bill_id}/`;
  const key = `${b.session_year}/${b.bill_id}`;
  const ev = (kind: EventKind, date: string | undefined, title: string, suffix = ""): IssueEvent[] =>
    date ? [{ id: `pa/${key}/${kind}${suffix}`, date, kind, title, about: b.title, path, source_url: b.url, topics, places, people, weight: WEIGHT[kind] }] : [];
  const acts = [...(b.actions ?? [])].filter((a) => a.date).sort((x, y) => x.date!.localeCompare(y.date!) || x.seq - y.seq);
  const out: IssueEvent[] = [];
  out.push(...ev("introduced", acts[0]?.date, `${label} introduced in the ${cap(b.chamber)}`));
  // Only the first time out of committee in each chamber; later re-reports are routine.
  const seen = new Set<string>();
  for (const a of acts) {
    const text = a.action ?? a.full_action;
    const ch = a.chamber === "house" || a.chamber === "senate" ? a.chamber : undefined;
    if (ch && isReport(text) && !seen.has(`r${ch}`)) { seen.add(`r${ch}`); out.push(...ev("out_of_committee", a.date, `${label} out of committee in the ${cap(ch)}`, `/${ch}`)); }
    if (ch && (isPassage(text) || (res && /^Adopted/i.test(text))) && !seen.has(`p${ch}`)) {
      seen.add(`p${ch}`); out.push(...ev("passed_chamber", a.date, `${label} ${res ? "adopted by" : "passed"} the ${cap(ch)}`, `/${ch}`));
    }
    if (a.chamber === "governor" && SIGNED.test(a.full_action) && !seen.has("signed")) seen.add("signed"), out.push(...ev("signed", a.date, `${label} signed into law${b.act_number ? ` (Act ${b.act_number})` : ""}`));
  }
  return out;
}

let cache: IssueEvent[] | null = null;
/** Every event on any issue or flag, newest first. */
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
    if (tags.length && m.circulated_date) out.push(memoEvent(m, tags));
  }
  cache = out.sort(newestFirst);
  return cache;
}

const ORDER: Record<EventKind, number> = { signed: 0, passed_chamber: 1, out_of_committee: 2, introduced: 3, memo: 4 };
const newestFirst = (a: IssueEvent, b: IssueEvent) => b.date.localeCompare(a.date) || ORDER[a.kind] - ORDER[b.kind] || a.id.localeCompare(b.id);

function memoEvent(m: Memo, topics: string[]): IssueEvent {
  const lead = m.sponsors.find((s) => s.seq === 0) ?? m.sponsors[0];
  return { id: `pa/memo/${m.session_year}/${m.memo_id}`, date: m.circulated_date.slice(0, 10), kind: "memo", title: `New memo: ${m.title}`,
    about: m.title, path: `/memos/${m.session_year}/${m.memo_id}/`, source_url: m.url, topics,
    places: lead?.district ? [`pa-${m.chamber}-${lead.district}`] : [], people: lead?.member_id ? [lead.member_id] : [], weight: WEIGHT.memo };
}

/** The broad subjects that can be followed, in the order of shared_areas.csv. */
export const subjects = () => areas().areas.filter((a) => isSubject(a.id));
const SUBJECT_DAYS = 14, SUBJECT_MIN = 100;
let bySubject: Map<string, IssueEvent[]> | null = null;
/**
 * Events on a broad subject, newest first, with the ids events have in the other feeds; `topics` holds subject ids.
 * A bill or memo is in its subject's feed and its second subject's. Everything from the last two weeks is here, however
 * much that is (one day in December 2026 had 137 health memos), and at least 100 events. Reads the last two sessions.
 */
export function subjectEvents(id: string): IssueEvent[] {
  if (!bySubject) {
    bySubject = new Map(subjects().map((s) => [s.id, []]));
    const add = (es: IssueEvent[]) => { for (const e of es) for (const t of e.topics) bySubject!.get(t)!.push(e); };
    const { bills, sessions } = getStore();
    const recent = new Set(sessions.slice(0, 2));
    for (const b of bills) if (recent.has(b.session_year)) { const t = subjectIds(areaOf(b)); if (t.length) add(billEvents(b, t)); }
    for (const m of memos()) { const t = subjectIds(areaOfMemo(m)); if (t.length && m.circulated_date) add([memoEvent(m, t)]); }
    for (const [k, es] of bySubject) {
      es.sort(newestFirst);
      const cutoff = es[0] ? new Date(Date.parse(`${es[0].date}T00:00:00Z`) - SUBJECT_DAYS * 864e5).toISOString().slice(0, 10) : "";
      bySubject.set(k, es.filter((e, i) => i < SUBJECT_MIN || e.date >= cutoff));
    }
  }
  return bySubject.get(id) ?? [];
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

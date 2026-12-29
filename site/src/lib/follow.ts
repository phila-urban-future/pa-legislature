// The wide alert feed: every bill and memo, whatever it is about, with the ids a person could follow. alerts.ts keeps
// the narrower feed (bills and memos on an issue). An event in both has the same id.
// Published as /alerts/all.json. Everything here is read from the records; only `topics` is matched by computer.
import {
  type Action, type Bill, type Chamber, type RollCall,
  type CommitteeMeeting, MEETING_KIND, billLabel, cap, committeeMeetings, committeeName, fmtDate, getStore, meetingCommittees, memos, rollCallId, areaOf, areaOfMemo, subjectIds,
} from "./data";
import { type EventKind, WEIGHT, billEvents } from "./alerts";
import { cpufBill, cpufMemo } from "./cpuf";

export type FollowKind = EventKind | "referred" | "vote" | "concurred" | "failed" | "vetoed" | "meeting_scheduled" | "meeting_changed" | "meeting_off";
export interface FollowEvent {
  id: string;
  date: string;
  /** When the record first showed it: an Eastern date on "introduced" (when known), a UTC time on a committee meeting. */
  seen?: string;
  kind: FollowKind;
  title: string;
  about: string;
  path: string;
  /** The official record, on palegis.us. */
  source_url: string;
  /** Issue and flag ids; empty for most bills. */
  topics: string[];
  /** Broad subjects, the main one first: ids from taxonomy/shared_areas.csv. Empty on a meeting, an honor or an unclassified item. */
  areas: string[];
  /** The lead sponsor's district. */
  places: string[];
  /** The lead sponsor. */
  people: string[];
  cosponsors: string[];
  /** The bill, e.g. "pa/2025/hb2227". Absent on a memo or meeting. */
  bill?: string;
  /** On a committee meeting: the bills its notice names. */
  bills?: string[];
  /** The memo itself, or the memo a bill was circulated as, e.g. "pa/memo/2025/48047". */
  memos: string[];
  /** Committees where it happened, e.g. "pa-house-committee-50". */
  committees: string[];
  tally?: string;
  /** palegis's page for the vote. */
  vote_url?: string;
  /** The roll call in /alerts/votes.json, which has each member's vote. */
  roll_call?: string;
  weight: number;
}

// Committee names differ in case and "&" between a bill's actions and the committee sheet.
const norm = (s: string) => s.toLowerCase().replace(/&/g, " and ").replace(/[^a-z]+/g, " ").trim();
let codes: Map<string, number> | null = null;
function committeeCode(chamber: Chamber, body: string | undefined): number | undefined {
  if (!body) return undefined;
  if (!codes) {
    codes = new Map();
    for (const c of getStore().committees.values()) for (const s of c.sessions) codes.set(`${c.chamber}/${norm(s.name)}`, c.code);
  }
  return codes.get(`${chamber}/${norm(body)}`);
}
export const committeeId = (chamber: Chamber, code: number) => `pa-${chamber}-committee-${code}`;

const REFER = /^(Referred to|Re-referred to|Re-committed to)/i;
const REPORT = /^(Reported|Re-reported)/i;
const isChamber = (c: Action["chamber"]): c is Chamber => c === "house" || c === "senate";
const textOf = (a: Action) => a.action ?? a.full_action;
const memoKey = (session_year: string, id: string) => `pa/memo/${session_year}/${id}`;

function followBill(b: Bill, since: string): FollowEvent[] {
  const t = cpufBill(b.session_year, b.bill_id);
  const own = billEvents(b, [...t.issues, ...t.flags]);
  const key = `pa/${b.session_year}/${b.bill_id}`;
  const label = billLabel(b.bill_id);
  const memo = b.cosponsorship_memo_url?.match(/memoID=(\d+)/)?.[1];
  const shared = {
    about: b.title, path: `/bills/${b.session_year}/${b.bill_id}/`, source_url: b.url, topics: [...t.issues, ...t.flags], areas: subjectIds(areaOf(b)),
    places: own[0]?.places ?? [], people: b.prime_sponsor ? [b.prime_sponsor] : [],
    cosponsors: (b.sponsors ?? []).filter((s) => s.role === "co").map((s) => s.member_id),
    bill: key, memos: memo ? [memoKey(b.session_year, memo)] : [],
  };
  const acts = [...(b.actions ?? [])].filter((a) => a.date).sort((x, y) => x.date!.localeCompare(y.date!) || x.seq - y.seq);
  const idOf = (a: Action) => {
    const code = isChamber(a.chamber) ? committeeCode(a.chamber, a.body) : undefined;
    return code === undefined ? [] : [committeeId(a.chamber as Chamber, code)];
  };
  const nameOf = (a: Action) => (isChamber(a.chamber) ? `${cap(a.chamber)} ${committeeName(a.chamber, committeeCode(a.chamber, a.body), b.session_year)}` : "");
  const out = new Map<string, FollowEvent>();
  const add = (e: Omit<FollowEvent, keyof typeof shared>) => { if (!out.has(e.id)) out.set(e.id, { ...shared, ...e }); };

  // The narrow feed's events, plus the committee each happened in.
  for (const e of own) {
    let committees: string[] = [];
    if (e.kind === "introduced" && acts[0] && REFER.test(textOf(acts[0]))) committees = idOf(acts[0]);
    if (e.kind === "out_of_committee") {
      const a = acts.find((x) => x.date === e.date && e.id.endsWith(`/${x.chamber}`) && REPORT.test(textOf(x)));
      if (a) committees = idOf(a);
    }
    add({ id: e.id, date: e.date, kind: e.kind, title: e.title, weight: e.weight, committees,
      ...(e.kind === "introduced" && b.first_seen ? { seen: b.first_seen } : {}) });
  }

  const reported = new Set<string>(); // first report in each chamber is already in the narrow feed
  acts.forEach((a, i) => {
    const text = textOf(a);
    if (a.chamber === "governor" && /^Vetoed/i.test(a.full_action)) {
      add({ id: `${key}/vetoed`, date: a.date!, kind: "vetoed", title: `${label} vetoed by the Governor`, committees: [], weight: 5 });
    }
    if (!isChamber(a.chamber)) return;
    const ids = idOf(a);
    // A bill's first action is usually its referral: "introduced" carries that committee.
    if (REFER.test(text) && i > 0 && ids.length) {
      add({ id: `${key}/referred/${ids[0]}/${a.date}`, date: a.date!, kind: "referred", title: `${label} sent to ${nameOf(a)}`, committees: ids, weight: 1 });
    }
    if (REPORT.test(text)) {
      const first = /^Reported/i.test(text) && !/request to re-refer/i.test(text) && !reported.has(a.chamber);
      if (first) reported.add(a.chamber);
      else if (ids.length && !/request to re-refer/i.test(text)) {
        add({ id: `${key}/out_of_committee/${ids[0]}/${a.date}`, date: a.date!, kind: "out_of_committee", title: `${label} out of ${nameOf(a)}`, committees: ids, weight: 1 });
      }
    }
    if (/concurred in (House|Senate) amendments/i.test(text)) {
      const other = a.chamber === "house" ? "Senate" : "House";
      add({ id: `${key}/concurred/${a.chamber}/${a.date}`, date: a.date!, kind: "concurred", title: `${label}: ${cap(a.chamber)} agreed to the ${other}'s changes`, committees: [], weight: 3 });
    }
    if (/defeated on final passage/i.test(text)) {
      add({ id: `${key}/failed/${a.chamber}/${a.date}`, date: a.date!, kind: "failed", title: `${label} defeated in the ${cap(a.chamber)}`, committees: [], weight: 3 });
    }
  });

  for (const rc of b.roll_calls ?? []) {
    if (!rc.date || rc.date < since) continue;
    const committees = rc.kind === "committee" && rc.committee_code != null ? [committeeId(rc.chamber, rc.committee_code)] : [];
    // The vote that moved the bill goes on that event instead of standing as a second one.
    const moved = [...out.values()].find((e) => sameVote(e, rc, committees[0]));
    if (moved) { moved.tally = rc.tally; moved.vote_url = rc.url; moved.roll_call = `${key}/vote/${rollCallId(rc)}`; continue; }
    const where = rc.kind === "floor" ? `${cap(rc.chamber)} floor` : `${cap(rc.chamber)} ${committeeName(rc.chamber, rc.committee_code, b.session_year)}`;
    const motion = rc.motion ? `: ${rc.motion.replace(/\s*\((passed|failed)\)$/i, "")}` : "";
    add({ id: `${key}/vote/${rollCallId(rc)}`, date: rc.date, kind: "vote", title: `${label}, ${where} vote${motion} (${rc.tally})`,
      committees, tally: rc.tally, vote_url: rc.url, roll_call: `${key}/vote/${rollCallId(rc)}`, weight: 1 });
  }
  return [...out.values()];
}

/** A committee meeting seen on the schedule before it was held, and the latest change to it. Meetings first seen in
 *  the archive are history, not notice, so they are left out. */
function followMeeting(m: CommitteeMeeting): FollowEvent[] {
  if (!m.first_seen_utc) return [];
  const what = `${meetingCommittees(m)} ${MEETING_KIND[m.kind]} on ${fmtDate(m.date)}`;
  const key = `pa/meeting/${m.session_year}/${m.meeting_key}`;
  const shared = { date: m.date, about: m.description ?? "", path: `/meetings/#${m.meeting_key}`, source_url: m.url, topics: [], areas: [], places: [], people: [], cosponsors: [],
    memos: [], bills: (m.bills ?? []).map((b) => `pa/${m.session_year}/${b}`), committees: m.committees.map((c) => committeeId(c.chamber, c.code)) };
  const out: FollowEvent[] = [{ ...shared, id: key, seen: m.first_seen_utc, kind: "meeting_scheduled", title: `${what}${m.time ? `, ${m.time}` : ""}`, weight: 3 }];
  if (m.changed_utc) {
    const off = { canceled: "canceled", postponed: "postponed", removed: "taken off the schedule" }[m.status as string];
    out.push({ ...shared, id: `${key}/${m.changed_utc}`, seen: m.changed_utc, kind: off ? "meeting_off" : "meeting_changed", weight: 3,
      title: off ? `${what} ${off}` : `${what}: ${m.previous_time ? `now ${m.time}, was ${m.previous_time}` : "back on the schedule"}` });
  }
  return out;
}

/** Every roll call of the `days` before the newest event, with each member's vote. Kept apart from the events, which
 *  would be many times larger with it. */
export function followVotes(days: number) {
  const { cutoff } = windowOf(days);
  return getStore().bills.flatMap((b) => (b.roll_calls ?? []).filter((rc) => rc.date && rc.date >= cutoff && Object.keys(rc.votes).length).map((rc) => {
    const votes: Record<string, string[]> = {};
    for (const [id, v] of Object.entries(rc.votes)) (votes[v] ??= []).push(id);
    const key = `pa/${b.session_year}/${b.bill_id}`;
    return { id: `${key}/vote/${rollCallId(rc)}`, date: rc.date!, bill: key, chamber: rc.chamber,
      ...(rc.kind === "committee" && rc.committee_code != null ? { committee: committeeId(rc.chamber, rc.committee_code) } : {}),
      motion: rc.motion ?? "", tally: rc.tally, vote_url: rc.url, votes };
  })).sort((x, y) => y.date.localeCompare(x.date) || x.id.localeCompare(y.id));
}

/** True when a roll call is the vote behind an event. Other votes (amendments, tabling) stand on their own. */
function sameVote(e: FollowEvent, rc: RollCall, committee: string | undefined): boolean {
  if (e.date !== rc.date || e.tally) return false;
  const m = rc.motion ?? "";
  if (rc.kind === "committee") return e.kind === "out_of_committee" && /^(re-?)?report/i.test(m) && e.committees[0] === committee;
  if (e.kind === "passed_chamber" || e.kind === "failed") {
    if (!e.id.endsWith(`/${rc.chamber}`) && !e.id.includes(`/failed/${rc.chamber}/`)) return false;
    // Resolutions' adoption votes are often listed with no motion.
    return /final passage|uncontested/i.test(m) || (!m && /\/[hs]r\d/.test(e.bill!));
  }
  return e.kind === "concurred" && e.id.includes(`/concurred/${rc.chamber}/`) && /concur/i.test(m);
}

function windowOf(days: number): { newest: string; cutoff: string } {
  const { bills } = getStore();
  // Count back from the newest event rather than the build date, so a rebuild of old records stays the same.
  let newest = memos()[0]?.circulated_date.slice(0, 10) ?? "1970-01-01";
  for (const b of bills) for (const a of b.actions ?? []) if (a.date && a.date > newest && !a.full_action.startsWith("(Remarks")) newest = a.date;
  const cutoff = new Date(Date.parse(`${newest}T00:00:00Z`) - days * 864e5).toISOString().slice(0, 10);
  return { newest, cutoff };
}

/** Every event in the `days` before the newest one, newest first. */
export function followEvents(days: number): { newest: string; events: FollowEvent[] } {
  const { bills } = getStore();
  const { newest, cutoff } = windowOf(days);
  const out: FollowEvent[] = committeeMeetings().filter((m) => m.date >= cutoff).flatMap(followMeeting);
  for (const b of bills) {
    const live = (b.actions ?? []).some((a) => a.date && a.date >= cutoff) || (b.roll_calls ?? []).some((r) => r.date && r.date >= cutoff);
    if (live) out.push(...followBill(b, cutoff).filter((e) => e.date >= cutoff));
  }
  for (const m of memos()) {
    const date = m.circulated_date?.slice(0, 10);
    if (!date || date < cutoff) continue;
    const t = cpufMemo(m.session_year, m.memo_id);
    const lead = m.sponsors.find((s) => s.seq === 0) ?? m.sponsors[0];
    const key = memoKey(m.session_year, m.memo_id);
    out.push({ id: key, date, kind: "memo", title: `New memo: ${m.title}`, about: m.title, path: `/memos/${m.session_year}/${m.memo_id}/`, source_url: m.url,
      topics: [...t.issues, ...t.flags], areas: subjectIds(areaOfMemo(m)), places: lead?.district ? [`pa-${m.chamber}-${lead.district}`] : [],
      people: lead?.member_id ? [lead.member_id] : [],
      cosponsors: m.sponsors.filter((s) => s !== lead && s.member_id).map((s) => s.member_id!), memos: [key], committees: [], weight: WEIGHT.memo });
  }
  out.sort((a, b) => b.date.localeCompare(a.date) || b.weight - a.weight || a.id.localeCompare(b.id));
  return { newest, events: out };
}

// Durable partners: pairs of legislators who co-sponsor bills together far more than is typical, session after
// session. Everything here is worked out from the bills in the record (no resolutions), one chamber at a time.
//
// The yardstick is party-aware. Two Democrats co-sponsor together far more than a Democrat and a Republican do, so a
// pair is compared with pairs of the same mix (D+D, R+R or D+R) in the same chamber and session. For a pair a, b the
// typical count is n(a)·n(b)·T/D, where n is the number of bills each one sponsored, T is the number of joint
// sponsorships among all pairs of that mix and D is the sum of n·n over those pairs.
//
// All bills: a session COUNTS for the pair when they sponsored at least MIN_JOINT bills together and at least RATIO
// times the typical count. A pair is DURABLE when at least 3 sessions count, or both do for a pair that has served
// together only twice.
//
// One Temple (CAP) topic: far fewer bills, so single sessions are too thin to judge. The pair is judged over all
// sessions together: at least TOPIC_MIN joint bills on the topic, at least RATIO times the typical count summed over
// sessions, and joint bills in at least 3 different sessions (2, if only 2 sessions had both working on the topic).
// Here a session COUNTS when they shared at least one bill on the topic.
import { getStore, isResolution, termFor, type Bill, type Chamber } from "./data";
import { capBill } from "./cap";

export const MIN_JOINT = 5;
export const RATIO = 2;
export const TOPIC_MIN = 4;

export interface PairSession { s: string; o: number; e: number; up: boolean }
export interface DurablePair {
  chamber: Chamber;
  a: string; b: string;           // member ids, a < b
  mix: "DR" | "DD" | "RR";
  o: number; e: number;            // joint bills and the typical count, summed over the sessions in `sessions`
  up: number; served: number;      // sessions that count, sessions in `sessions`
  sessions: PairSession[];         // oldest first: sessions in which both sponsored at least one bill counted
  now: boolean;                    // both in this chamber in the latest session
}
type Tally = Omit<DurablePair, "mix" | "up" | "served" | "now">;

const sessionsOf = () => [...new Set(getStore().bills.map((b) => b.session_year))].sort();

/** Joint and typical counts for every pair, per session, over the bills `keep` accepts. */
function tally(keep: (b: Bill) => boolean): Map<string, Tally> {
  const { bills, members } = getStore();
  const sessions = sessionsOf();
  const all = new Map<string, Tally>();
  const partyAt = (id: string, s: string, ch: Chamber) => {
    const p = termFor(members.get(id), s, ch)?.party;
    return p === "D" || p === "R" ? p : undefined;
  };
  const bySession = new Map<string, Bill[]>();
  for (const b of bills) if (!isResolution(b) && keep(b)) {
    const k = `${b.chamber}|${b.session_year}`;
    if (!bySession.has(k)) bySession.set(k, []);
    bySession.get(k)!.push(b);
  }
  for (const ch of ["house", "senate"] as Chamber[]) {
    for (const s of sessions) {
      const n = new Map<string, number>(), party = new Map<string, "D" | "R">(), o = new Map<string, number>();
      for (const b of bySession.get(`${ch}|${s}`) ?? []) {
        const ids = [...new Set((b.sponsors ?? []).map((x) => x.member_id))].filter((id) => {
          const p = partyAt(id, s, ch);
          if (p) party.set(id, p);
          return !!p;
        }).sort();
        for (const id of ids) n.set(id, (n.get(id) ?? 0) + 1);
        for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
          const k = `${ids[i]}|${ids[j]}`;
          o.set(k, (o.get(k) ?? 0) + 1);
        }
      }
      const ms = [...n.keys()].sort();
      const mixOf = (a: string, b: string) => [party.get(a), party.get(b)].sort().join("");
      const T = new Map<string, number>(), D = new Map<string, number>();
      for (let i = 0; i < ms.length; i++) for (let j = i + 1; j < ms.length; j++) {
        const t = mixOf(ms[i], ms[j]);
        T.set(t, (T.get(t) ?? 0) + (o.get(`${ms[i]}|${ms[j]}`) ?? 0));
        D.set(t, (D.get(t) ?? 0) + n.get(ms[i])! * n.get(ms[j])!);
      }
      for (let i = 0; i < ms.length; i++) for (let j = i + 1; j < ms.length; j++) {
        const [a, b] = [ms[i], ms[j]], t = mixOf(a, b);
        const obs = o.get(`${a}|${b}`) ?? 0, e = (n.get(a)! * n.get(b)! * T.get(t)!) / D.get(t)!;
        const key = `${ch}|${a}|${b}`;
        if (!all.has(key)) all.set(key, { chamber: ch, a, b, o: 0, e: 0, sessions: [] });
        const p = all.get(key)!;
        p.o += obs; p.e += e;
        p.sessions.push({ s, o: obs, e, up: false });
      }
    }
  }
  return all;
}

function finish(all: Map<string, Tally>, durable: (p: Tally) => boolean, counts: (x: PairSession) => boolean) {
  const { members } = getStore();
  const sessions = sessionsOf(), latest = sessions[sessions.length - 1];
  const lastParty = (id: string, ch: Chamber) => {
    const t = (members.get(id)?.terms ?? []).filter((x) => x.chamber === ch && (x.party === "D" || x.party === "R")).sort((x, y) => x.session_year.localeCompare(y.session_year));
    return t[t.length - 1]?.party ?? "";
  };
  const isNow = (id: string, ch: Chamber) => !!termFor(members.get(id), latest, ch);
  const pairs: DurablePair[] = [];
  for (const p of all.values()) {
    for (const x of p.sessions) x.up = counts(x);
    if (!durable(p)) continue;
    const up = p.sessions.filter((x) => x.up).length, served = p.sessions.length;
    const mix = [lastParty(p.a, p.chamber), lastParty(p.b, p.chamber)].sort().join("") as DurablePair["mix"];
    pairs.push({ ...p, mix, up, served, now: isNow(p.a, p.chamber) && isNow(p.b, p.chamber) });
  }
  pairs.sort((x, y) => y.up - x.up || y.up / y.served - x.up / x.served || y.o / y.e - x.o / x.e || y.o - x.o);
  return { pairs, sessions };
}

let cache: ReturnType<typeof finish> | null = null;
/** Durable pairs over all bills. */
export function durablePairs() {
  if (cache) return cache;
  const counts = (x: PairSession) => x.o >= MIN_JOINT && x.o >= RATIO * x.e;
  cache = finish(tally(() => true), (p) => {
    const up = p.sessions.filter(counts).length;
    return up >= 3 || (up === 2 && p.sessions.length === 2);
  }, counts);
  return cache;
}

const topicCache = new Map<string, ReturnType<typeof finish>>();
/** Durable pairs on one Temple (CAP) topic, by its major code. */
export function topicPairs(major: string) {
  if (topicCache.has(major)) return topicCache.get(major)!;
  const counts = (x: PairSession) => x.o > 0;
  const out = finish(tally((b) => capBill(b.session_year, b.bill_id)?.major === major), (p) => {
    const up = p.sessions.filter(counts).length;
    return p.o >= TOPIC_MIN && p.o >= RATIO * p.e && (up >= 3 || (up === 2 && p.sessions.length === 2));
  }, counts);
  topicCache.set(major, out);
  return out;
}

/** The number of bills (not resolutions) on each Temple topic, over all sessions. */
export function topicBillCounts() {
  const n = new Map<string, number>();
  for (const b of getStore().bills) {
    if (isResolution(b)) continue;
    const m = capBill(b.session_year, b.bill_id)?.major;
    if (m) n.set(m, (n.get(m) ?? 0) + 1);
  }
  return n;
}

/** Pairs as compact rows for a page or a JSON file, and the members they name. */
export function pairRows(pairs: DurablePair[], digits = 1) {
  const { members } = getStore();
  const people: Record<string, { name: string; party: Record<string, string> }> = {};
  for (const p of pairs) for (const id of [p.a, p.b]) {
    if (people[id]) continue;
    const m = members.get(id);
    const party: Record<string, string> = {};
    for (const t of [...(m?.terms ?? [])].sort((x, y) => x.session_year.localeCompare(y.session_year))) if (t.party) party[t.chamber] = t.party;
    people[id] = { name: m?.full_name ?? id, party };
  }
  // A page that re-adds these across sessions needs more digits, or rounding tips pairs over the line.
  const r1 = (x: number) => Math.round(x * 10 ** digits) / 10 ** digits;
  const rows = pairs.map((p) => ({
    c: p.chamber, a: p.a, b: p.b, m: p.mix, o: p.o, e: r1(p.e), up: p.up, sv: p.served, now: p.now ? 1 : 0,
    s: Object.fromEntries(p.sessions.map((x) => [x.s, [x.o, r1(x.e), x.up ? 1 : 0]])),
  }));
  return { rows, people };
}

/** Every pair with at least one session that could count, so the Partners page can re-judge any range of years
 *  in the browser. `major` limits to one Temple topic. */
export function candidatePairs(major?: string) {
  const counts = (x: PairSession) => major ? x.o >= 2 && x.o >= RATIO * x.e : x.o >= MIN_JOINT && x.o >= RATIO * x.e;
  const keep = major ? (b: Bill) => capBill(b.session_year, b.bill_id)?.major === major : () => true;
  const anyShared = (x: PairSession) => x.o > 0;
  // Topic strips mark every session with a shared bill; all-bills strips mark sessions that count.
  // On a topic a pair can also qualify on single bills spread over several sessions.
  const spread = (p: Tally) => !!major && p.o >= TOPIC_MIN && p.sessions.filter(anyShared).length >= 2;
  return finish(tally(keep), (p) => p.sessions.some(counts) || spread(p), major ? anyShared : counts);
}

/** Every pair with at least one bill together, for the "most bills together" view: raw counts, no bar to clear. */
export function sharingPairs(major?: string) {
  const keep = major ? (b: Bill) => capBill(b.session_year, b.bill_id)?.major === major : () => true;
  return finish(tally(keep), (p) => p.o > 0, (x) => x.o > 0);
}

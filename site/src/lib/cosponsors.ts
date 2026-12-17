// Durable partners: pairs of legislators who co-sponsor bills together far more than is typical, session after
// session. Everything here is worked out from the bills in the record (no resolutions), one chamber at a time.
//
// The yardstick is party-aware. Two Democrats co-sponsor together far more than a Democrat and a Republican do, so a
// pair is compared with pairs of the same mix (D+D, R+R or D+R) in the same chamber and session. For a pair a, b the
// typical count is n(a)·n(b)·T/D, where n is the number of bills each one sponsored, T is the number of joint
// sponsorships among all pairs of that mix and D is the sum of n·n over those pairs. A session COUNTS for the pair
// when they sponsored at least MIN_JOINT bills together and at least RATIO times the typical count. A pair is
// DURABLE when at least 3 sessions count, or when every session they have served together counts and there are 2.
import { getStore, isResolution, termFor, type Chamber } from "./data";

export const MIN_JOINT = 5;
export const RATIO = 2;

export interface PairSession { s: string; o: number; e: number; up: boolean }
export interface DurablePair {
  chamber: Chamber;
  a: string; b: string;           // member ids, a < b
  mix: "DR" | "DD" | "RR";
  o: number; e: number;            // joint bills and the typical count, summed over sessions served together
  up: number; served: number;      // sessions that count, sessions served together
  sessions: PairSession[];         // oldest first
  now: boolean;                    // both in this chamber in the latest session
}

let cache: { pairs: DurablePair[]; sessions: string[] } | null = null;

export function durablePairs() {
  if (cache) return cache;
  const { bills, members } = getStore();
  const sessions = [...new Set(bills.map((b) => b.session_year))].sort();
  const latest = sessions[sessions.length - 1];
  const all = new Map<string, Omit<DurablePair, "mix" | "up" | "served" | "now">>();
  const partyAt = (id: string, s: string, ch: Chamber) => {
    const p = termFor(members.get(id), s, ch)?.party;
    return p === "D" || p === "R" ? p : undefined;
  };
  for (const ch of ["house", "senate"] as Chamber[]) {
    for (const s of sessions) {
      const n = new Map<string, number>(), party = new Map<string, "D" | "R">(), o = new Map<string, number>();
      for (const b of bills) {
        if (b.session_year !== s || b.chamber !== ch || isResolution(b)) continue;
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
      const mixOf = (a: string, b: string) => [party.get(a), party.get(b)].sort().join("") as DurablePair["mix"];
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
        p.sessions.push({ s, o: obs, e, up: obs >= MIN_JOINT && obs >= RATIO * e });
      }
    }
  }
  const lastParty = (id: string, ch: Chamber) => {
    const t = (members.get(id)?.terms ?? []).filter((x) => x.chamber === ch && (x.party === "D" || x.party === "R")).sort((x, y) => x.session_year.localeCompare(y.session_year));
    return t[t.length - 1]?.party ?? "";
  };
  const pairs: DurablePair[] = [];
  for (const p of all.values()) {
    const up = p.sessions.filter((x) => x.up).length, served = p.sessions.length;
    if (!(up >= 3 || (up === 2 && served === 2))) continue;
    const mix = [lastParty(p.a, p.chamber), lastParty(p.b, p.chamber)].sort().join("") as DurablePair["mix"];
    const now = p.sessions.some((x) => x.s === latest);
    pairs.push({ ...p, mix, up, served, now });
  }
  pairs.sort((x, y) => y.up - x.up || y.up / y.served - x.up / x.served || y.o / y.e - x.o / x.e);
  cache = { pairs, sessions };
  return cache;
}

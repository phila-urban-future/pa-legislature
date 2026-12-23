// What a member page compares, per member, session and chamber: votes against their party and co-sponsorships across
// party lines, each beside the median colleague of the same party and chamber.
import { type Chamber, type Member, getStore, isResolution } from "./data";
import { partyIn } from "./lawmaking";
import { partySplit } from "./votes";

export interface SessionRecord {
  /** Aye-or-nay votes, floor and committee, and those against most of their own party. */
  cast: number; broke: number;
  /** Bills (not resolutions) co-sponsored, and those whose prime sponsor is in the other party. */
  co: number; coOther: number;
}
const MIN = 20; // below this many votes or bills, no rate

let recs: Map<string, SessionRecord> | null = null;
export function records() {
  if (recs) return recs;
  recs = new Map();
  const at = (id: string, s: string, c: Chamber) => {
    const k = `${id}/${s}/${c}`;
    if (!recs!.has(k)) recs!.set(k, { cast: 0, broke: 0, co: 0, coOther: 0 });
    return recs!.get(k)!;
  };
  for (const b of getStore().bills) {
    if (!isResolution(b)) {
      const from = partyIn(b.prime_sponsor, b.session_year, b.chamber);
      for (const s of b.sponsors ?? []) if (s.role === "co" && s.member_id) {
        const r = at(s.member_id, b.session_year, b.chamber), mine = partyIn(s.member_id, b.session_year, b.chamber);
        r.co++;
        if (mine && from && mine !== from) r.coOther++;
      }
    }
    for (const rc of b.roll_calls ?? []) {
      const split = partySplit(b, rc);
      for (const [id, v] of Object.entries(rc.votes)) {
        if (v !== "Ayes" && v !== "Nays") continue;
        const r = at(id, b.session_year, rc.chamber), own = split[partyIn(id, b.session_year, rc.chamber) ?? ""];
        r.cast++;
        if (own && own.Ayes !== own.Nays && (own.Ayes > own.Nays ? "Ayes" : "Nays") !== v) r.broke++;
      }
    }
  }
  return recs;
}
export const breakRate = (r?: SessionRecord) => (r && r.cast >= MIN ? (100 * r.broke) / r.cast : null);
export const crossRate = (r?: SessionRecord) => (r && r.co >= MIN ? (100 * r.coOther) / r.co : null);

const typ = new Map<string, number | null>();
/** Median rate among members of one party in one chamber and session. */
export function typical(kind: "break" | "cross", session: string, chamber: Chamber, party?: string): number | null {
  const key = `${kind}/${session}/${chamber}/${party}`;
  if (!typ.has(key)) {
    const rate = kind === "break" ? breakRate : crossRate;
    const xs = [...getStore().members.values()].filter((m: Member) => partyIn(m.member_id, session, chamber) === party)
      .map((m) => rate(records().get(`${m.member_id}/${session}/${chamber}`))).filter((x): x is number => x !== null).sort((a, b) => a - b);
    const h = xs.length >> 1;
    typ.set(key, !xs.length ? null : xs.length % 2 ? xs[h] : (xs[h - 1] + xs[h]) / 2);
  }
  return typ.get(key)!;
}
/** "0.4%", "12%"; never "0%" when there was at least one. */
export const rateLabel = (r: number | null) => (r === null ? "–" : r === 0 ? "0%" : r < 0.1 ? "<0.1%" : r < 10 ? `${r.toFixed(1)}%` : `${Math.round(r)}%`);

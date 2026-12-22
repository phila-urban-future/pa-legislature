// "Wrapped": one finished session, told as counts. The per-member version is components/MemberWrapped.astro and the
// whole-session version is pages/wrapped/. Everything here is computed from the records; the rules are:
//   - A bill's farthest step is read from the actions of the chamber it started in. A vote that defeated it, or a
//     passage vote later reconsidered, doesn't count as passing unless a later vote passed it.
//   - "Reported" means a committee of its own chamber sent it out at least once, even if another committee got it next.
//   - Signing dates come from the action's text. Its `date` field can be a day or so later.
//   - Party-line figures use analysis/blocs.py's rule: final-passage votes with at least 10% of votes on the losing side
//     where most Democrats and most Republicans voted opposite ways; identical splits on one day count once.
//     One difference: when a caucus splits exactly evenly it has no majority to break with, so that vote is left out here,
//     while blocs.py reads the tie as a No majority. That is one House and one Senate vote in 2025-26.
import { type Bill, type Chamber, type Member, type RollCall, areaName, areaOf, billLabel, getStore, isResolution } from "./data";
import { plainTitle } from "./votes";

export const WRAPPED = "2025";
export const WRAPPED_LABEL = "2025–26";

/** 0 never left committee · 1 reported, never passed its chamber · 2 passed its chamber, not enacted · 3 became law. */
export type Far = 0 | 1 | 2 | 3;
export function farOf(b: Bill): Far {
  if (b.outcome === "passed") return 3;
  let reported = false, passed = false;
  for (const a of [...(b.actions ?? [])].sort((x, y) => x.seq - y.seq)) {
    if (a.chamber !== b.chamber) continue;
    const t = a.action ?? a.full_action;
    if (/^Reported/i.test(t)) reported = true;
    if (/final passage/i.test(t)) passed = !/defeated|reconsidered/i.test(t);
  }
  return passed ? 2 : reported ? 1 : 0;
}
/** Passed both chambers in some form without becoming law. */
export function passedBoth(b: Bill): boolean {
  const ok: Record<string, boolean> = {};
  for (const a of [...(b.actions ?? [])].sort((x, y) => x.seq - y.seq)) {
    const t = a.action ?? a.full_action;
    if (/final passage/i.test(t) && a.chamber) ok[a.chamber] = !/defeated|reconsidered/i.test(t);
  }
  return !!ok.house && !!ok.senate && b.outcome !== "passed";
}
/** Budget bills: yearly appropriations, funding for state-related universities, and the capital budget. */
export const isBudget = (b: Bill) => /^An Act (?:making (?:an )?appropriations?\b|to provide appropriations\b|providing for (?:funding for|the capital budget))/i.test(b.title);
export const isCeremonial = (b: Bill) => isResolution(b) && areaOf(b)?.area_id === "ceremonial";
export const bills = () => getStore().bills.filter((b) => b.session_year === WRAPPED);
export const title = (b: Bill) => plainTitle(b).replace(/&#\d+;|\u200b/g, "").trim();
export const subject = (b: Bill) => areaName(areaOf(b)?.area_id ?? "other");

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
export function signedOn(b: Bill): string | undefined {
  const a = (b.actions ?? []).find((x) => /^Approved by the Governor/i.test(x.full_action));
  const m = a?.full_action.match(/([A-Z][a-z]{2})[a-z]*\.? (\d{1,2}), (\d{4})/);
  return m ? `${m[3]}-${String(MONTHS.indexOf(m[1].toLowerCase()) + 1).padStart(2, "0")}-${m[2].padStart(2, "0")}` : a?.date;
}

export const seat = (m: Member | undefined) => m?.terms.find((t) => t.session_year === WRAPPED);
export const party = (id?: string) => (id ? seat(getStore().members.get(id))?.party : undefined);
export const median = (xs: number[]) => {
  const s = [...xs].sort((a, b) => a - b), h = s.length >> 1;
  return !s.length ? 0 : s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2;
};

/** "93%", but never a rounded 100% for someone who broke with their party at least once. */
export const loyalty = (s: Split) => { const r = Math.round((100 * (s.cast - s.broke)) / s.cast); return r === 100 && s.broke ? "over 99%" : `${r}%`; };
export interface Split { cast: number; broke: number }
export interface FloorStats { votes: number; unanimous: number; split: number; ties: number; decisions: Record<Chamber, number>; by: Map<string, Split> }
let floorCache: FloorStats | null = null;
export function floor(): FloorStats {
  if (floorCache) return floorCache;
  const out: FloorStats = { votes: 0, unanimous: 0, split: 0, ties: 0, decisions: { house: 0, senate: 0 }, by: new Map() };
  const seen = new Set<string>();
  for (const b of bills()) for (const rc of b.roll_calls ?? []) {
    if (rc.kind !== "floor") continue;
    const v = Object.entries(rc.votes).filter(([, x]) => x === "Ayes" || x === "Nays").sort(([a], [c]) => (a < c ? -1 : 1));
    const nays = v.filter(([, x]) => x === "Nays").length, ayes = v.length - nays;
    if (!v.length) continue;
    out.votes++;
    if (!nays || !ayes) out.unanimous++;
    if (ayes === nays) out.ties++;
    const t: Record<string, number> = { D: 0, R: 0 };
    for (const [id, x] of v) t[party(id) ?? "?"] = (t[party(id) ?? "?"] ?? 0) + (x === "Ayes" ? 1 : -1);
    if (t.D * t.R >= 0) continue;
    out.split++;
    if (!isFinal(rc) || v.length < (rc.chamber === "house" ? 100 : 25) || Math.min(ayes, nays) < v.length * 0.1) continue;
    const key = `${rc.chamber}${rc.date}${JSON.stringify(v)}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.decisions[rc.chamber]++;
    for (const [id, x] of v) {
      const p = party(id);
      if (!p || !t[p]) continue;
      const s = out.by.get(id) ?? { cast: 0, broke: 0 };
      s.cast++;
      if ((t[p] > 0) !== (x === "Ayes")) s.broke++;
      out.by.set(id, s);
    }
  }
  return (floorCache = out);
}
const isFinal = (rc: RollCall) => /final passage/i.test(rc.motion ?? "");

export interface MemberWrap {
  bills: Bill[]; resolutions: Bill[]; adopted: number; far: number[];
  subjects: [string, number][]; split?: Split; signed: number; signedOther: number; partner?: { id: string; name: string; n: number };
  typical: { of: string; bills: number; passed: number; laws: number }; sharedWith: string[];
}
const primeOf = (() => {
  let c: Map<string, Bill[]> | null = null;
  return (id: string) => {
    if (!c) { c = new Map(); for (const b of bills()) if (b.prime_sponsor) c.set(b.prime_sponsor, [...(c.get(b.prime_sponsor) ?? []), b]); }
    return c.get(id) ?? [];
  };
})();
const farCache = new Map<Bill, Far>();
export const far = (b: Bill): Far => { if (!farCache.has(b)) farCache.set(b, farOf(b)); return farCache.get(b)!; };
const typicalCache = new Map<string, MemberWrap["typical"]>();

export function memberWrap(m: Member): MemberWrap | null {
  const t = seat(m), items = primeOf(m.member_id);
  if (!t || !items.length) return null;
  const own = items.filter((b) => !isResolution(b)), resolutions = items.filter(isResolution);
  const all = [...getStore().members.values()];
  const key = `${t.chamber}/${t.party}`;
  if (!typicalCache.has(key)) {
    const peers = all.filter((x) => { const s = seat(x); return s?.chamber === t.chamber && s.party === t.party; }).map((x) => primeOf(x.member_id).filter((b) => !isResolution(b)));
    typicalCache.set(key, {
      of: `${t.chamber === "house" ? "House" : "Senate"} ${t.party === "D" ? "Democrat" : "Republican"}`,
      bills: median(peers.map((p) => p.length)), passed: median(peers.map((p) => p.filter((b) => far(b) >= 2).length)), laws: median(peers.map((p) => p.filter((b) => far(b) === 3).length)),
    });
  }
  const count = new Map<string, number>();
  for (const b of own) count.set(subject(b), (count.get(subject(b)) ?? 0) + 1);
  // Bills other members introduced that this member co-sponsored, and the other-party member whose bills they joined most.
  let signed = 0, signedOther = 0;
  const partners = new Map<string, number>();
  for (const { bill: b, role } of getStore().sponsoredBy.get(m.member_id) ?? []) {
    if (b.session_year !== WRAPPED || role !== "co" || isResolution(b)) continue;
    signed++;
    const p = party(b.prime_sponsor);
    if (p && t.party && p !== t.party) { signedOther++; partners.set(b.prime_sponsor!, (partners.get(b.prime_sponsor!) ?? 0) + 1); }
  }
  const top = [...partners].sort((a, b) => b[1] - a[1]);
  return {
    bills: own, resolutions, adopted: resolutions.filter((b) => b.outcome === "passed").length,
    far: [0, 1, 2, 3].map((f) => own.filter((b) => far(b) === f).length),
    subjects: [...count].sort((a, b) => b[1] - a[1]), split: floor().by.get(m.member_id), signed, signedOther,
    // Named only when it's a clear first and more than a couple of bills.
    partner: top[0] && top[0][1] >= 3 && top[0][1] !== top[1]?.[1] ? { id: top[0][0], n: top[0][1], name: getStore().members.get(top[0][0])?.full_name ?? top[0][0] } : undefined,
    typical: typicalCache.get(key)!,
    sharedWith: all.filter((x) => { const s = seat(x); return x.member_id !== m.member_id && s?.chamber === t.chamber && s.district === t.district; }).map((x) => x.full_name),
  };
}
export { billLabel };

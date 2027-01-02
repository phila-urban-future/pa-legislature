// How bills fare: co-sponsors and passage, how long passage takes, and when in a session bills become law.
//
// Only complete sessions count (a session ends November 30 of its second year), so a session still under way can't
// make bills look like they died. Bills, not resolutions, and not budget bills (see isBudget in lawmaking.ts): those
// are written by leadership, rarely carry co-sponsors and nearly always pass, which would blur every comparison here.
// "Passed both chambers" includes bills the governor vetoed and constitutional amendments sent to the voters.

import { type Bill, type Chamber, getStore, isResolution } from "./data";
import { isBudget } from "./lawmaking";

export const RANGES: [string, number, number][] = [
  ["0", 0, 0], ["1–5", 1, 5], ["6–10", 6, 10], ["11–20", 11, 20], ["21–30", 21, 30], ["31–50", 31, 50], ["51+", 51, Infinity],
];
export const DAY_RANGES: [string, number, number][] = [
  ["Under 3 months", 0, 91], ["3–6 months", 92, 182], ["6–12 months", 183, 365], ["1–2 years", 366, Infinity],
];

export interface BillRow {
  session: string; bill: string; chamber: Chamber; cosponsors: number;
  outcome: Bill["outcome"]; passedBoth: boolean;
  introduced?: string; law?: string; days?: number;
}

const PASSED: Bill["outcome"][] = ["passed", "vetoed", "passed-both-chambers", "approved-by-voters"];
const SIGNED = /^(Approved by the Governor|Became law without)/i;
const complete = (session: string, today: string) => today > `${Number(session) + 1}-11-30`;
const median = (xs: number[]) => {
  if (!xs.length) return 0;
  const s = [...xs].sort((a, b) => a - b);
  return s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
};
const dayDiff = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);

let cache: ReturnType<typeof compute> | null = null;
export const billStats = () => (cache ??= compute());

function compute() {
  const today = new Date().toISOString().slice(0, 10);
  const rows: BillRow[] = [];
  for (const b of getStore().bills) {
    if (isResolution(b) || isBudget(b) || !complete(b.session_year, today)) continue;
    const dated = [...(b.actions ?? [])].filter((a) => a.date).sort((x, y) => x.seq - y.seq);
    const introduced = dated[0]?.date;
    const law = b.outcome === "passed" ? dated.find((a) => SIGNED.test(a.full_action))?.date : undefined;
    rows.push({
      session: b.session_year, bill: b.bill_id, chamber: b.chamber,
      cosponsors: (b.sponsors ?? []).filter((s) => s.role === "co").length,
      outcome: b.outcome, passedBoth: PASSED.includes(b.outcome),
      introduced, law, days: introduced && law ? dayDiff(introduced, law) : undefined,
    });
  }
  const sessions = [...new Set(rows.map((r) => r.session))].sort();

  const chambers = (["house", "senate"] as Chamber[]).map((chamber) => {
    const rs = rows.filter((r) => r.chamber === chamber);
    const yes = rs.filter((r) => r.passedBoth), no = rs.filter((r) => !r.passedBoth);
    const ranges = RANGES.map(([label, lo, hi]) => {
      const inR = (r: BillRow) => r.cosponsors >= lo && r.cosponsors <= hi;
      const p = yes.filter(inR).length, n = no.filter(inR).length;
      return { label, passed: p, notPassed: n, shareOfPassed: yes.length ? p / yes.length : 0, shareOfNot: no.length ? n / no.length : 0, rate: p + n ? p / (p + n) : 0 };
    }).filter((x) => x.passed + x.notPassed > 0);
    return { chamber, bills: rs.length, passed: yes.length, medianPassed: median(yes.map((r) => r.cosponsors)), medianNot: median(no.map((r) => r.cosponsors)), ranges };
  });

  const laws = rows.filter((r) => r.law && r.days !== undefined && r.days >= 0);
  const days = DAY_RANGES.map(([label, lo, hi]) => ({ label, n: laws.filter((r) => r.days! >= lo && r.days! <= hi).length }));
  // Month of the two-year session in which each bill became law: 0 = January of the first year.
  const byMonth = Array.from({ length: 24 }, (_, i) => ({ i, year: i < 12 ? 1 : 2, month: i % 12, n: 0 }));
  for (const r of laws) {
    const y = Number(r.law!.slice(0, 4)) - Number(r.session), m = Number(r.law!.slice(5, 7)) - 1;
    if (y === 0 || y === 1) byMonth[y * 12 + m].n++;
  }
  const share = (f: (x: (typeof byMonth)[number]) => boolean) => laws.length ? byMonth.filter(f).reduce((a, x) => a + x.n, 0) / laws.length : 0;

  return {
    sessions, rows, chambers,
    totals: { bills: rows.length, passedBoth: rows.filter((r) => r.passedBoth).length, enacted: rows.filter((r) => r.outcome === "passed").length, laws: laws.length, medianDays: median(laws.map((r) => r.days!)) },
    days, byMonth,
    summerShare: share((x) => x.month === 5 || x.month === 6),
    lateShare: share((x) => x.year === 2 && x.month >= 9),
  };
}

// CPUF issues: housing and transportation subjects, named the way people who work on them talk, from taxonomy/cap
// (built by taxonomy/cap/build_issues.py). A bill or memo can have several issues, plus flags for subjects newer than
// Temple's codes and for bills that only name a road or bridge. They use Temple's codes, so they are CC BY-NC-SA 4.0
// like the Temple topics: show the credit line (CapCredit.astro) wherever they appear.
import path from "node:path";
import { DATA_DIR, getStore, memos, readCsv } from "./data";

export interface CpufIssue { id: string; group: "housing" | "transportation"; name: string; about: string }
export interface CpufTags { issues: string[]; flags: string[] }

/** Flags: what a bill is about where Temple's codes have no place for it, and road and bridge namings. */
export const CPUF_FLAGS: Record<string, string> = {
  short_term_rentals: "Short-term rentals",
  data_centers: "Data centers",
  ai: "Artificial intelligence",
  open_data: "Open data & public records",
  digital_privacy: "Digital privacy",
  drones: "Drones & delivery robots",
  broadband: "Broadband",
  cannabis: "Cannabis",
  covid: "COVID-19",
  naming: "Names a road or bridge",
};
export const CPUF_GROUPS = { housing: "Housing", transportation: "Transportation" } as const;

const dir = path.join(DATA_DIR, "taxonomy", "cap");
let cache: { issues: CpufIssue[]; bill: Map<string, CpufTags>; memo: Map<string, CpufTags> } | null = null;
function load() {
  if (cache) return cache;
  const tags = (r: Record<string, string>): CpufTags => ({ issues: r.issues.split(";").filter(Boolean), flags: r.flags.split(";").filter(Boolean) });
  cache = {
    issues: readCsv(path.join(dir, "issues.csv")).map((r) => ({ id: r.issue_id, group: r.group as CpufIssue["group"], name: r.name, about: r["what belongs"] })),
    bill: new Map(readCsv(path.join(dir, "bill_issues.csv")).map((r) => [`${r.session_year}/${r.bill_id}`, tags(r)])),
    memo: new Map(readCsv(path.join(dir, "memo_issues.csv")).map((r) => [`${r.session_year}/${r.memo_id}`, tags(r)])),
  };
  return cache;
}

export const cpufIssues = () => load().issues;
export const cpufIssue = (id: string) => load().issues.find((i) => i.id === id);
export const cpufName = (id: string) => cpufIssue(id)?.name ?? CPUF_FLAGS[id] ?? id;
const NONE: CpufTags = { issues: [], flags: [] };
export const cpufBill = (session_year: string, bill_id: string) => load().bill.get(`${session_year}/${bill_id}`) ?? NONE;
export const cpufMemo = (session_year: string, memo_id: string) => load().memo.get(`${session_year}/${memo_id}`) ?? NONE;
/** Every tagged bill key ("2023/hb100") with an issue or flag. */
export const cpufBillKeys = (tag: string) => [...load().bill].filter(([, t]) => t.issues.includes(tag) || t.flags.includes(tag)).map(([k]) => k);

/** The bills with an issue or flag. */
export function cpufBills(tag: string) {
  const keys = new Set(cpufBillKeys(tag));
  return getStore().bills.filter((b) => keys.has(`${b.session_year}/${b.bill_id}`));
}
/** The memos with an issue or flag. */
export function cpufMemos(tag: string) {
  return memos().filter((m) => { const t = cpufMemo(m.session_year, m.memo_id); return t.issues.includes(tag) || t.flags.includes(tag); });
}

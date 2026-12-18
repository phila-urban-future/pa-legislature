// Comparative Agendas Project (CAP) topics, from taxonomy/cap (built by taxonomy/cap/build_cap.py).
// Temple University's Pennsylvania Policy Database Project coded every bill from 1979 through 2016; bills it
// coded keep Temple's code, and the rest, with every memo, are a model's guess trained on Temple's codes.
// Temple's codes are CC BY-NC-SA 4.0, and so is everything built from them: wherever they appear, show the short
// credit line (CapCredit.astro); the data page and taxonomy/cap/README.md carry the full credit.
import path from "node:path";
import { DATA_DIR, readCsv } from "./data";

export interface CapLabel { major: string; sub: string; basis: string; score: number | null }
export interface CapTopic { code: string; major: string; name: string }

export const CAP_CREDIT = {
  text: "Temple topics are the Comparative Agendas Project codes from Temple University\u2019s Pennsylvania Policy Database Project (Joseph P. McLaughlin, principal investigator), used under CC BY-NC-SA 4.0. Bills Temple coded through 2016 carry its codes; newer bills and memos are a computer\u2019s best match, trained on Temple\u2019s work, and are sometimes wrong.",
  about: "https://github.com/phila-urban-future/pa-legislature-data/tree/main/taxonomy/cap",
  temple: "https://comparativeagendas.net/pennsylvania",
  license: "https://creativecommons.org/licenses/by-nc-sa/4.0/",
};

const dir = path.join(DATA_DIR, "taxonomy", "cap");
let cache: { topics: Map<string, CapTopic>; memo: Map<string, CapLabel>; bill: Map<string, CapLabel> } | null = null;
function load() {
  if (cache) return cache;
  const label = (r: Record<string, string>): CapLabel => ({ major: r.major, sub: r.subtopic, basis: r.basis, score: r.score === "" ? null : Number(r.score) });
  cache = {
    topics: new Map(readCsv(path.join(dir, "topics.csv")).map((r) => [r.code, { code: r.code, major: r.major, name: r.name }])),
    memo: new Map(readCsv(path.join(dir, "memo_topics.csv")).map((r) => [r.memo_id, label(r)])),
    bill: new Map(readCsv(path.join(dir, "bill_topics.csv")).map((r) => [`${r.session_year}/${r.bill_id}`, label(r)])),
  };
  return cache;
}

export const capMemo = (memo_id: string) => load().memo.get(memo_id);
export const capBill = (session_year: string, bill_id: string) => load().bill.get(`${session_year}/${bill_id}`);
export const capTopics = () => load().topics;
/** A topic's or subtopic's name as Temple wrote it. */
export const capName = (code: string) => (load().topics.get(code)?.name ?? code).replace(/\s*\((?:includes|multiple)[^)]*\)?$/i, "");
/** Subtopics under a topic, in code order. */
export const capSubs = (major: string) => [...load().topics.values()].filter((t) => t.major === major && t.code !== major);
/** The label's most specific useful name: the subtopic, unless it is a general or other catch-all. */
export function capShort(l: CapLabel): string {
  const s = l.sub ? capName(l.sub) : "";
  return !s || /^(General|Other)\b/.test(s) ? capName(l.major) : s;
}
/** Temple's own code, a bill's label, or a model guess it scored as likely. A score below 0 is a coin flip. */
export const capSure = (l: CapLabel) => l.basis === "temple" || (l.score ?? 0) >= 0;
export const capBasisText = (l: CapLabel) => l.basis === "temple" ? "Temple's own code"
  : l.basis.startsWith("bill:") ? `from the bill it became, ${l.basis.slice(5).toUpperCase()}`
  : l.basis.startsWith("claude:") ? "coded by Claude (AI) where the computer match was unsure; moderate confidence"
  : capSure(l) ? "a computer's best match" : "a computer's guess, low confidence";
// A label inherited from a bill keeps that bill's score, so a weak guess stays marked as one.

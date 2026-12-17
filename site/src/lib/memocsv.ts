// One session's co-sponsorship memos as CSV: one line per memo, with its issue labels, who circulated it and
// links to its page here and on palegis.us. Served whole at /memos/<session>.csv; the memo list and the stats page
// fetch that file and keep the lines for the memos their filters show. Line breaks inside fields are flattened
// to spaces so that every memo is exactly one line, and memo_id comes first, bare, for the pages to match on.
// The temple_* columns are Temple University's CAP topics (lib/cap.ts), CC BY-NC-SA 4.0: the data page says so.
import { getStore, memos } from "./data";
import { regionGroup } from "./regions";
import { HOUSING, URBANISM, memoTopics } from "./topics";
import { capBasisText, capMemo, capName } from "./cap";

const MIX_LABEL: Record<string, string> = { D: "Democrats only", both: "Both parties", R: "Republicans only" };

/** A CSV field: quoted when it needs to be, and kept from starting a spreadsheet formula. */
function cell(v: unknown): string {
  let s = String(v ?? "").replace(/\s*[\r\n]+\s*/g, " ").trim();
  if (/^[=+@\t-]/.test(s) && !/^-?\d+(\.\d+)?$/.test(s)) s = `'${s}`;
  return /[",]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export const MEMO_CSV_FIELDS = [
  "memo_id", "circulated_date", "chamber", "title", "circulated_by", "party", "district", "region",
  "issue_area", "housing", "urbanism", "temple_topic", "temple_subtopic", "temple_basis", "signers", "parties_on_memo", "cosigners", "introduced_as", "memo_page", "palegis_url",
];

export async function memoCsv(session: string, siteRoot: string): Promise<string> {
  const { members } = getStore();
  const topics = await memoTopics();
  const name = (s: { member_id?: string; palegis_name?: string }) => (s.member_id && members.get(s.member_id)?.full_name) || s.palegis_name || s.member_id || "";
  const lines = memos().filter((m) => m.session_year === session).map((m) => {
    const lead = m.sponsors.find((s) => s.seq === 0) ?? m.sponsors[0];
    const parties = new Set(m.sponsors.map((s) => s.party));
    const mix = parties.has("D") && parties.has("R") ? "both" : parties.has("R") ? "R" : "D";
    const t = topics.get(m.memo_id);
    const area = t && t.area !== "other" && t.area !== "ceremonial" ? t.areaName : "";
    const cp = capMemo(m.memo_id);
    return [
      m.memo_id, m.circulated_date, m.chamber, m.title, lead ? name(lead) : "", lead?.party ?? "", lead?.district ?? "",
      regionGroup(m.chamber, lead?.district) ?? "", area, t?.housing ? HOUSING[t.housing] ?? t.housing : "", t?.urb ? URBANISM[t.urb] ?? t.urb : "",
      cp ? capName(cp.major) : "", cp?.sub ? capName(cp.sub) : "", cp ? capBasisText(cp) : "",
      m.sponsors.length, MIX_LABEL[mix], m.sponsors.filter((s) => s !== lead).map((s) => `${name(s)} (${s.party ?? "?"})`).join("; "),
      m.introduced_as ?? "", `${siteRoot}/memos/${m.session_year}/${m.memo_id}/`, m.url,
    ].map(cell).join(",");
  });
  return [MEMO_CSV_FIELDS.join(","), ...lines].join("\n") + "\n";
}

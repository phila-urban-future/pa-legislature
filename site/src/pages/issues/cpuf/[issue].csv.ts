// Every bill with one CPUF issue, all sessions, as a CSV file. CC BY-NC-SA 4.0, as the issues use Temple's codes.
import type { APIRoute } from "astro";
import { billLabel, getStore, lastAction, termFor } from "../../../lib/data";
import { stageOf } from "../../../lib/stage";
import { cpufBill, cpufBills, cpufIssues, cpufName } from "../../../lib/cpuf";

export function getStaticPaths() {
  return cpufIssues().map((i) => ({ params: { issue: i.id } }));
}
const q = (v: string | number) => { const s = String(v).replace(/^([=+\-@])/, "'$1"); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };

export const GET: APIRoute = ({ params, site }) => {
  const { members } = getStore();
  const root = new URL(import.meta.env.BASE_URL, site ?? "https://phila-urban-future.github.io").href.replace(/\/$/, "");
  const head = ["session", "bill", "title", "chamber", "stage", "last_action_date", "prime_sponsor", "party", "district", "cosponsors", "cpuf_issues", "also_about", "bill_page", "palegis_url"];
  const rows = cpufBills(params.issue!).sort((a, b) => b.session_year.localeCompare(a.session_year) || (lastAction(b)?.date ?? "").localeCompare(lastAction(a)?.date ?? ""));
  const lines = [head.join(",")];
  for (const b of rows) {
    const m = b.prime_sponsor ? members.get(b.prime_sponsor) : undefined;
    const t = termFor(m, b.session_year, b.chamber);
    const tags = cpufBill(b.session_year, b.bill_id);
    lines.push([b.session_year, billLabel(b.bill_id), b.title, b.chamber, stageOf(b).label, lastAction(b)?.date ?? "", m?.full_name ?? b.prime_sponsor ?? "", t?.party ?? "", t?.district ?? "",
      (b.sponsors ?? []).filter((s) => s.role === "co").length, tags.issues.map(cpufName).join("; "), tags.flags.map(cpufName).join("; "),
      `${root}/bills/${b.session_year}/${b.bill_id}/`, b.url].map(q).join(","));
  }
  return new Response(lines.join("\n") + "\n", { headers: { "content-type": "text/csv; charset=utf-8" } });
};

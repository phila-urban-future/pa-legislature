// The bills behind the Stats page, one row each: complete sessions only, no resolutions or budget bills.
import type { APIRoute } from "astro";
import { billStats } from "../../lib/billstats";

const q = (v: string | number | undefined) => (v === undefined ? "" : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));

export const GET: APIRoute = () => {
  const head = ["session", "bill", "chamber", "cosponsors", "outcome", "passed_both_chambers", "introduced", "became_law", "days_to_law"];
  const lines = [head.join(",")];
  for (const r of billStats().rows) {
    lines.push([r.session, r.bill, r.chamber, r.cosponsors, r.outcome, r.passedBoth ? "yes" : "no", r.introduced, r.law, r.days].map(q).join(","));
  }
  return new Response(lines.join("\n") + "\n", { headers: { "content-type": "text/csv; charset=utf-8" } });
};

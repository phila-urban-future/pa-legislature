// Alert events for the last 90 days, in the format CPUF's sites share: one record per thing that happened
// (a bill introduced, out of committee, passed a chamber or signed; a memo circulated), with the CPUF issues it is
// about. Anyone can read it; CC BY-NC-SA 4.0, as the issues use Temple's codes.
import type { APIRoute } from "astro";
import { allIssueEvents } from "../../lib/alerts";
import { freshness } from "../../lib/freshness";

const DAYS = 90;
export const GET: APIRoute = ({ site }) => {
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  const root = new URL(`${base}/`, site ?? "https://phila-urban-future.github.io").href.replace(/\/$/, "");
  const all = allIssueEvents();
  // Count back from the newest event rather than the build date, so a rebuild of old records stays the same.
  const newest = all[0]?.date ?? "1970-01-01";
  const cutoff = new Date(Date.parse(newest + "T00:00:00Z") - DAYS * 864e5).toISOString().slice(0, 10);
  const events = all.filter((e) => e.date >= cutoff).map(({ path, about, ...e }) => ({ ...e, summary: about, url: `${root}${path}` }));
  return new Response(JSON.stringify({ format: "cpuf-alerts/1", site: "pa", license: "CC BY-NC-SA 4.0", ...freshness(), newest, events }),
    { headers: { "content-type": "application/json" } });
};

// The last 90 days of events on every bill and memo, with the ids a person could follow: a bill, a memo, a legislator
// (lead sponsor or co-sponsor), a district, a committee or a CPUF issue. See src/lib/follow.ts and docs/ALERT_FEEDS.md.
// CC BY-NC-SA 4.0, as the issues use Temple's codes.
import type { APIRoute } from "astro";
import { followEvents } from "../../lib/follow";
import { freshness } from "../../lib/freshness";

export const GET: APIRoute = ({ site }) => {
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  const root = new URL(`${base}/`, site ?? "https://phila-urban-future.github.io").href.replace(/\/$/, "");
  const { newest, events } = followEvents(90);
  return new Response(JSON.stringify({ format: "cpuf-alerts/2", site: "pa", license: "CC BY-NC-SA 4.0", ...freshness(), newest,
    events: events.map(({ path, about, ...e }) => ({ ...e, summary: about, url: `${root}${path}` })) }),
    { headers: { "content-type": "application/json" } });
};

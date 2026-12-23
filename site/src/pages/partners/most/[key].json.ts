// Bills together per pair and session, for the Partners page's "most bills together" view. One file per chamber,
// party mix and topic ("all" or a Temple major code), so only what's on screen is fetched.
// Each row is [a, b, both still serving, then one count per session (-1: not both sponsoring that session)].
import type { APIRoute } from "astro";
import { capTopics } from "../../../lib/cap";
import { pairRows, sharingPairs } from "../../../lib/cosponsors";

const majors = () => ["all", ...[...capTopics().values()].filter((t) => t.code === t.major).map((t) => t.code)];

export function getStaticPaths() {
  return majors().flatMap((t) => ["house", "senate"].flatMap((c) => ["DR", "DD", "RR"].map((m) => ({ params: { key: `${c}-${m}-${t}` } }))));
}

// The six files for one topic share one pass over the bills.
const cache = new Map<string, ReturnType<typeof sharingPairs>>();

export const GET: APIRoute = ({ params }) => {
  const [chamber, mix, topic] = params.key!.split("-");
  if (!cache.has(topic)) cache.set(topic, sharingPairs(topic === "all" ? undefined : topic));
  const { pairs, sessions } = cache.get(topic)!;
  const mine = pairs.filter((p) => p.chamber === chamber && p.mix === mix);
  const { people } = pairRows(mine);
  const ids = Object.keys(people), at = new Map(ids.map((id, i) => [id, i]));
  const rows = mine.map((p) => {
    const by = new Map(p.sessions.map((x) => [x.s, x.o]));
    return [at.get(p.a), at.get(p.b), p.now ? 1 : 0, ...sessions.map((s) => by.get(s) ?? -1)];
  });
  return new Response(JSON.stringify({ ids, people, rows }), { headers: { "content-type": "application/json" } });
};

// Candidate pairs on every Temple topic, one file per chamber and party mix (only the one on screen is fetched), for the Partners page's grid and issue filter. Packed tightly, because
// there are many: members are listed once, and each pair is [chamber, a, b, mix, now, [session, joint, typical, ...]].
import type { APIRoute } from "astro";
import { capTopics } from "../../../lib/cap";
import { candidatePairs, pairRows } from "../../../lib/cosponsors";

export function getStaticPaths() {
  return ["house", "senate"].flatMap((c) => ["DR", "DD", "RR"].map((m) => ({ params: { key: `${c}-${m}` } })));
}

export const GET: APIRoute = ({ params }) => {
  const [chamber, mix] = params.key!.split("-");
  const ids: string[] = [], at = new Map<string, number>(), people: Record<string, unknown> = {};
  const num = (id: string) => at.get(id) ?? (at.set(id, ids.push(id) - 1), ids.length - 1);
  const topics = Object.fromEntries([...capTopics().values()].filter((t) => t.code === t.major).map((t) => {
    const { pairs, sessions } = candidatePairs(t.code);
    const packed = pairRows(pairs.filter((p) => p.chamber === chamber && p.mix === mix), 3);
    Object.assign(people, packed.people);
    return [t.code, packed.rows.map((r) => [r.c === "house" ? 0 : 1, num(r.a), num(r.b), r.m, r.now,
      sessions.flatMap((s, i) => r.s[s] ? [i, r.s[s][0], r.s[s][1]] : [])])];
  }));
  return new Response(JSON.stringify({ ids, people, topics }), { headers: { "content-type": "application/json" } });
};

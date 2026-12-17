// Every durable pair from lib/cosponsors.ts as a CSV file: one row per pair, with each session's joint bills and the
// typical number for a pair of that party mix.
import type { APIRoute } from "astro";
import { getStore } from "../../lib/data";
import { durablePairs } from "../../lib/cosponsors";

const q = (v: string | number) => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));

export const GET: APIRoute = () => {
  const { members } = getStore();
  const { pairs, sessions } = durablePairs();
  const head = ["chamber", "parties", "member_a", "name_a", "member_b", "name_b", "both_serving_now", "sessions_counted", "sessions_together", "joint_bills", "typical", "times_typical",
    ...sessions.flatMap((s) => [`joint_${s}`, `typical_${s}`])];
  const lines = [head.join(",")];
  for (const p of pairs) {
    const by = new Map(p.sessions.map((x) => [x.s, x]));
    lines.push([p.chamber, p.mix.split("").join("+"), p.a, members.get(p.a)?.full_name ?? p.a, p.b, members.get(p.b)?.full_name ?? p.b, p.now ? "yes" : "no", p.up, p.served, p.o, p.e.toFixed(1), (p.o / p.e).toFixed(2),
      ...sessions.flatMap((s) => { const x = by.get(s); return x ? [x.o, x.e.toFixed(1)] : ["", ""]; })].map(q).join(","));
  }
  return new Response(lines.join("\n") + "\n", { headers: { "content-type": "text/csv; charset=utf-8" } });
};

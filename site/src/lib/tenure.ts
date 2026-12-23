// Who sat for only part of a session, told from the floor votes: every seated member is on each roll call, even when absent.
import { type Chamber, getStore } from "./data";

interface Span { first: string; last: string; n: number }
let cache: { chamber: Map<string, Span>; member: Map<string, Span> } | null = null;
function spans() {
  if (cache) return cache;
  cache = { chamber: new Map(), member: new Map() };
  const add = (m: Map<string, Span>, k: string, d: string) => {
    const s = m.get(k);
    if (!s) m.set(k, { first: d, last: d, n: 1 });
    else { s.n++; if (d < s.first) s.first = d; if (d > s.last) s.last = d; }
  };
  for (const b of getStore().bills) for (const rc of b.roll_calls ?? []) {
    if (rc.kind !== "floor" || !rc.date) continue;
    const d = String(rc.date).slice(0, 10), k = `${b.session_year}/${rc.chamber}`;
    add(cache.chamber, k, d);
    for (const id of Object.keys(rc.votes)) add(cache.member, `${id}/${k}`, d);
  }
  return cache;
}
const month = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "UTC" });

/** "first floor vote Mar 2026", "last floor vote Dec 2025"; undefined for someone there throughout. */
export function partSession(id: string, session: string, chamber: Chamber): string | undefined {
  const all = spans().chamber.get(`${session}/${chamber}`), own = spans().member.get(`${id}/${session}/${chamber}`);
  if (!all) return undefined;
  if (!own) return "no floor votes";
  if (own.n / all.n >= 0.97) return undefined;
  const parts = [own.first > all.first && `first floor vote ${month(own.first)}`, own.last < all.last && `last floor vote ${month(own.last)}`].filter(Boolean);
  return parts.length ? parts.join(", ") : undefined;
}

// Topic labels for co-sponsorship memos, from PA Housing Votes' reviewed lists (housing and urbanism lanes)
// plus CPUF's rule-based subject areas. CPUF's own records stay raw: the labels are fetched at build time
// from PHV's public feed, which its daily triage run rewrites. If the feed can't be read the memos page
// builds without a topic filter, and the build says so.
import { areaName, areaOfMemo, memos } from "./data";
export interface MemoTopic { housing: string; urb: string; area: string; areaName: string }

export const HOUSING: Record<string, string> = {
  supply: "Supply: zoning and building rules", stability: "Stability: renters and homeowners",
  subsidy: "Subsidy", financing: "Financing", property_tax: "Property tax",
};
export const URBANISM: Record<string, string> = {
  housing_supply: "Housing supply", transit: "Transit", street_safety: "Street safety", roads_pricing_ev: "Roads, pricing and EVs", land_use_local: "Land use and local",
};

const FEED = process.env.MEMO_TOPICS_FEED
  ?? "https://raw.githubusercontent.com/BuildPhillyNow/pa-housing-votes/main/src/data/memos/memos-feed-2027.json";

let cache: Promise<Map<string, MemoTopic>> | null = null;
export function memoTopics(): Promise<Map<string, MemoTopic>> {
  cache ??= (async () => {
    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        const res = FEED.startsWith("http") ? await fetch(FEED) : null;
        const rows: any[] = res ? await res.json() : JSON.parse((await import("node:fs")).readFileSync(FEED, "utf8"));
        if (res && !res.ok) throw new Error(`HTTP ${res.status}`);
        return new Map(rows.map((r) => [r.id, { housing: r.housing, urb: r.urb, area: r.area, areaName: r.areaName }]));
      } catch (e) {
        console.warn(`memo topics: attempt ${attempt} failed: ${e}`);
        await new Promise((r) => setTimeout(r, 1500 * attempt));
      }
    }
    console.warn("memo topics: could not read the feed; the memos page will have no topic filter");
    return new Map();
  })();
  return cache;
}

/**
 * The same labels with CPUF's own subject on every memo (taxonomy/memo_areas.csv), as on the memo's page and in the
 * subject feeds. Use this one. memoTopics alone is for the dated blog charts and durable partners, whose text was written
 * against the feed's subjects.
 */
export async function memoLabels(): Promise<Map<string, MemoTopic>> {
  const out = new Map(await memoTopics());
  for (const m of memos()) {
    const area = areaOfMemo(m)?.area_id;
    if (area) out.set(m.memo_id, { housing: "", urb: "", ...out.get(m.memo_id), area, areaName: areaName(area) });
  }
  return out;
}

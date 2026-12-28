// The blog's share cards: PNGs that CPUF draws and puts in public/blog/<date>/<card>.png. The file name says which
// card it is. Each card has a page of its own, /blog/<date>/<card>/, with the image, the memos it counts and
// links to the live numbers; downloads come last.
//
// The cards are drawn by hand, so the memos on a card's page are found by a rule that reproduces the card as
// closely as the site's labels allow (lib/topics.ts, or words in the memo). Where no rule fits, the page has no
// memo list and links to the nearest subject instead. Rules are checked against the cards of Dec 10 and 14.
import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import type { Memo } from "./data";
import { HOUSING, URBANISM, type MemoTopic } from "./topics";

export interface CardLink { label: string; href: string }
export interface CardDef {
  slug: string;
  label: string;
  /** What the card counts, in a sentence. */
  about: string;
  /** Which memos the card counts; leave out when the site has no label that fits. */
  match?: (m: Memo, t: MemoTopic | undefined) => boolean;
  /** The card's own count comes from CPUF's grouping and may differ from the memos listed here. */
  approx?: boolean;
  /** Live views of the same topic, as paths under the site. */
  live: CardLink[];
  /** The live chart drawn on the card's page from every memo of the session so far (components/LiveChart.astro). */
  chart: (ms: Memo[], topic: (id: string) => MemoTopic | undefined) => LiveChart;
}

// A live chart is either bars of counts split by chamber, or memos listed in groups ("lanes"), Senate beside House,
// the way the hand-drawn list cards are laid out. The groups are the site's own labels, never CPUF's picks.
export interface LiveBar { label: string; house: number; senate: number; href?: string }
export interface LiveLane { label: string; href?: string; memos: Memo[] }
export type LiveChart =
  | { kind: "bars"; head: string; sub: string; bars: LiveBar[]; note: string }
  | { kind: "lanes"; head: string; sub: string; lanes: LiveLane[]; note: string };

const SIGNERS = "The number is how many legislators are on the memo; D+R means both parties.";
const lanes = (head: (n: number) => string, sub: string, groups: { label: string; href?: string; keep: (m: Memo) => boolean }[], note: string) =>
  (ms: Memo[]): LiveChart => {
    const ls = groups.map((g) => ({ label: g.label, href: g.href, memos: ms.filter(g.keep) })).filter((l) => l.memos.length);
    const n = new Set(ls.flatMap((l) => l.memos.map((m) => m.memo_id))).size;
    return { kind: "lanes", head: head(n), sub: `${sub} ${SIGNERS}`, lanes: ls, note };
  };
const housingLanes = (keys: string[], head: (n: number) => string) => (ms: Memo[], topic: (id: string) => MemoTopic | undefined) =>
  lanes(head, "Housing co-sponsorship memos so far, by kind.", keys.map((k) => ({ label: HOUSING[k], href: `/memos/stats/?topic=housing:${k}`, keep: (m: Memo) => topic(m.memo_id)?.housing === k })),
    "Kinds are PA Housing Votes\u2019 reviewed labels.")(ms);
const urbLanes = (keys: string[], head: (n: number) => string) => (ms: Memo[], topic: (id: string) => MemoTopic | undefined) =>
  lanes(head, "Co-sponsorship memos so far, by kind.", keys.map((k) => ({ label: URBANISM[k], href: `/memos/stats/?topic=urbanism:${k}`, keep: (m: Memo) => topic(m.memo_id)?.urb === k })),
    "Kinds are PA Housing Votes\u2019 reviewed urbanism labels.")(ms);
// Energy, in the groups the hand-drawn cards use, matched on a memo's title and first 60 words. A memo goes in the first
// group that fits, and one about supply isn't counted again under utility bills.
const opening = (m: Memo) => `${m.title}. ${(m.text ?? "").split(/\s+/).filter(Boolean).slice(0, 60).join(" ")}`;
const ENERGY_SUPPLY: [string, RegExp][] = [
  ["Clean energy, solar and storage", /\b(?:solar|wind energy|renewable|geothermal|thermal energy|community energy|virtual power plants?|battery (?:energy )?storage|energy storage|energy efficien\w*|energy bank|small-scale energy|mechanical insulation)\b/i],
  ["Grid and permitting", /\b(?:electric(?:ity)? grid|power grid|on the grid|transmission (?:lines?|costs?|organizations?)|energy transmission|distribution system|PJM|energy markets?|energy generation|power plants?)\b/i],
  ["Oil, gas and nuclear", /\b(?:natural gas|oil and gas|gas wells?|severance tax|hydraulic fracturing|nuclear)\b/i],
];
const UTILITY = /\b(?:utility (?:bills?|rates?|costs?|shut-?offs?|terminations?|customers?|reconnection|suppliers?|monopol\w+|companies|audit)|electric(?:ity)? bills?|energy (?:bills?|costs?)|rate ?payers?|(?:water|electric|energy) rates?|public utilit\w+|PUC|smart[- ]meters?|weather normalization)\b/i;
const supplyOf = (m: Memo) => ENERGY_SUPPLY.find(([, rx]) => rx.test(opening(m)))?.[0];
const ENERGY_NOTE = "Found by words in each memo\u2019s title and opening, so some are missed or wrong.";
const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString()} ${n === 1 ? one : many}`;

const tag = (t: MemoTopic | undefined, ...keys: string[]) => !!t && keys.some((k) => (k === "housing" ? !!t.housing : k.startsWith("housing:") ? t.housing === k.slice(8) : k.startsWith("urbanism:") ? t.urb === k.slice(9) : `area:${t.area}` === k));
const stats = (topic: string, label: string) => ({ label, href: `/memos/stats/?topic=${encodeURIComponent(topic)}` });
const AI = (title: string) => /\bartificial intelligence\b/i.test(title) || /\bAI\b/.test(title);
const DATA_CENTER = /data cent(?:er|re)/i;
const days = (ms: Memo[]) => { const d = ms.map((m) => m.circulated_date).sort(); return d.length ? Math.round((Date.parse(d[d.length - 1]) - Date.parse(d[0])) / 864e5) + 1 : 0; };

export const CARDS: CardDef[] = [
  { slug: "subjects", label: "All memos by subject", about: "Every co-sponsorship memo of the session so far, by subject.", match: () => true, live: [{ label: "All subjects, with filters", href: "/memos/stats/" }], chart: (ms, topic) => {
    const by = new Map<string, LiveBar>();
    for (const m of ms) { const t = topic(m.memo_id); const k = t?.area ?? "unlabeled"; const b = by.get(k) ?? { label: t?.areaName ?? "Not labeled yet", house: 0, senate: 0, href: t ? `/memos/stats/?topic=area:${t.area}` : undefined }; b[m.chamber === "senate" ? "senate" : "house"]++; by.set(k, b); }
    const house = ms.filter((m) => m.chamber !== "senate").length;
    return { kind: "bars", head: `${plural(ms.length, "memo")} in ${plural(days(ms), "day")}`, sub: `Every co-sponsorship memo of the session so far, by subject. The House has sent ${house.toLocaleString()}, the Senate ${(ms.length - house).toLocaleString()}.`,
      bars: [...by.values()].sort((a, b) => b.house + b.senate - (a.house + a.senate)), note: "Subjects from CPUF\u2019s subject-area rules applied to each memo\u2019s title and text. Approximate." };
  } },
  { slug: "housing", label: "Housing memos", about: "Co-sponsorship memos on housing, by kind.", match: (m, t) => tag(t, "housing"), live: [stats("housing", "All housing")], chart: (ms, t) => housingLanes(Object.keys(HOUSING), (n) => `${plural(n, "housing memo")} so far`)(ms, t) },
  { slug: "housing-rules-renters", label: "Housing: zoning, building rules and renters", about: "Housing memos on supply (zoning and building rules) and stability (renters and homeowners).", match: (m, t) => tag(t, "housing:supply", "housing:stability"), live: [stats("housing:supply", "Supply"), stats("housing:stability", "Stability")], chart: (ms, t) => housingLanes(["supply", "stability"], (n) => `${plural(n, "housing memo")} on zoning, building rules and renters`)(ms, t) },
  { slug: "housing-money", label: "Housing: subsidies, financing and property taxes", about: "Housing memos on subsidies, financing and property taxes.", match: (m, t) => tag(t, "housing:subsidy", "housing:financing", "housing:property_tax"), live: [stats("housing:subsidy", "Subsidy"), stats("housing:financing", "Financing"), stats("housing:property_tax", "Property tax")], chart: (ms, t) => housingLanes(["subsidy", "financing", "property_tax"], (n) => `${plural(n, "housing memo")} on subsidies, financing and property taxes`)(ms, t) },
  { slug: "transport", label: "Transit, roads and EVs", about: "Memos on transit, roads, road pricing and electric vehicles.", match: (m, t) => tag(t, "urbanism:transit", "urbanism:roads_pricing_ev"), live: [stats("urbanism:transit", "Transit"), stats("urbanism:roads_pricing_ev", "Roads, pricing and EVs")], chart: (ms, t) => urbLanes(["transit", "roads_pricing_ev"], (n) => `${plural(n, "memo")} on transit, roads and EVs`)(ms, t) },
  { slug: "streets-land-use", label: "Streets, housing supply and land use", about: "Memos on street safety, housing supply and local land use.", match: (m, t) => tag(t, "urbanism:street_safety", "urbanism:housing_supply", "urbanism:land_use_local"), live: [stats("urbanism:street_safety", "Street safety"), stats("urbanism:housing_supply", "Housing supply"), stats("urbanism:land_use_local", "Land use and local")], chart: (ms, t) => urbLanes(["street_safety", "housing_supply", "land_use_local"], (n) => `${plural(n, "memo")} on streets, housing supply and land use`)(ms, t) },
  { slug: "energy-bills", label: "Energy bills and utilities", about: "Memos on utility bills, from shutoff fees to rate cases. CPUF picked these by hand.", live: [stats("area:env_energy", "Environment, energy and utilities")], chart: lanes((n) => `${plural(n, "memo")} on utility bills and rates`, "Co-sponsorship memos so far on utility bills, rates and customers; the chart above was picked by hand. Energy supply is on its own chart.", [{ label: "Utility bills and rates", keep: (m: Memo) => !supplyOf(m) && UTILITY.test(opening(m)) }], ENERGY_NOTE) },
  { slug: "energy-supply", label: "Energy supply and power", about: "Memos on clean energy, the grid, and oil and gas. CPUF picked these by hand.", live: [stats("area:env_energy", "Environment, energy and utilities")], chart: lanes((n) => `${plural(n, "memo")} on clean energy, the grid, oil and gas`, "Co-sponsorship memos so far on energy supply; the chart above was picked by hand.", ENERGY_SUPPLY.map(([label]) => ({ label, keep: (m: Memo) => supplyOf(m) === label })), ENERGY_NOTE) },
  { slug: "data-centers", label: "Data centers", about: "Memos that mention data centers: siting, power bills and water.", match: (m) => DATA_CENTER.test(`${m.title} ${m.text}`), live: [{ label: "Search memos for \u201cdata center\u201d", href: "/memos/?q=data+cent" }], chart: (ms) => lanes((n) => `${plural(n, "memo")} that mention data centers`, "Co-sponsorship memos so far with \u201cdata center\u201d in the title or text.", [{ label: "Data centers", keep: (m: Memo) => DATA_CENTER.test(`${m.title} ${m.text}`) }], "Found by searching the memo text, not picked by hand.")(ms) },
  { slug: "ai", label: "Artificial intelligence", about: "Memos about artificial intelligence: here, those with AI in the title.", match: (m) => AI(m.title), approx: true, live: [{ label: "Search memos for \u201cartificial intelligence\u201d", href: "/memos/?q=artificial+intelligence" }], chart: (ms) => lanes((n) => `${plural(n, "memo")} with AI in the title`, "Co-sponsorship memos so far that name artificial intelligence in the title.", [{ label: "Artificial intelligence", keep: (m: Memo) => AI(m.title) }], "Found by searching memo titles, so memos about AI with other titles are missed.")(ms) },
  { slug: "property-tax", label: "Property taxes", about: "Memos on property taxes and the Property Tax/Rent Rebate program.", match: (m, t) => tag(t, "housing:property_tax"), approx: true, live: [stats("housing:property_tax", "Property tax")], chart: (ms, t) => housingLanes(["property_tax"], (n) => `${plural(n, "memo")} on property taxes`)(ms, t) },
];

/** The cards there are for a post's date, in the order above. */
export function cardsFor(date: string): CardDef[] {
  const dir = join(process.cwd(), "public", "blog", date);
  const have = existsSync(dir) ? new Set(readdirSync(dir)) : new Set<string>();
  return CARDS.filter((c) => have.has(`${c.slug}.png`));
}

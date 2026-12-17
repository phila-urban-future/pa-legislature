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
import type { MemoTopic } from "./topics";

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
}

const tag = (t: MemoTopic | undefined, ...keys: string[]) => !!t && keys.some((k) => (k === "housing" ? !!t.housing : k.startsWith("housing:") ? t.housing === k.slice(8) : k.startsWith("urbanism:") ? t.urb === k.slice(9) : `area:${t.area}` === k));
const stats = (topic: string, label: string) => ({ label, href: `/memos/stats/?topic=${encodeURIComponent(topic)}` });
const temple = (code: string, label: string) => ({ label: `Temple topic: ${label}`, href: `/memos/stats/?cap=${code}` });
const AI = (title: string) => /\bartificial intelligence\b/i.test(title) || /\bAI\b/.test(title);
const DATA_CENTER = /data cent(?:er|re)/i;

export const CARDS: CardDef[] = [
  { slug: "subjects", label: "All memos by subject", about: "Every co-sponsorship memo of the session so far, by subject.", match: () => true, live: [{ label: "All subjects, with filters", href: "/memos/stats/" }] },
  { slug: "housing", label: "Housing memos", about: "Co-sponsorship memos on housing, by kind.", match: (m, t) => tag(t, "housing"), live: [stats("housing", "All housing")] },
  { slug: "housing-rules-renters", label: "Housing: zoning, building rules and renters", about: "Housing memos on supply (zoning and building rules) and stability (renters and homeowners).", match: (m, t) => tag(t, "housing:supply", "housing:stability"), live: [stats("housing:supply", "Supply"), stats("housing:stability", "Stability")] },
  { slug: "housing-money", label: "Housing: subsidies, financing and property taxes", about: "Housing memos on subsidies, financing and property taxes.", match: (m, t) => tag(t, "housing:subsidy", "housing:financing", "housing:property_tax"), live: [stats("housing:subsidy", "Subsidy"), stats("housing:financing", "Financing"), stats("housing:property_tax", "Property tax")] },
  { slug: "transport", label: "Transit, roads and EVs", about: "Memos on transit, roads, road pricing and electric vehicles.", match: (m, t) => tag(t, "urbanism:transit", "urbanism:roads_pricing_ev"), live: [stats("urbanism:transit", "Transit"), stats("urbanism:roads_pricing_ev", "Roads, pricing and EVs")] },
  { slug: "streets-land-use", label: "Streets, housing supply and land use", about: "Memos on street safety, housing supply and local land use.", match: (m, t) => tag(t, "urbanism:street_safety", "urbanism:housing_supply", "urbanism:land_use_local"), live: [stats("urbanism:street_safety", "Street safety"), stats("urbanism:housing_supply", "Housing supply"), stats("urbanism:land_use_local", "Land use and local")] },
  { slug: "energy-bills", label: "Energy bills and utilities", about: "Memos on utility bills, from shutoff fees to rate cases. CPUF picked these by hand.", live: [temple("8", "Energy"), stats("area:env_energy", "Environment, energy and utilities")] },
  { slug: "energy-supply", label: "Energy supply and power", about: "Memos on clean energy, the grid, and oil and gas. CPUF picked these by hand.", live: [temple("806", "Alternative and renewable energy"), temple("802", "Electricity"), temple("803", "Natural gas and oil"), temple("8", "All energy")] },
  { slug: "data-centers", label: "Data centers", about: "Memos that mention data centers: siting, power bills and water.", match: (m) => DATA_CENTER.test(`${m.title} ${m.text}`), live: [{ label: "Search memos for \u201cdata center\u201d", href: "/memos/?q=data+cent" }] },
  { slug: "ai", label: "Artificial intelligence", about: "Memos about artificial intelligence: here, those with AI in the title.", match: (m) => AI(m.title), approx: true, live: [{ label: "Search memos for \u201cartificial intelligence\u201d", href: "/memos/?q=artificial+intelligence" }] },
  { slug: "property-tax", label: "Property taxes", about: "Memos on property taxes and the Property Tax/Rent Rebate program.", match: (m, t) => tag(t, "housing:property_tax"), approx: true, live: [stats("housing:property_tax", "Property tax"), temple("2404", "Local taxes, including property tax relief")] },
];

/** The cards there are for a post's date, in the order above. */
export function cardsFor(date: string): CardDef[] {
  const dir = join(process.cwd(), "public", "blog", date);
  const have = existsSync(dir) ? new Set(readdirSync(dir)) : new Set<string>();
  return CARDS.filter((c) => have.has(`${c.slug}.png`));
}

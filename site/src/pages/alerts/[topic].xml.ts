// An RSS feed for one issue, a newer subject, a whole group (housing, transportation) or a broad subject area
// (health_human, education...): new bills and memos,
// and bills that move. Feed readers, Slack's /feed and RSS-to-email services can all follow it.
// CC BY 4.0.
import type { APIRoute } from "astro";
import { CPUF_GROUPS, cpufIssues, cpufName } from "../../lib/cpuf";
import { areaName } from "../../lib/data";
import { feedTags, issueEvents, subjectEvents, subjects } from "../../lib/alerts";

export function getStaticPaths() {
  return [...feedTags(), ...subjects().map((s) => s.id)].map((topic) => ({ params: { topic } }));
}
const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const LIMIT = 100;

export const GET: APIRoute = ({ params, site }) => {
  const tag = params.topic!;
  const subject = subjects().some((s) => s.id === tag);
  const name = subject ? areaName(tag) : (CPUF_GROUPS as Record<string, string>)[tag] ?? cpufName(tag);
  const nameOf = subject ? areaName : cpufName;
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  const root = new URL(`${base}/`, site ?? "https://phila-urban-future.github.io").href.replace(/\/$/, "");
  const page = subject ? `${root}/issues/${tag}/` : cpufIssues().some((i) => i.id === tag) ? `${root}/issues/cpuf/${tag}/` : `${root}/issues/#cpuf`;
  const self = `${root}/alerts/${tag}.xml`;
  const events = subject ? subjectEvents(tag) : issueEvents(tag).slice(0, LIMIT);
  const items = events.map((e) => {
    const url = `${root}${e.path}`;
    return `<item><title>${esc(e.title)}</title><link>${esc(url)}</link><guid isPermaLink="false">${esc(e.id)}</guid>` +
      `<pubDate>${new Date(e.date + "T12:00:00Z").toUTCString()}</pubDate><description>${esc(`${e.about} (${e.topics.map(nameOf).join(", ")})`)}</description></item>`;
  }).join("");
  const xml = `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>` +
    `<title>${esc(`PA legislature: ${name}`)}</title><link>${esc(page)}</link><atom:link href="${esc(self)}" rel="self" type="application/rss+xml"/>` +
    `<description>${esc(`New Pennsylvania bills and memos on ${name.toLowerCase()}, and bills that move: out of committee, passed a chamber, signed into law. From the Center for Philadelphia's Urban Future. ${subject ? "Subjects" : "Issues"} are matched by computer, so some are missed or wrong.`)}</description>` +
    `${events[0] ? `<lastBuildDate>${new Date(events[0].date + "T12:00:00Z").toUTCString()}</lastBuildDate>` : ""}${items}</channel></rss>`;
  return new Response(xml, { headers: { "Content-Type": "application/rss+xml; charset=utf-8" } });
};

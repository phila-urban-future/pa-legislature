// An RSS feed for one CPUF issue (or a newer subject, or a whole group: housing, transportation). New bills,
// bills out of committee, passing a chamber or signed, and new co-sponsorship memos, newest first. Readers,
// Slack's /feed and RSS-to-email services can all follow it. CC BY-NC-SA 4.0, as the issues use Temple's codes.
import type { APIRoute } from "astro";
import { CPUF_FLAGS, CPUF_GROUPS, cpufIssues, cpufName } from "../../../../lib/cpuf";
import { issueEvents } from "../../../../lib/alerts";

function feedTags() {
  return [...Object.keys(CPUF_GROUPS), ...cpufIssues().map((i) => i.id), ...Object.keys(CPUF_FLAGS).filter((k) => k !== "naming")];
}
export function getStaticPaths() {
  return feedTags().map((issue) => ({ params: { issue } }));
}
const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const LIMIT = 100;

export const GET: APIRoute = ({ params, site }) => {
  const tag = params.issue!;
  const name = (CPUF_GROUPS as Record<string, string>)[tag] ?? cpufName(tag);
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  const root = new URL(`${base}/`, site ?? "https://phila-urban-future.github.io").href.replace(/\/$/, "");
  const page = cpufIssues().some((i) => i.id === tag) ? `${root}/issues/cpuf/${tag}/` : `${root}/issues/#cpuf`;
  const self = `${root}/issues/cpuf/${tag}/feed.xml`;
  const events = issueEvents(tag).slice(0, LIMIT);
  const items = events.map((e) => {
    const url = `${root}${e.path}`;
    const tags = e.issues.map(cpufName).join(", ");
    return `<item><title>${esc(e.title)}</title><link>${esc(url)}</link><guid isPermaLink="false">${esc(`pa-legislature/${e.id}`)}</guid>` +
      `<pubDate>${new Date(e.date + "T12:00:00Z").toUTCString()}</pubDate><description>${esc(`${e.about} (${tags})`)}</description></item>`;
  }).join("");
  const xml = `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>` +
    `<title>${esc(`PA legislature: ${name}`)}</title><link>${esc(page)}</link><atom:link href="${esc(self)}" rel="self" type="application/rss+xml"/>` +
    `<description>${esc(`New Pennsylvania bills and memos on ${name.toLowerCase()}, and bills that move: out of committee, passed a chamber, signed into law. From the Center for Philadelphia's Urban Future. Issues are matched by computer, so some are missed or wrong.`)}</description>` +
    `${events[0] ? `<lastBuildDate>${new Date(events[0].date + "T12:00:00Z").toUTCString()}</lastBuildDate>` : ""}${items}</channel></rss>`;
  return new Response(xml, { headers: { "Content-Type": "application/rss+xml; charset=utf-8" } });
};

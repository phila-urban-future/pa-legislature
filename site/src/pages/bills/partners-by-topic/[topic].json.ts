// Durable partners on one Temple (CAP) topic, as JSON for the durable partners page's topic picker
// (lib/cosponsors.ts, topicPairs). Fetched only when someone picks the topic, so the page itself stays small.
import type { APIRoute } from "astro";
import { capTopics } from "../../../lib/cap";
import { pairRows, topicPairs } from "../../../lib/cosponsors";

export function getStaticPaths() {
  return [...capTopics().values()].filter((t) => t.code === t.major).map((t) => ({ params: { topic: t.code } }));
}

export const GET: APIRoute = ({ params }) =>
  new Response(JSON.stringify(pairRows(topicPairs(params.topic!).pairs)), { headers: { "content-type": "application/json" } });

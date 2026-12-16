// Every co-sponsorship memo of one session as a CSV file, for spreadsheets. See lib/memocsv.ts for the columns.
import type { APIRoute } from "astro";
import { memos } from "../../lib/data";
import { memoCsv } from "../../lib/memocsv";

export function getStaticPaths() {
  return [...new Set(memos().map((m) => m.session_year))].map((session) => ({ params: { session } }));
}

export const GET: APIRoute = async ({ params, site }) => {
  const root = new URL(import.meta.env.BASE_URL.replace(/\/$/, ""), site).href.replace(/\/$/, "");
  return new Response(await memoCsv(params.session!, root), { headers: { "content-type": "text/csv; charset=utf-8" } });
};

# Site

A static website for the records in this repository: a page for every bill,
member and district, with maps of each roll call and each bill's sponsors.
It is published to GitHub Pages by `.github/workflows/site.yml` on every
push to `main` that changes the records or the site.

Everything on it comes from the sheets. The only values computed here are
counts and each bill's stage ("Passed House, in Senate Appropriations"),
which `src/lib/stage.ts` reads from the bill's action history.

## Run it

```bash
cd site
npm ci
npm run dev        # http://localhost:4321/pa-legislature/
npm run build      # writes dist/
```

`PA_DATA_DIR` points the build at another checkout of the records, for
example one with a branch's data loaded. It defaults to the parent folder.

## Layout

| Path | What it is |
|---|---|
| `src/lib/data.ts` | Reads every sheet once and builds the indexes the pages share |
| `src/lib/stage.ts` | A bill's stage, from its actions |
| `src/lib/maps.ts` | Turns a roll call or sponsor list into a fill per district |
| `src/components/DistrictMap.astro` | The map. Shapes come from `district_shapes/`, fetched once per page |
| `src/pages/bills/[session]/[bill].astro` | Bill page: stage, sponsors and their map, each roll call with its map, actions, amendments |
| `src/pages/members/[id].astro` | Member page: seats, bills sponsored, every recorded vote |
| `src/pages/districts/[map]/[id].astro` | District page: who held it, Census facts, overlapping districts |
| `src/pages/bills/index/[session].json.ts` | One compact index per session, which the bill list fetches as needed and filters in the browser |
| `src/pages/memos/stats.astro` | The session so far from its memos: by issue, region and day, and who is circulating the most. One compact row per memo is written into the page, and the filters recount every chart in the browser |
| `src/pages/wrapped/`, `src/components/MemberWrapped.astro` | The 2025–26 session, wrapped: the whole legislature, and a section on each member's page. The counting rules are in `src/lib/wrapped.ts`; the scroll picture and the share-card images are drawn in the browser by `src/lib/wrapped-client.ts` |
| `src/lib/cap.ts` | Temple University's Comparative Agendas Project topics for memos and bills, from `taxonomy/cap/`. CC BY-NC-SA 4.0: any page that shows them shows `CAP_CREDIT` |
| `src/pages/data/shapes/...` | District shapes, coordinates rounded to about a meter |

A new sheet gets a loader line in `data.ts` and, if it needs one, a page.

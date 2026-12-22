# Blog approvals

A daily post on the blog is published only when a file for its date is in this folder:

    src/data/blog/2026-12-09.toml

    approved = true
    note = "Optional line from CPUF, shown at the top of the post."   # leave out for none

No file, no post. A post that catches up missed days needs no note saying so. Check a day's draft locally with `BLOG_PREVIEW=1 npm run dev` and open `/blog/<date>/`.
Posts are built from the memo records for that day (lib/blog.ts), so they never need editing by hand.

## Charts

Put a post's charts in `public/blog/<date>/` as PNGs named for the chart (`housing.png`, `property-tax.png`, ...).
Each one gets its own page at `/blog/<date>/<chart>/`, with the memos behind it, links to the live numbers and
downloads. The names it knows, their titles and the rule that finds each chart's memos are in `src/lib/blogcards.ts`;
a PNG with a name not listed there isn't shown. When you draw a new kind of chart, add it there.

Each chart page also draws a **live version** of its chart from the site's own data (`components/LiveChart.astro`),
rebuilt every time the site updates. The posted PNG stays as it was. The live chart uses only labels the site
has: the subject areas, PA Housing Votes' housing and urbanism kinds, Temple's energy subtopics, and keyword
searches for AI and data centers. Memo titles stand in for the short names written by hand. A new kind of chart
needs a `chart` entry in `blogcards.ts` too.

# Blog approvals

A daily post on the blog is published only when a file for its date is in this folder:

    src/data/blog/2026-12-09.toml

    approved = true
    note = "Optional line from CPUF, shown at the top of the post."   # leave out for none

No file, no post. Check a day's draft locally with `BLOG_PREVIEW=1 npm run dev` and open `/blog/<date>/`.
Posts are built from the memo records for that day (lib/blog.ts), so they never need editing by hand.

## Charts

Put a post's charts in `public/blog/<date>/` as PNGs named for the chart (`housing.png`, `property-tax.png`, ...).
Each one gets its own page at `/blog/<date>/<chart>/`, with the memos behind it, links to the live numbers and
downloads. The names it knows, their titles and the rule that finds each chart's memos are in `src/lib/blogcards.ts`;
a PNG with a name not listed there isn't shown. When you draw a new kind of chart, add it there.

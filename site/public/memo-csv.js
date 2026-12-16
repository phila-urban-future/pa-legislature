// Download the memos a page is showing as CSV. The session's whole file (/memos/<session>.csv, one line per memo,
// memo_id first) is fetched once, and only the lines for the given ids are kept, in the order given.
(() => {
  const cache = {};
  window.downloadMemoCsv = async (url, ids, filename) => {
    cache[url] ??= fetch(url).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.text(); });
    let text;
    try { text = await cache[url]; } catch (e) { delete cache[url]; throw e; }
    const [head, ...lines] = text.trimEnd().split("\n");
    const byId = new Map(lines.map((l) => [l.slice(0, l.indexOf(",")), l]));
    const out = [head, ...ids.map((id) => byId.get(id)).filter(Boolean)].join("\r\n") + "\r\n";
    // The byte-order mark tells Excel the file is UTF-8, so names and dashes come through.
    const blob = new Blob(["\ufeff", out], { type: "text/csv;charset=utf-8" });
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: filename });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  /** A file name from the filters in use, e.g. pa-memos-2027-housing-supply-philadelphia.csv */
  window.memoCsvName = (session, parts) => ["pa-memos", session, ...parts.filter(Boolean)]
    .join("-").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") + ".csv";
})();

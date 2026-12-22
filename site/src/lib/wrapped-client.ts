// Browser side of Wrapped: the scroll-driven picture, and the 1080 x 1350 share cards.

export interface Square { group: string; colors: string[]; keep: boolean }
const OFF = "#ded3c8";
const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const clamp = (x: number) => Math.min(1, Math.max(0, x));
const ease = (x: number) => { x = clamp(x); return x * x * (3 - 2 * x); };
const mix = (a: number, b: number, k: number) => a + (b - a) * k;

/** One square per item. Every step but the last recolors the same grid; the last drops the grayed squares and
 *  regroups the rest under labels. `colors` has one color per step ("" = grayed out). */
export function story(el: HTMLElement, squares: Square[], groups: string[]) {
  const canvas = el.querySelector("canvas")!, box = canvas.parentElement!, track = el.querySelector<HTMLElement>("[data-track]")!;
  const caps = [...el.querySelectorAll<HTMLElement>("[data-cap]")], dots = [...el.querySelectorAll<HTMLElement>("[data-dot]")];
  const x = canvas.getContext("2d")!, last = caps.length - 1, still = matchMedia("(prefers-reduced-motion: reduce)");
  const cols = squares.map((s) => s.colors.map((c) => hex(c || OFF)));
  let W = 0, H = 0, sa = 0, sb = 0, a: number[][] = [], b: (number[] | null)[] = [], labels: [string, number][] = [];

  function layout() {
    const d = Math.min(3, devicePixelRatio || 1);
    W = box.clientWidth; H = box.clientHeight;
    canvas.width = W * d; canvas.height = H * d; x.setTransform(d, 0, 0, d, 0, 0);
    // The biggest square that fits every item in the box, capped so a short list doesn't turn into tiles.
    sa = 72; while (Math.ceil(squares.length / Math.floor(W / sa)) * sa > H && sa > 1) sa -= 0.25;
    const per = Math.floor(W / sa);
    a = squares.map((_, i) => [(i % per) * sa, Math.floor(i / per) * sa]);
    const sets = groups.map((g) => [g, squares.map((s, i) => (s.keep && s.group === g ? i : -1)).filter((i) => i >= 0)] as [string, number[]]).filter(([, s]) => s.length);
    const tall = (s: number) => sets.reduce((h, [, m]) => h + 20 + Math.ceil(m.length / Math.floor(W / s)) * s + 10, 0);
    sb = 48; while (tall(sb) > H && sb > 2) sb -= 0.25;
    b = squares.map(() => null); labels = [];
    let y = 0; const pb = Math.floor(W / sb);
    for (const [g, m] of sets) {
      labels.push([`${g} · ${m.length.toLocaleString()}`, y + 13]); y += 20;
      m.forEach((i, k) => { b[i] = [(k % pb) * sb, y + Math.floor(k / pb) * sb]; });
      y += Math.ceil(m.length / pb) * sb + 10;
    }
  }
  function paint(t: number) {
    if (!a.length) return; // a scroll (a #wrapped link, say) can arrive before the first layout
    const k = Math.min(last - 1, Math.floor(t)), f = t - k, n = Math.max(1, squares.length - 1), end = k === last - 1;
    x.clearRect(0, 0, W, H);
    for (let i = 0; i < squares.length; i++) {
      const q = ease((f - 0.15 - (i / n) * 0.35) / 0.4), c0 = cols[i][k], c1 = cols[i][k + 1], to = b[i];
      if (end && !to && q >= 1) continue;
      const e = end && to ? q : 0, s = mix(sa, sb, e), gap = s > 14 ? 2 : s > 5 ? 1 : 0.5;
      x.globalAlpha = end && !to ? 1 - q : 1;
      x.fillStyle = `rgb(${mix(c0[0], c1[0], q)},${mix(c0[1], c1[1], q)},${mix(c0[2], c1[2], q)})`;
      x.fillRect(to ? mix(a[i][0], to[0], e) : a[i][0], to ? mix(a[i][1], to[1], e) : a[i][1], s - gap, s - gap);
    }
    if (end) {
      x.globalAlpha = ease((f - 0.6) / 0.3); x.fillStyle = "#1c1419"; x.font = "600 13px system-ui, sans-serif";
      for (const [l, y] of labels) x.fillText(l, 0, y, W);
    }
    x.globalAlpha = 1;
    caps.forEach((c, i) => {
      const o = ease((0.5 - Math.abs(t - i)) / 0.12);
      c.style.opacity = String(o); c.style.visibility = o > 0.02 ? "visible" : "hidden";
    });
    dots.forEach((d, i) => d.classList.toggle("on", i === Math.round(t)));
  }
  let target = 0, shown = 0, raf = 0;
  const measure = () => {
    const r = track.getBoundingClientRect(), span = r.height - innerHeight;
    target = span > 0 ? clamp(-r.top / span) * last : 0;
    if (still.matches) target = Math.round(target);
  };
  const frame = () => {
    shown = still.matches || Math.abs(target - shown) < 0.002 ? target : shown + (target - shown) * 0.2;
    paint(shown);
    raf = shown !== target ? requestAnimationFrame(frame) : 0;
  };
  addEventListener("scroll", () => { measure(); if (!raf) raf = requestAnimationFrame(frame); }, { passive: true });
  // The caption's height can change the picture's box, so watch the box itself and not just the window.
  new ResizeObserver(() => { layout(); measure(); shown = target; paint(shown); }).observe(box);
}

// ---------------------------------------------------------------- share cards
export interface Card {
  kicker: string; title: string; sub?: string; big?: string; bigLabel?: string; rows: { label: string; value: string; share: number; color?: string }[];
  rowsTitle?: string; lines?: string[]; note: string; url: string; file: string;
}
const HEAD = '"Bricolage Grotesque", "Helvetica Neue", Arial, sans-serif', BODY = '"Inter", system-ui, sans-serif';
const load = (src: string) => new Promise<HTMLImageElement | null>((ok) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = src; });

export async function drawCard(c: Card, logo: string): Promise<HTMLCanvasElement> {
  await Promise.allSettled([document.fonts.load(`700 60px ${HEAD}`), document.fonts.load(`400 26px ${BODY}`), document.fonts.load(`600 26px ${BODY}`)]);
  const W = 1080, H = 1350, M = 72, w = W - 2 * M, cv = document.createElement("canvas");
  cv.width = W; cv.height = H;
  const x = cv.getContext("2d")!;
  const font = (wt: number, px: number, f = BODY) => { x.font = `${wt} ${px}px ${f}`; };
  const wrap = (s: string, max: number) => s.split(" ").reduce<string[]>((ls, word) => {
    const l = ls.length ? `${ls[ls.length - 1]} ${word}` : word;
    if (ls.length && x.measureText(l).width <= max) ls[ls.length - 1] = l; else ls.push(word);
    return ls;
  }, []);
  const fit = (s: string, max: number) => { if (x.measureText(s).width <= max) return s; while (x.measureText(`${s}…`).width > max) s = s.slice(0, -1); return `${s.trimEnd()}…`; };
  x.fillStyle = "#6a1a49"; x.fillRect(0, 0, W, H);
  x.fillStyle = "#ffe587"; font(600, 24); x.fillText(c.kicker.toUpperCase(), M, 92, w);
  x.fillStyle = "#fff"; font(700, 68, HEAD);
  let y = 172;
  for (const l of wrap(c.title, w)) { x.fillText(l, M, y); y += 70; }
  if (c.sub) { font(600, 30); x.fillText(c.sub, M, y - 14, w); y += 34; }
  if (c.big) {
    y += 96; font(700, 170, HEAD); x.fillStyle = "#ffe587"; x.fillText(c.big, M - 4, y);
    const bw = x.measureText(c.big).width; x.fillStyle = "#fff"; font(600, 32);
    const ls = wrap(c.bigLabel ?? "", w - bw - 28); ls.forEach((l, i) => x.fillText(l, M + bw + 24, y - 6 - (ls.length - 1 - i) * 40));
    y += 34;
  }
  // The rows and lines share what is left above the footer.
  font(400, 27); const lines = (c.lines ?? []).flatMap((l) => wrap(l, w));
  font(400, 21); const notes = wrap(c.note, w);
  const foot = H - 150, bottom = foot - 26 - notes.length * 29 - (lines.length ? lines.length * 38 + 24 : 0);
  y += 26;
  if (c.rowsTitle) { x.fillStyle = "#ffe587"; font(600, 26); y += 14; x.fillText(c.rowsTitle, M, y); y += 14; }
  const rh = Math.min(108, (bottom - y) / Math.max(1, c.rows.length));
  for (const r of c.rows) {
    x.fillStyle = "#fff"; font(600, 27); const vw = x.measureText(r.value).width; x.fillText(r.value, W - M - vw, y + rh * 0.45);
    font(400, 27); x.fillText(fit(r.label, w - vw - 24), M, y + rh * 0.45);
    x.fillStyle = "rgba(255,255,255,.18)"; x.fillRect(M, y + rh * 0.45 + 12, w, 12);
    x.fillStyle = r.color ?? "#91cfa7"; x.fillRect(M, y + rh * 0.45 + 12, Math.max(r.share > 0 ? 4 : 0, w * r.share), 12);
    y += rh;
  }
  // Follow the rows, unless they already fill the card.
  y = Math.min(y + 40, foot - 26 - notes.length * 29 - lines.length * 38);
  x.fillStyle = "#fff"; font(400, 27); lines.forEach((l, i) => x.fillText(l, M, y + i * 38));
  x.fillStyle = "rgba(255,255,255,.8)"; font(400, 21); notes.forEach((l, i) => x.fillText(l, M, foot - 8 - (notes.length - 1 - i) * 29));
  x.fillStyle = "rgba(255,255,255,.35)"; x.fillRect(M, foot + 16, w, 2);
  const mark = await load(logo);
  if (mark) x.drawImage(mark, M, foot + 40, (68 * mark.width) / mark.height, 68);
  x.fillStyle = "#fff"; font(600, 23); x.textAlign = "right"; x.fillText(c.url, W - M, foot + 82);
  return cv;
}

/** Phones get the system share sheet with the image attached; everything else downloads it. */
export async function shareCard(c: Card, logo: string) {
  const blob = await new Promise<Blob>(async (ok) => (await drawCard(c, logo)).toBlob((b) => ok(b!), "image/png"));
  const file = new File([blob], `${c.file}.png`, { type: "image/png" });
  if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file] }); return; } catch (e) { if ((e as Error).name === "AbortError") return; }
  }
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = file.name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

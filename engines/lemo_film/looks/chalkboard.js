// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: chalkboard. Chalk written on dark slate as the voice speaks: grainy strokes, rough boxes, drifting dust.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, TAU, hash, vnoise, mulberry, partial, tile } from '../kit.js';

const SLATE = '#1e2a25', CHALK = '#f1f1ea', YEL = '#f6d55c', PINK = '#f28b82', BLUE = '#8fd3f4';
let k0 = null;   // the kit, for textures

function chalkPattern(ctx, color) {   // chalk = colour with tiny dropouts, as a repeating pattern
  const t = tile('chalk' + color, 128, 128, (g, w, h) => {
    g.fillStyle = color; g.fillRect(0, 0, w, h);
    const r = mulberry(77); g.globalCompositeOperation = 'destination-out';
    for (let i = 0; i < 1400; i++) { g.globalAlpha = 0.3 + r() * 0.7; g.fillRect(r() * w, r() * h, 1 + r() * 2.5, 1 + r() * 1.5); }
  });
  return ctx.createPattern(t, 'repeat');
}
function rough(ctx, pts, p, color, w, seed = 1) {   // two jittered passes, like chalk dragged twice
  if (p <= 0 || pts.length < 2) return;
  const q = partial(pts, p);
  ctx.save(); ctx.strokeStyle = chalkPattern(ctx, color); ctx.lineCap = ctx.lineJoin = 'round';
  for (let pass = 0; pass < 2; pass++) {
    ctx.lineWidth = w * (pass ? 0.6 : 1); ctx.globalAlpha *= pass ? 0.7 : 0.9; ctx.beginPath();
    q.forEach(([x, y], i) => { const j = (hash(seed * 13 + i * 7 + pass * 101) - 0.5) * w * 0.8; i ? ctx.lineTo(x + j, y - j) : ctx.moveTo(x + j, y + j); });
    ctx.stroke();
  }
  ctx.restore();
}
const ring = (cx, cy, rx, ry, n = 36, over = 1.12) => [...Array(n + 1)].map((_, i) => { const a = -2 + i / n * TAU * over; return [cx + Math.cos(a) * rx * (1 + (hash(i * 3.1) - 0.5) * 0.05), cy + Math.sin(a) * ry]; });

const L = {
  statStyle: 'ring', flowStyle: 'cards',   // frame layout (kit.js), unique per look
  fonts: ["48px 'Fredoka'"],
  ink: CHALK, sub: '#9aa59f', bg: SLATE, acc: [YEL, PINK, BLUE, CHALK],
  font: (s, role) => `${role === 'body' ? 400 : 700} ${s}px "Segoe Print", "Comic Sans MS", 'Fredoka', cursive`,
  write(ctx, s, x, y, size, o) {   // written letter by letter
    const p = o.p ?? 1; if (p <= 0) return;
    ctx.save(); ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    ctx.fillStyle = chalkPattern(ctx, o.color); ctx.fillText(s.slice(0, Math.ceil(s.length * clamp(p * 1.15))), x, y); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) { rough(ctx, pts, p, color, Math.max(4, w), pts.length); },
  node(ctx, x, y, r, color, p) { rough(ctx, ring(x, y, r * 1.2, r * 1.2, 20), p, color, Math.max(3, r * 0.3)); },
  panel(ctx, x, y, w, h, color, p) { rough(ctx, [[x, y], [x + w, y + 2], [x + w - 2, y + h], [x + 1, y + h - 2], [x, y - 4]], p, '#c9cfcb', 3); },
  bar(ctx, x, y, w, h, color, p) {   // outlined bar with diagonal chalk hatching
    if (p <= 0) return;
    const top = y + h * (1 - p);
    rough(ctx, [[x, y + h], [x, top], [x + w, top], [x + w, y + h]], 1, color, 5, Math.round(x));
    ctx.save(); ctx.beginPath(); ctx.rect(x, top, w, h * p); ctx.clip();
    for (let d = -w; d < h + w; d += 22) rough(ctx, [[x, top + d], [x + w, top + d - w]], 1, color, 3, d);
    ctx.restore();
  },
  emblem(ctx, cx, cy, r, lt, k) {   // a chalk diagram: circle, arrows pointing in, a question mark
    rough(ctx, ring(cx, cy, r, r * 0.92), eo(seg(lt, 0, 0.9)), YEL, r * 0.07);
    [0, 1, 2].forEach(i => {
      const a = -2.4 + i * 1.3, x0 = cx + Math.cos(a) * r * 1.9, y0 = cy + Math.sin(a) * r * 1.6, x1 = cx + Math.cos(a) * r * 1.15, y1 = cy + Math.sin(a) * r * 1.08;
      const p = eo(seg(lt, 0.5 + i * 0.25, 0.9 + i * 0.25)), ang = Math.atan2(y1 - y0, x1 - x0), h = r * 0.2;
      rough(ctx, [[x0, y0], [x1, y1]], p, PINK, r * 0.05, i);
      if (p >= 1) rough(ctx, [[x1 - Math.cos(ang - 0.5) * h, y1 - Math.sin(ang - 0.5) * h], [x1, y1], [x1 - Math.cos(ang + 0.5) * h, y1 - Math.sin(ang + 0.5) * h]], 1, PINK, r * 0.05, i + 9);
    });
    this.write(ctx, '?', cx, cy - r * 0.6, r * 1.1, { font: this.font(r * 1.1, 'head'), color: CHALK, align: 'center', p: seg(lt, 0.2, 0.8) });
  },
  headDeco(ctx, r, lt) {   // underline swoosh
    rough(ctx, [[r.x, r.y + r.h + 6], [r.x + r.w * 0.45, r.y + r.h + 14], [r.x + r.w * 0.8, r.y + r.h + 4]], eo(seg(lt, 0.5, 1.1)), YEL, Math.max(4, r.size * 0.08));
  },
  ground(ctx, t, seed, k) {
    k0 = k;
    const smudge = tile('slate' + seed, 540, 960, (g, w, h) => {   // erased smears from earlier lessons
      g.fillStyle = SLATE; g.fillRect(0, 0, w, h);
      const r = mulberry(seed);
      for (let i = 0; i < 26; i++) {
        const x = r() * w, y = r() * h, rr = 30 + r() * 120, gr = g.createRadialGradient(x, y, 0, x, y, rr);
        gr.addColorStop(0, 'rgba(255,255,255,0.05)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(x - rr, y - rr, rr * 2, rr * 2);
      }
    });
    ctx.drawImage(smudge, 0, 0, k.W, k.H);
    ctx.save(); ctx.strokeStyle = '#6b4a2b'; ctx.lineWidth = k.W * 0.03; ctx.strokeRect(0, 0, k.W, k.H); ctx.restore();   // wooden frame
    ctx.save(); ctx.fillStyle = 'rgba(240,240,230,0.5)';   // chalk dust drifting down
    for (let i = 0; i < 40; i++) {
      const x = hash(i + seed % 50) * k.W + Math.sin(t * 0.7 + i) * 20, y = ((hash(i * 1.7) * k.H) + t * (20 + hash(i * 2.3) * 40)) % k.H;
      ctx.globalAlpha = 0.2 + 0.4 * vnoise(t * 2 + i); ctx.fillRect(x, y, 2 + hash(i) * 3, 2 + hash(i) * 3);
    }
    ctx.restore();
  },
  scene(ctx, sc, lt, seed, k) { k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) { k.vignette(ctx, k, 0.55, '0,0,0', 0.45); },
  hook(ctx, text, t, a, k) {   // the hook written fast in big chalk, boxed
    const R = k.R, y = R.y + R.h * 0.3;
    const end = k.heading(ctx, text, R.x, y, R.w, k.base * 0.16, L, 0.25 + t * 2.5, { align: 'center', maxLines: 3 });
    rough(ctx, [[R.x - 10, y - 40], [R.x + R.w + 10, y - 36], [R.x + R.w + 6, end + 50], [R.x - 6, end + 46], [R.x - 10, y - 46]], 0.3 + 0.7 * eo(seg(t, 0, 0.4)), PINK, 7);
  },
};
export default L;

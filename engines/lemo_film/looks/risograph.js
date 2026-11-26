// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: risograph. Two soft inks (fluoro pink + blue) printed off-register with multiply, paper grain, ink dropout.
// No black outlines (that is pop_art). Style idea from Lemo-Opuscar by Lemomo (LemoLab),
// https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, TAU, hash, vnoise, mulberry, partial, poly, tile } from '../kit.js';

const PINK = '#ff48b0', BLUE = '#2a5bd7', PAPER = '#f4eedf';
let reg = 4;   // current misregistration in px; snaps in at each scene start

// draw `fn(color)` twice, one ink per pass, offset against each other and multiplied onto the paper
function two(ctx, fn, a = PINK, b = BLUE) {
  ctx.save(); ctx.globalCompositeOperation = 'multiply';
  ctx.save(); ctx.translate(reg, reg * 0.6); fn(a, 0); ctx.restore();
  ctx.save(); ctx.translate(-reg * 0.5, -reg * 0.3); fn(b, 1); ctx.restore();
  ctx.restore();
}

const L = {
  statStyle: 'left', flowStyle: 'steps',   // frame layout (kit.js), unique per look
  fonts: ["48px 'Lilita One'"],
  ink: BLUE, sub: '#8d84b0', bg: PAPER, acc: [PINK, BLUE], panelInk: BLUE,
  font: s => `${s}px 'Lilita One', 'Arial Black', Impact, sans-serif`,
  write(ctx, s, x, y, size, o) {
    const p = o.p ?? 1; if (p <= 0) return;
    const head = o.role === 'head' || o.role === 'num';
    ctx.save(); ctx.globalAlpha *= clamp(p * 2); ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    if (head) two(ctx, (c, i) => { ctx.fillStyle = c; ctx.fillText(s, x + (i ? 0 : size * 0.04 * (1 - eo(p)) * 8), y); });
    else { ctx.fillStyle = BLUE; ctx.globalCompositeOperation = 'multiply'; ctx.fillText(s, x, y); }
    ctx.restore();
  },
  stroke(ctx, pts, p, color, w) {
    if (p <= 0) return;
    const q = partial(pts, p);
    two(ctx, c => { ctx.strokeStyle = c; ctx.lineWidth = w * 1.6; ctx.lineCap = 'butt'; ctx.lineJoin = 'miter'; poly(ctx, q); ctx.stroke(); });
  },
  node(ctx, x, y, r, color, p, i) {
    if (p <= 0) return;
    two(ctx, (c, j) => { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(x + (j ? r * 0.35 : 0), y, r * 1.3 * eo(p), 0, TAU); ctx.fill(); });
  },
  panel(ctx, x, y, w, h, color, p, i) {   // a pink tint block, blue text prints over it
    if (p <= 0) return;
    ctx.save(); ctx.globalCompositeOperation = 'multiply'; ctx.globalAlpha *= 0.45 * p; ctx.fillStyle = (i || 0) % 2 ? '#9fb4f0' : '#ffa3d4';
    ctx.fillRect(x + reg, y + reg * 0.6, w * eo(p), h); ctx.restore();
  },
  bar(ctx, x, y, w, h, color, p, i) {
    if (p <= 0) return;
    const top = y + h * (1 - p);
    two(ctx, (c, j) => { ctx.fillStyle = c; ctx.globalAlpha *= j === i % 2 ? 1 : 0.35; ctx.fillRect(x, top, w, h * p); });
  },
  frame(ctx, r, p) {   // duotone: the photo printed in blue over a pink pass
    ctx.save(); ctx.globalCompositeOperation = 'screen'; ctx.fillStyle = PINK; ctx.globalAlpha *= 0.55 * p; ctx.fillRect(r.x, r.y, r.w, r.h); ctx.restore();
  },
  imgFilter: 'grayscale(1) contrast(1.3)',
  emblem(ctx, cx, cy, r, lt, k) {   // big overlapping shapes, slowly turning
    const a = lt * 0.3 + k.index, p = eo(seg(lt, 0, 0.6));
    ctx.save(); ctx.globalCompositeOperation = 'multiply';
    ctx.fillStyle = PINK; ctx.beginPath(); ctx.arc(cx - r * 0.3, cy, r * p, 0, TAU); ctx.fill();
    ctx.fillStyle = BLUE; ctx.globalAlpha *= 0.85; ctx.beginPath();
    for (let i = 0; i < 3; i++) { const b = a + i / 3 * TAU; ctx.lineTo(cx + r * 0.4 + Math.cos(b) * r * 1.05 * p, cy + Math.sin(b) * r * 1.05 * p); }
    ctx.fill(); ctx.restore();
  },
  ground(ctx, t, seed, k) {
    ctx.fillStyle = PAPER; ctx.fillRect(0, 0, k.W, k.H);
    // halftone-free tint shapes in the margins, slowly sliding (moves from frame 0)
    ctx.save(); ctx.globalCompositeOperation = 'multiply'; ctx.globalAlpha = 0.16;
    ctx.fillStyle = PINK; ctx.beginPath(); ctx.arc(k.W * 1.02 + Math.sin(t * 0.5) * 30, k.H * 0.02, k.W * 0.22, 0, TAU); ctx.fill();
    ctx.fillStyle = BLUE; ctx.fillRect(-k.W * 0.1 + Math.cos(t * 0.4) * 30, k.H * 0.84, k.W * 0.45, k.H * 0.2);
    ctx.restore();
    reg = 4 + 26 * (1 - eo(seg(k.t - k.film.scenes[k.index].start, 0, 0.35)));
  },
  scene(ctx, sc, lt, seed, k) { k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) {
    const dots = tile('riso' + seed, 256, 256, (g, w, h) => {   // ink dropout specks, paper coloured
      const r = mulberry(seed ^ 0x51); g.fillStyle = PAPER;
      for (let i = 0; i < 900; i++) { g.globalAlpha = 0.3 + r() * 0.7; g.fillRect(r() * w, r() * h, 1 + r() * 2, 1 + r() * 2); }
    });
    ctx.save(); ctx.fillStyle = ctx.createPattern(dots, 'repeat'); ctx.globalAlpha = 0.7; ctx.fillRect(0, 0, k.W, k.H); ctx.restore();
    k.grain(ctx, k, 0.08, 'multiply');
  },
  hook(ctx, text, t, a, k) {   // the title snaps into register from a wide offset
    const R = k.R; reg = 4 + 40 * (1 - eo(seg(t, 0, 0.3)));
    L.emblem.call(L, ctx, k.W / 2, R.y + R.h * 0.42, k.base * 0.38, t, k);
    k.heading(ctx, text, R.x, R.y + R.h * 0.33, R.w, k.base * 0.17, L, 1, { align: 'center', maxLines: 3, color: BLUE });
  },
};
export default L;

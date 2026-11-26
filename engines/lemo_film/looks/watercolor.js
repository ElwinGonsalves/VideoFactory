// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: watercolor. Soft washes that bloom and keep spreading, darker pigment at the wet edges, no hard lines.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, lerp, TAU, hash, vnoise, mulberry, partial, tile } from '../kit.js';

const PAPER = '#f7f1e3', INK = '#3d3a4b';
const PAL = ['#5b8fb9', '#e07a5f', '#81b29a', '#e9b44c', '#9b72aa'];

// one wash: an irregular blob, translucent body, darker rim (pigment gathers at the wet edge)
function wash(ctx, cx, cy, r, color, p, seed, alpha = 0.32) {
  if (p <= 0 || r <= 0) return;
  const n = 40, rr = r * (0.35 + 0.65 * eo(p)), pts = [];
  for (let i = 0; i < n; i++) { const a = i / n * TAU; pts.push([cx + Math.cos(a) * rr * (0.82 + 0.3 * vnoise(i * 0.6 + seed)), cy + Math.sin(a) * rr * (0.82 + 0.3 * vnoise(i * 0.6 + seed + 50))]); }
  ctx.save(); ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath();
  const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, rr * 1.1);
  g.addColorStop(0, color + '30'); g.addColorStop(0.75, color + '55'); g.addColorStop(1, color + '88');
  ctx.globalAlpha *= clamp(p * 2) * alpha / 0.32; ctx.fillStyle = g; ctx.fill();
  ctx.strokeStyle = color; ctx.globalAlpha *= 0.35; ctx.lineWidth = Math.max(2, r * 0.025); ctx.stroke();
  ctx.restore();
}

const L = {
  statStyle: 'low', flowStyle: 'across',   // frame layout (kit.js), unique per look
  fonts: [],
  ink: INK, sub: '#7d7486', bg: PAPER, acc: PAL, align: 'center',
  font: (s, role) => `${role === 'body' ? 'italic 400' : 'italic 700'} ${s}px Georgia, "Times New Roman", serif`,
  imgFilter: 'saturate(0.75) contrast(0.9) brightness(1.05) blur(0.6px)',
  write(ctx, s, x, y, size, o) {
    const p = o.p ?? 1; if (p <= 0) return;
    ctx.save(); ctx.globalAlpha *= clamp(p * 1.4) * 0.92; ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    ctx.fillStyle = o.color; ctx.shadowColor = 'rgba(61,58,75,0.25)'; ctx.shadowBlur = size * 0.12; ctx.fillText(s, x, y); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) {   // a line is a chain of overlapping blots, never a hard edge
    const q = partial(pts, p); if (q.length < 2) return;
    let len = 0; const step = Math.max(8, w * 1.4);
    for (let i = 1; i < q.length; i++) {
      const d = Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]);
      for (let s = 0; s < d; s += step, len += step) wash(ctx, lerp(q[i - 1][0], q[i][0], s / d), lerp(q[i - 1][1], q[i][1], s / d), w * 1.3, color, 1, len * 0.01, 0.22);
    }
  },
  node(ctx, x, y, r, color, p, i) { wash(ctx, x, y, r * 1.6, color, p, i * 3.3 + 1, 0.6); },
  panel(ctx, x, y, w, h, color, p, i) {   // a wide soft field behind the text
    if (p <= 0) return;
    ctx.save(); ctx.translate(x + w / 2, y + h / 2); ctx.scale(w / h, 1);
    wash(ctx, 0, 0, h * 0.62, color, p, (i || 0) * 2.7 + 5, 0.28); ctx.restore();
  },
  bar(ctx, x, y, w, h, color, p, i) {   // a bar is a column of washes rising from the bottom
    const n = Math.max(1, Math.round(h / (w * 0.7))), top = y + h * (1 - p);
    for (let j = 0; j < n; j++) { const yy = y + h - (j + 0.5) * h / n; if (yy > top) wash(ctx, x + w / 2, yy, w * 0.62, color, seg(p, j / n * 0.8, j / n * 0.8 + 0.3), i * 9 + j, 0.45); }
  },
  frame(ctx, r, p) {   // deckled paper edge around the photo
    ctx.save(); ctx.strokeStyle = PAPER; ctx.lineWidth = 26; ctx.globalAlpha *= p; ctx.filter = 'blur(6px)'; ctx.strokeRect(r.x, r.y, r.w, r.h); ctx.restore();
  },
  emblem(ctx, cx, cy, r, lt, k) {   // a cluster of blooming washes, petals around a core
    for (let i = 0; i < 6; i++) {
      const a = i / 6 * TAU + k.index, d = r * 0.62;
      wash(ctx, cx + Math.cos(a) * d, cy + Math.sin(a) * d, r * 0.7, PAL[(i + k.index) % PAL.length], eo(seg(lt, i * 0.12, 0.9 + i * 0.12)), i * 4.1 + k.index, 0.5);
    }
    wash(ctx, cx, cy, r * 0.55, PAL[(k.index + 3) % PAL.length], eo(seg(lt, 0.6, 1.4)), 40, 0.8);
  },
  ground(ctx, t, seed, k) {
    const paper = tile('paper' + seed, 540, 960, (g, w, h) => {   // cold-press paper with fibres
      g.fillStyle = PAPER; g.fillRect(0, 0, w, h);
      const r = mulberry(seed); g.strokeStyle = 'rgba(150,130,100,0.06)';
      for (let i = 0; i < 900; i++) { const x = r() * w, y = r() * h, a = r() * TAU, l = 3 + r() * 9; g.lineWidth = 0.6; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); }
    });
    ctx.drawImage(paper, 0, 0, k.W, k.H);
    // background washes bloom and drift all the time (moving from frame 0)
    for (let i = 0; i < 4; i++) {
      const x = k.W * hash(seed % 1000 + i * 1.3), y = k.H * (0.15 + 0.7 * hash(seed % 777 + i * 2.1));
      wash(ctx, x + Math.sin(t * 0.3 + i) * 30, y + Math.cos(t * 0.25 + i) * 30, k.W * (0.32 + 0.06 * Math.sin(t * 0.4 + i * 2)), PAL[(i + seed) % PAL.length], 1, i * 7 + 2, 0.2);
    }
  },
  scene(ctx, sc, lt, seed, k) { k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) {
    k.grain(ctx, k, 0.06, 'multiply');
    k.vignette(ctx, k, 0.18, '120,90,60', 0.5);
  },
  hook(ctx, text, t, a, k) {   // a huge wash blooms from the centre under the title
    const R = k.R;
    wash(ctx, k.W / 2, R.y + R.h * 0.42, k.W * 0.55, PAL[k.seed % PAL.length], 0.4 + 0.6 * eo(seg(t, 0, 0.4)), 11, 0.55);
    wash(ctx, k.W * 0.42, R.y + R.h * 0.5, k.W * 0.3, PAL[(k.seed + 2) % PAL.length], 0.3 + 0.7 * eo(seg(t, 0.05, 0.45)), 12, 0.5);
    k.heading(ctx, text, R.x, R.y + R.h * 0.33, R.w, k.base * 0.15, L, 1, { align: 'center', maxLines: 3 });
  },
};
export default L;

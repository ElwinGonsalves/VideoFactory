// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: woodcut. Black ink on cream only: lines carved in stroke by stroke, hatching for tone, a carved border.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, lerp, TAU, hash, vnoise, mulberry, partial, tile } from '../kit.js';

const INK = '#15110d', CREAM = '#efe6d0';

function gouge(ctx, pts, p, w, seed = 0) {   // a carved line: width swells and tapers along its length
  const q = partial(pts, p); if (q.length < 2) return;
  ctx.save(); ctx.strokeStyle = INK; ctx.lineCap = 'round';
  for (let i = 1; i < q.length; i++) {
    const d = Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]), n = Math.max(1, Math.ceil(d / 14));
    for (let j = 0; j < n; j++) {
      const f0 = j / n, f1 = (j + 1) / n;
      ctx.lineWidth = w * (0.55 + 0.7 * vnoise(seed + i * 3 + j * 0.4));
      ctx.beginPath(); ctx.moveTo(lerp(q[i - 1][0], q[i][0], f0), lerp(q[i - 1][1], q[i][1], f0)); ctx.lineTo(lerp(q[i - 1][0], q[i][0], f1), lerp(q[i - 1][1], q[i][1], f1)); ctx.stroke();
    }
  }
  ctx.restore();
}
function hatch(ctx, x, y, w, h, gap, angle, p, lw = 3) {   // parallel cuts revealed one by one
  ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip(); ctx.strokeStyle = INK; ctx.lineWidth = lw;
  const cx = x + w / 2, cy = y + h / 2, R = Math.hypot(w, h) / 2, n = Math.ceil(2 * R / gap), shown = Math.floor(n * clamp(p));
  ctx.translate(cx, cy); ctx.rotate(angle); ctx.beginPath();
  for (let i = 0; i < shown; i++) { const yy = -R + i * gap; ctx.moveTo(-R, yy); ctx.lineTo(R, yy); }
  ctx.stroke(); ctx.restore();
}

const L = {
  statStyle: 'ring', flowStyle: 'spine',   // frame layout (kit.js), unique per look
  fonts: [],
  ink: INK, sub: '#5a5146', bg: CREAM, acc: [INK], panelInk: INK, align: 'center',
  font: (s, role) => `${role === 'body' ? 700 : 900} ${s}px "Times New Roman", Georgia, serif`,
  write(ctx, s, x, y, size, o) {   // heavy serif, set like a block print
    const p = o.p ?? 1; if (p <= 0) return;
    ctx.save(); ctx.globalAlpha *= clamp(p * 2); ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    ctx.fillStyle = o.color; ctx.fillText(s, x, y + (1 - eo(p)) * size * 0.15); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) { gouge(ctx, pts, p, Math.max(4, w * 1.2), pts.length); },
  node(ctx, x, y, r, color, p) {   // black disc with a carved cream ring
    if (p <= 0) return;
    ctx.save(); ctx.fillStyle = INK; ctx.beginPath(); ctx.arc(x, y, r * 1.3 * eo(p), 0, TAU); ctx.fill();
    ctx.strokeStyle = CREAM; ctx.lineWidth = r * 0.2; ctx.beginPath(); ctx.arc(x, y, r * 0.75 * eo(p), 0, TAU); ctx.stroke(); ctx.restore();
  },
  panel(ctx, x, y, w, h, color, p) {   // hatched band at the left edge + carved rule underneath
    if (p <= 0) return;
    hatch(ctx, x, y, h * 0.5, h, 9, -0.8, p, 3);
    gouge(ctx, [[x, y + h], [x + w, y + h]], p, 4, x + y);
  },
  bar(ctx, x, y, w, h, color, p, i) {   // tone by hatching density; carved outline
    if (p <= 0) return;
    const top = y + h * (1 - p);
    hatch(ctx, x, top, w, h * p, 8 + (i % 3) * 4, i % 2 ? 0.8 : -0.8, 1, 3);
    gouge(ctx, [[x, y + h], [x, top], [x + w, top], [x + w, y + h]], 1, 6, i);
  },
  imgFilter: 'grayscale(1) contrast(3) brightness(1.1)',
  frame(ctx, r, p) {
    ctx.save(); ctx.globalCompositeOperation = 'multiply'; ctx.fillStyle = CREAM; ctx.globalAlpha *= p; ctx.fillRect(r.x, r.y, r.w, r.h); ctx.restore();
    gouge(ctx, [[r.x, r.y], [r.x + r.w, r.y], [r.x + r.w, r.y + r.h], [r.x, r.y + r.h], [r.x, r.y]], p, 10, 3);
  },
  emblem(ctx, cx, cy, r, lt, k) {   // a carved sun: hatched disc and rays cut one at a time
    const n = 16, p = seg(lt, 0, 1.6);
    for (let i = 0; i < n; i++) {
      const a = i / n * TAU + lt * 0.05, pr = seg(p, i / n * 0.8, i / n * 0.8 + 0.25);
      if (pr <= 0) continue;
      const r0 = r * 1.1, r1 = r * (i % 2 ? 1.55 : 1.85);
      ctx.save(); ctx.fillStyle = INK; ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a - 0.09) * r0, cy + Math.sin(a - 0.09) * r0);
      ctx.lineTo(cx + Math.cos(a) * lerp(r0, r1, pr), cy + Math.sin(a) * lerp(r0, r1, pr));
      ctx.lineTo(cx + Math.cos(a + 0.09) * r0, cy + Math.sin(a + 0.09) * r0); ctx.fill(); ctx.restore();
    }
    ctx.save(); ctx.beginPath(); ctx.arc(cx, cy, r, 0, TAU); ctx.clip();
    for (let i = 0; i < 24; i++) {   // curved hatching shades the disc
      const yy = cy - r + i * r / 12, pr = seg(lt, 0.2 + i * 0.03, 0.4 + i * 0.03);
      gouge(ctx, [[cx - r, yy], [cx, yy + r * 0.12], [cx + r, yy]], pr, 3 + (i / 24) * 5, i);
    }
    ctx.restore();
    gouge(ctx, [...Array(41)].map((_, i) => [cx + Math.cos(i / 40 * TAU) * r, cy + Math.sin(i / 40 * TAU) * r]), eo(seg(lt, 0, 0.8)), 8, 5);
  },
  ground(ctx, t, seed, k) {
    ctx.fillStyle = CREAM; ctx.fillRect(0, 0, k.W, k.H);
    ctx.save(); ctx.strokeStyle = 'rgba(80,60,30,0.08)'; ctx.lineWidth = 2;   // wood grain, slowly shifting
    for (let i = 0; i < 26; i++) { ctx.beginPath(); const y0 = i * k.H / 26; for (let x = 0; x <= k.W; x += 40) ctx.lineTo(x, y0 + Math.sin(x * 0.006 + i + t * 0.3) * 12 + vnoise(x * 0.01 + i) * 10); ctx.stroke(); }
    ctx.restore();
    // carved border with notches
    const b = k.W * 0.022;
    ctx.save(); ctx.fillStyle = INK; ctx.fillRect(0, 0, k.W, b); ctx.fillRect(0, k.H - b, k.W, b); ctx.fillRect(0, 0, b, k.H); ctx.fillRect(k.W - b, 0, b, k.H);
    for (let x = b; x < k.W - b; x += 28) { ctx.beginPath(); ctx.moveTo(x, b); ctx.lineTo(x + 14, b + 12); ctx.lineTo(x + 28, b); ctx.fill(); ctx.beginPath(); ctx.moveTo(x, k.H - b); ctx.lineTo(x + 14, k.H - b - 12); ctx.lineTo(x + 28, k.H - b); ctx.fill(); }
    ctx.restore();
  },
  scene(ctx, sc, lt, seed, k) { k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) {
    const dots = tile('wood' + seed, 256, 256, (g, w, h) => {   // uneven ink: cream specks over the black
      const r = mulberry(seed ^ 0x77); g.fillStyle = CREAM;
      for (let i = 0; i < 500; i++) { g.globalAlpha = 0.4 + r() * 0.6; g.fillRect(r() * w, r() * h, 1 + r() * 3, 1 + r() * 1.5); }
    });
    ctx.save(); ctx.fillStyle = ctx.createPattern(dots, 'repeat'); ctx.globalCompositeOperation = 'lighten'; ctx.fillRect(0, 0, k.W, k.H); ctx.restore();
  },
  hook(ctx, text, t, a, k) {   // a black block with the title knocked out in cream, cuts spreading
    const R = k.R, y = R.y + R.h * 0.25, h = R.h * 0.42;
    ctx.save(); ctx.fillStyle = INK; ctx.fillRect(R.x - 20, y, R.w + 40, h); ctx.restore();
    hatch(ctx, R.x - 20, y + h + 20, R.w + 40, R.h * 0.12, 12, 0, 0.4 + 0.6 * eo(seg(t, 0, 0.4)), 5);
    k.heading(ctx, text, R.x, y + h * 0.2, R.w, k.base * 0.15, L, 1, { align: 'center', maxLines: 3, color: CREAM });
  },
};
export default L;

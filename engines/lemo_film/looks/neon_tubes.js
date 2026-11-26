// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: neon_tubes. Bent glass tubes that flicker on one by one and glow on a night brick wall. No text grid.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, TAU, hash, vnoise, mulberry, partial, poly, tile } from '../kit.js';

const PINK = '#ff2d95', CYAN = '#00e5ff', YEL = '#ffe66d', VIO = '#b86bff', GRN = '#39ff14';
const PAL = [PINK, CYAN, YEL, VIO, GRN];

// a tube that buzzes on: off/on stutter for its first 0.4 s, then a faint hum
function lit(p, id) {
  if (p <= 0) return 0;
  if (p >= 1) return 0.93 + 0.07 * hash(Math.floor(id * 31));
  const step = Math.floor(p * 8);
  return hash(id * 17.3 + step) > 0.45 ? 0.5 + 0.5 * p : 0.22;
}
function tube(ctx, draw, color, w, on) {   // draw() builds the path; glow pass + colour pass + white core
  if (on <= 0.01) return;
  ctx.save(); ctx.lineCap = ctx.lineJoin = 'round'; ctx.globalAlpha *= on;
  ctx.shadowColor = color; ctx.shadowBlur = w * 6; ctx.strokeStyle = color; ctx.lineWidth = w * 1.8; ctx.globalAlpha *= 0.6; draw(); ctx.stroke();
  ctx.globalAlpha /= 0.6; ctx.shadowBlur = w * 2; ctx.lineWidth = w; draw(); ctx.stroke();
  ctx.shadowBlur = 0; ctx.strokeStyle = 'rgba(255,255,255,0.85)'; ctx.lineWidth = w * 0.32; draw(); ctx.stroke();
  ctx.restore();
}
const SHAPES = {   // neon signs on a unit circle
  bolt: (ctx, x, y, r) => { ctx.beginPath(); ctx.moveTo(x + r * 0.2, y - r); ctx.lineTo(x - r * 0.45, y + r * 0.1); ctx.lineTo(x + r * 0.05, y + r * 0.1); ctx.lineTo(x - r * 0.2, y + r); ctx.lineTo(x + r * 0.45, y - r * 0.15); ctx.lineTo(x - r * 0.05, y - r * 0.15); ctx.closePath(); },
  star: (ctx, x, y, r) => { ctx.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i / 10 * TAU, rr = i % 2 ? r * 0.42 : r; ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); } ctx.closePath(); },
  heart: (ctx, x, y, r) => { ctx.beginPath(); ctx.moveTo(x, y + r * 0.8); ctx.bezierCurveTo(x - r * 1.4, y - r * 0.1, x - r * 0.6, y - r * 1.1, x, y - r * 0.35); ctx.bezierCurveTo(x + r * 0.6, y - r * 1.1, x + r * 1.4, y - r * 0.1, x, y + r * 0.8); },
  arrow: (ctx, x, y, r) => { ctx.beginPath(); ctx.moveTo(x - r, y + r * 0.3); ctx.lineTo(x + r * 0.3, y + r * 0.3); ctx.lineTo(x + r * 0.3, y + r * 0.7); ctx.lineTo(x + r, y); ctx.lineTo(x + r * 0.3, y - r * 0.7); ctx.lineTo(x + r * 0.3, y - r * 0.3); ctx.lineTo(x - r, y - r * 0.3); ctx.closePath(); },
  eye: (ctx, x, y, r) => { ctx.beginPath(); ctx.moveTo(x - r, y); ctx.quadraticCurveTo(x, y - r * 1.1, x + r, y); ctx.quadraticCurveTo(x, y + r * 1.1, x - r, y); ctx.moveTo(x + r * 0.32, y); ctx.arc(x, y, r * 0.32, 0, TAU); },
};
const SHAPE_NAMES = Object.keys(SHAPES);

const L = {
  statStyle: 'ring', flowStyle: 'spine',   // frame layout (kit.js), unique per look
  fonts: ["48px 'Fredoka'"],
  ink: PINK, sub: '#6b4a5e', bg: '#120808', acc: PAL, panelInk: CYAN, align: 'center',
  font: (s, role) => `${role === 'body' ? 500 : 600} ${s}px 'Fredoka', "Segoe UI", sans-serif`,
  imgFilter: 'brightness(0.55) contrast(1.2) saturate(1.3)',
  write(ctx, s, x, y, size, o) {   // letters are tubes: stroked outlines with glow
    const on = lit(o.p ?? 1, s.length + x * 0.01);
    if (on <= 0.01) return;
    const color = o.role === 'body' ? (o.color === PINK ? CYAN : o.color) : o.color;
    ctx.save(); ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    tube(ctx, () => { ctx.beginPath(); ctx.strokeText(s, x, y); }, color, Math.max(1.5, size * 0.05), on);
    ctx.restore();
  },
  stroke(ctx, pts, p, color, w) { const q = partial(pts, p); tube(ctx, () => poly(ctx, q), color === '#aaa' || color === L.sub ? VIO : color, Math.max(4, w * 0.6), p > 0 ? 1 : 0); },
  node(ctx, x, y, r, color, p, i) { tube(ctx, () => { ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); }, color, r * 0.25, lit(p, i + 3)); },
  panel(ctx, x, y, w, h, color, p, i) { tube(ctx, () => k_rr(ctx, x, y, w, h, h * 0.3), color, 4, lit(p, (i || 0) + 9) * 0.8); },
  bar(ctx, x, y, w, h, color, p, i) {
    const top = y + h * (1 - p);
    if (p > 0) tube(ctx, () => k_rr(ctx, x, top, w, y + h - top, Math.min(w, h) * 0.2), color, 5, lit(seg(p, 0, 0.5), i + 20));
  },
  emblem(ctx, cx, cy, r, lt, k) {
    const name = SHAPE_NAMES[(k.index + (k.seed % 5)) % SHAPE_NAMES.length], color = PAL[(k.index + 1) % PAL.length];
    tube(ctx, () => SHAPES[name](ctx, cx, cy, r * 1.1), color, r * 0.07, lit(seg(lt, 0, 0.6), k.index + 40));
    tube(ctx, () => { ctx.beginPath(); ctx.arc(cx, cy, r * 1.55, 0, TAU); }, PAL[(k.index + 3) % PAL.length], r * 0.04, lit(seg(lt, 0.3, 0.9), k.index + 50));
  },
  frame(ctx, r, p) { tube(ctx, () => { ctx.beginPath(); ctx.rect(r.x, r.y, r.w, r.h); }, CYAN, 6, lit(p, 77)); },
  ground(ctx, t, seed, k) {
    const wall = tile('brick' + seed + k.W, k.W, k.H, (g, w, h) => {   // dark brick wall, each brick its own tone
      g.fillStyle = '#0b0505'; g.fillRect(0, 0, w, h);
      const r = mulberry(seed), bw = Math.round(w / 9), bh = Math.round(bw * 0.42);
      for (let y = 0, row = 0; y < h; y += bh, row++) for (let x = row % 2 ? -bw / 2 : 0; x < w; x += bw) {
        const v = 26 + r() * 22; g.fillStyle = `rgb(${v + 12},${v * 0.45},${v * 0.4})`; g.fillRect(x + 3, y + 3, bw - 6, bh - 6);
      }
    });
    ctx.drawImage(wall, 0, 0);
    // coloured light spilling on the wall, breathing with the tubes (moves from frame 0)
    const hum = 0.75 + 0.25 * vnoise(t * 6);
    for (const [fx, fy, c] of [[0.3, 0.3, '255,45,149'], [0.7, 0.6, '0,229,255']]) {
      const g = ctx.createRadialGradient(k.W * fx, k.H * fy, 0, k.W * fx, k.H * fy, k.W * 0.8);
      g.addColorStop(0, `rgba(${c},${0.22 * hum})`); g.addColorStop(1, `rgba(${c},0)`); ctx.fillStyle = g; ctx.fillRect(0, 0, k.W, k.H);
    }
    ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.fillRect(0, 0, k.W, k.H);
  },
  scene(ctx, sc, lt, seed, k) { k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) {
    k.vignette(ctx, k, 0.8, '0,0,0', 0.4);
    k.grain(ctx, k, 0.05, 'overlay');
  },
  hook(ctx, text, t, a, k) {   // the sign flickers on letter group by letter group
    const R = k.R, cy = R.y + R.h * 0.42;
    tube(ctx, () => k_rr(ctx, R.x, cy - R.h * 0.2, R.w, R.h * 0.4, 40), CYAN, 7, lit(0.3 + seg(t, 0, 0.35) * 0.7, 5));
    k.heading(ctx, text, R.x + R.w * 0.06, cy - R.h * 0.12, R.w * 0.88, k.base * 0.15, L, 0.2 + t * 3, { align: 'center', maxLines: 3 });
  },
};
function k_rr(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }
export default L;

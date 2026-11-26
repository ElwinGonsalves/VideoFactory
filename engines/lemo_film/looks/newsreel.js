// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: newsreel. Black-and-white film: iris-in per scene, intertitle frames, flicker, scratches, dust, gate weave.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, TAU, hash, vnoise, mulberry, partial, poly, circlePts } from '../kit.js';

const W1 = '#f2efe6', W2 = '#bdb8aa', BLK = '#0d0d0c';

function frameBox(ctx, x, y, w, h, p, lw = 3) {   // intertitle border: double rule with corner squares
  if (p <= 0) return;
  ctx.save(); ctx.globalAlpha *= p; ctx.strokeStyle = W1; ctx.lineWidth = lw;
  ctx.strokeRect(x, y, w, h); ctx.lineWidth = lw * 0.5; const g = lw * 3; ctx.strokeRect(x + g, y + g, w - 2 * g, h - 2 * g);
  ctx.fillStyle = W1; for (const [cx, cy] of [[x, y], [x + w, y], [x, y + h], [x + w, y + h]]) ctx.fillRect(cx - lw * 2.5, cy - lw * 2.5, lw * 5, lw * 5);
  ctx.restore();
}

const L = {
  statStyle: 'center', flowStyle: 'centre',   // frame layout (kit.js), unique per look
  fonts: ["48px 'IM Fell English'"],
  ink: W1, sub: W2, bg: BLK, acc: [W1, W2, '#8f8a7e'], align: 'center',
  font: (s, role) => `${s}px 'IM Fell English', Georgia, "Times New Roman", serif`,
  imgFilter: 'grayscale(1) contrast(1.45) brightness(0.92)',
  headDeco(ctx, r, lt) {
    const pad = r.size * 0.45;
    ctx.save(); ctx.fillStyle = BLK; ctx.globalAlpha *= 0.85; ctx.fillRect(r.x - pad, r.y - pad, r.w + 2 * pad, r.h + 2 * pad); ctx.restore();
    frameBox(ctx, r.x - pad, r.y - pad, r.w + 2 * pad, r.h + 2 * pad, eo(seg(lt, 0, 0.4)), Math.max(2, r.size * 0.05));
  },
  write(ctx, s, x, y, size, o) {
    const p = o.p ?? 1; if (p <= 0) return;
    ctx.save(); ctx.globalAlpha *= clamp(p * 2); ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    ctx.fillStyle = o.color; ctx.shadowColor = 'rgba(255,255,240,0.35)'; ctx.shadowBlur = size * 0.15; ctx.fillText(s, x, y); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) {   // hand-cranked: a hair of jitter per frame
    if (p <= 0) return;
    ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = w; ctx.lineCap = 'round'; ctx.setLineDash([w * 3, w * 1.4]);
    poly(ctx, partial(pts, p)); ctx.stroke(); ctx.restore();
  },
  node(ctx, x, y, r, color, p) {
    if (p <= 0) return;
    ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = r * 0.22; ctx.beginPath(); ctx.arc(x, y, r * eo(p), 0, TAU); ctx.stroke();
    ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x, y, r * 0.4 * eo(p), 0, TAU); ctx.fill(); ctx.restore();
  },
  panel(ctx, x, y, w, h, color, p) { frameBox(ctx, x, y, w, h, p * 0.9, 2); },
  bar(ctx, x, y, w, h, color, p) {   // engraved bars: outline + horizontal hatching
    if (p <= 0) return;
    const top = y + h * (1 - p);
    ctx.save(); ctx.strokeStyle = W1; ctx.lineWidth = 3; ctx.strokeRect(x, top, w, h * p);
    ctx.beginPath(); ctx.rect(x, top, w, h * p); ctx.clip(); ctx.lineWidth = 2; ctx.beginPath();
    for (let yy = top; yy < y + h; yy += 9) { ctx.moveTo(x, yy); ctx.lineTo(x + w, yy); } ctx.stroke(); ctx.restore();
  },
  frame(ctx, r, p) { frameBox(ctx, r.x - 10, r.y - 10, r.w + 20, r.h + 20, p, 4); },
  emblem(ctx, cx, cy, r, lt, k) {   // film-leader countdown: crosshair, rings and the sweeping wedge
    ctx.save();
    ctx.fillStyle = '#3a3935'; ctx.beginPath(); ctx.arc(cx, cy, r * 1.15, 0, TAU); ctx.fill();
    const sw = (lt % 1) * TAU;
    ctx.fillStyle = '#77736a'; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, r * 1.15, -Math.PI / 2, -Math.PI / 2 + sw); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = W1; ctx.lineWidth = r * 0.04;
    for (const f of [1, 0.8]) { ctx.beginPath(); ctx.arc(cx, cy, r * f, 0, TAU); ctx.stroke(); }
    ctx.beginPath(); ctx.moveTo(cx - r * 1.4, cy); ctx.lineTo(cx + r * 1.4, cy); ctx.moveTo(cx, cy - r * 1.4); ctx.lineTo(cx, cy + r * 1.4); ctx.stroke();
    ctx.font = `${r * 0.95}px 'IM Fell English', Georgia, serif`; ctx.fillStyle = W1; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(String(Math.max(1, 5 - Math.floor(lt))), cx, cy + r * 0.05);
    ctx.restore();
  },
  ground(ctx, t, seed, k) {
    const fl = 0.86 + 0.14 * hash(k.frame * 1.7 + seed % 97);   // exposure flicker every frame
    const g = ctx.createRadialGradient(k.W / 2, k.H * 0.45, 0, k.W / 2, k.H * 0.45, k.H * 0.7);
    g.addColorStop(0, `rgb(${58 * fl},${57 * fl},${53 * fl})`); g.addColorStop(1, `rgb(${16 * fl},${16 * fl},${15 * fl})`);
    ctx.fillStyle = g; ctx.fillRect(0, 0, k.W, k.H);
  },
  scene(ctx, sc, lt, seed, k) {
    const dx = (vnoise(k.t * 9) - 0.5) * 5, dy = (vnoise(k.t * 7 + 40) - 0.5) * 7;   // gate weave
    const iris = eo(seg(lt, 0, 0.55)) * Math.hypot(k.W, k.H) * 0.6 + 2;
    ctx.save(); ctx.translate(dx, dy);
    if (k.index > 0 || lt > 0.6) { ctx.beginPath(); ctx.arc(k.W / 2, k.H * 0.42, iris, 0, TAU); ctx.clip(); }
    k.layout(ctx, sc, lt, L, k);
    ctx.restore();
    if (lt < 0.55 && k.index > 0) {   // black outside the iris
      ctx.save(); ctx.fillStyle = BLK; ctx.beginPath(); ctx.rect(0, 0, k.W, k.H); ctx.arc(k.W / 2, k.H * 0.42, iris, 0, TAU, true); ctx.fill('evenodd'); ctx.restore();
    }
  },
  post(ctx, t, seed, k) {
    const r = mulberry((k.frame + 1) * 7919 ^ seed);
    ctx.save(); ctx.strokeStyle = 'rgba(235,232,220,0.5)';   // scratches
    for (let i = 0, n = Math.floor(r() * 3); i < n; i++) { const x = r() * k.W; ctx.lineWidth = 1 + r() * 2; ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x + (r() - 0.5) * 30, k.H); ctx.stroke(); }
    ctx.fillStyle = 'rgba(10,10,10,0.75)';   // dust and hairs
    for (let i = 0, n = 4 + Math.floor(r() * 8); i < n; i++) { ctx.beginPath(); ctx.ellipse(r() * k.W, r() * k.H, 1 + r() * 5, 1 + r() * 3, r() * TAU, 0, TAU); ctx.fill(); }
    if (r() < 0.3) { ctx.strokeStyle = 'rgba(10,10,10,0.6)'; ctx.lineWidth = 2; const x = r() * k.W, y = r() * k.H; ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(x + 40, y + 20, x + 20 + r() * 60, y + 70); ctx.stroke(); }
    ctx.restore();
    k.grain(ctx, k, 0.16, 'overlay');
    ctx.save(); ctx.globalCompositeOperation = 'saturation'; ctx.fillStyle = '#000'; ctx.fillRect(0, 0, k.W, k.H); ctx.restore();   // keep it B/W
    k.vignette(ctx, k, 0.7, '0,0,0', 0.5);
  },
  hook(ctx, text, t, a, k) {   // the opening intertitle, iris already opening at frame 0
    const R = k.R, iris = (0.35 + 0.65 * eo(seg(t, 0, 0.35))) * Math.hypot(k.W, k.H) * 0.6;
    ctx.save(); ctx.fillStyle = BLK; ctx.fillRect(0, 0, k.W, k.H);
    ctx.beginPath(); ctx.arc(k.W / 2, k.H * 0.42, iris, 0, TAU); ctx.clip();
    ctx.fillStyle = '#1b1a18'; ctx.fillRect(0, 0, k.W, k.H);
    frameBox(ctx, R.x, R.y + R.h * 0.18, R.w, R.h * 0.5, 1, 5);
    k.heading(ctx, text, R.x + R.w * 0.08, R.y + R.h * 0.3, R.w * 0.84, k.base * 0.15, { ...L, headDeco: null }, 1, { align: 'center', maxLines: 3 });
    ctx.restore();
  },
};
export default L;

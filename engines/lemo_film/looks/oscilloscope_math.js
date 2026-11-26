// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: oscilloscope_math. Phosphor-green traces on a CRT graticule; no cards, only bracket marks.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, TAU, hash, vnoise, partial, poly } from '../kit.js';

const G = '#7dff9a', DIM = '#1f6b35', AMB = '#ffd84a', CY = '#5fd7ff';
const glow = (ctx, c, b) => { ctx.shadowColor = c; ctx.shadowBlur = b; };

function trace(ctx, pts, p, color, w) {
  if (p <= 0 || pts.length < 2) return;
  const q = partial(pts, p);
  ctx.save(); ctx.lineCap = ctx.lineJoin = 'round';
  glow(ctx, color, w * 5); ctx.strokeStyle = color; ctx.globalAlpha *= 0.55; ctx.lineWidth = w * 2.2; poly(ctx, q); ctx.stroke();
  ctx.globalAlpha /= 0.55; ctx.lineWidth = w * 0.7; ctx.strokeStyle = '#eaffef'; poly(ctx, q); ctx.stroke();
  const [hx, hy] = q[q.length - 1];   // bright beam head
  if (p < 1) { ctx.fillStyle = '#fff'; glow(ctx, color, w * 8); ctx.beginPath(); ctx.arc(hx, hy, w * 1.4, 0, TAU); ctx.fill(); }
  ctx.restore();
}

const L = {
  statStyle: 'left', flowStyle: 'zigzag',   // frame layout (kit.js), unique per look
  fonts: [],
  ink: G, sub: DIM, headInk: G, bg: '#020a04', acc: [G, AMB, CY],
  font: (s, role) => `${role === 'body' ? 400 : 700} ${s}px Consolas, "Lucida Console", "Courier New", monospace`,
  write(ctx, s, x, y, size, o) {
    const p = o.p ?? 1; if (p <= 0) return;
    const n = Math.ceil(s.length * clamp(p * 1.4));   // typed in like a readout
    ctx.save(); ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    glow(ctx, o.color, size * 0.45); ctx.fillStyle = o.color; ctx.fillText(s.slice(0, n), x, y); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) { trace(ctx, pts, p, color, Math.max(2, w * 0.6)); },
  node(ctx, x, y, r, color, p) {
    if (p <= 0) return;
    ctx.save(); glow(ctx, color, r); ctx.strokeStyle = color; ctx.lineWidth = r * 0.2;
    ctx.beginPath(); ctx.arc(x, y, r * eo(p), 0, TAU); ctx.moveTo(x - r * 1.6, y); ctx.lineTo(x + r * 1.6, y); ctx.moveTo(x, y - r * 1.6); ctx.lineTo(x, y + r * 1.6); ctx.stroke(); ctx.restore();
  },
  panel(ctx, x, y, w, h, color, p) {   // measurement brackets instead of cards
    if (p <= 0) return;
    const c = Math.min(w, h) * 0.22 * eo(p);
    ctx.save(); glow(ctx, color, 10); ctx.strokeStyle = color; ctx.globalAlpha *= 0.8; ctx.lineWidth = 3; ctx.beginPath();
    for (const [px, py, sx, sy] of [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]]) { ctx.moveTo(px, py + sy * c); ctx.lineTo(px, py); ctx.lineTo(px + sx * c, py); }
    ctx.stroke(); ctx.restore();
  },
  bar(ctx, x, y, w, h, color, p) {   // vertical traces with a sampling dot
    this.stroke(ctx, [[x + w / 2, y + h], [x + w / 2, y + h * (1 - p)]], 1, color, w * 0.18);
  },
  emblem(ctx, cx, cy, r, lt, k) {   // Lissajous figure, ratio picked per scene
    const a = 1 + (k.index + Math.floor(hash(k.seed) * 3)) % 4, b = a + 1, ph = lt * 0.9;
    const pts = [...Array(241)].map((_, i) => { const s = i / 240 * TAU; return [cx + Math.sin(a * s + ph) * r * 1.2, cy + Math.sin(b * s) * r]; });
    this.stroke(ctx, pts, eo(seg(lt, 0, 1.4)), G, k.base * 0.008);
  },
  custom: {
    chart(ctx, v, A, lt, dur, S, k) {   // data as a sampled waveform on the graticule
      const d = (v.data || []).slice(0, 6), n = d.length, max = Math.max(...d.map(x => Math.abs(+x.value || 0)), 1e-9);
      const top = A.y + A.h * 0.08, bot = A.y + A.h * 0.7, lab = k.base * 0.045;
      S.stroke(ctx, [[A.x, bot], [A.x + A.w, bot]], 1, DIM, 3);
      const xs = d.map((_, i) => A.x + A.w * (i + 0.5) / n), ys = d.map(x => bot - (bot - top) * Math.abs(+x.value || 0) / max);
      const pts = [];
      for (let i = 0; i < n - 1; i++) for (let j = 0; j <= 20; j++) { const f = j / 20, e = (1 - Math.cos(f * Math.PI)) / 2; pts.push([xs[i] + (xs[i + 1] - xs[i]) * f, ys[i] + (ys[i + 1] - ys[i]) * e]); }
      const p = eo(seg(lt, 0.3, Math.min(dur * 0.7, 3)));
      S.stroke(ctx, pts, p, G, k.base * 0.01);
      d.forEach((x, i) => {
        const pi = seg(p, i / Math.max(1, n - 1) - 0.01, i / Math.max(1, n - 1) + 0.05);
        S.node(ctx, xs[i], ys[i], k.base * 0.018, AMB, pi);
        S.write(ctx, String(x.value), xs[i], ys[i] - lab * 1.8, lab, { font: S.font(lab, 'num'), color: AMB, align: 'center', p: pi });
        k.para(ctx, String(x.label ?? ''), xs[i], bot + lab * 0.6, A.w / n * 0.95, lab * 0.85, S, lt, 0.3 + i * 0.2, 'center', 2);
      });
    },
    stat(ctx, v, A, lt, dur, S, k) {   // readout plus a sine whose amplitude grows to the value
      k.stat(ctx, v, A, lt, dur, S, k);
      const y = A.y + A.h * 0.8, amp = A.h * 0.07 * eo(seg(lt, 0.3, 1.5));
      const pts = [...Array(160)].map((_, i) => [A.x + A.w * i / 159, y + Math.sin(i / 159 * TAU * 3 + lt * 4) * amp]);
      S.stroke(ctx, pts, 1, CY, k.base * 0.007);
    },
  },
  ground(ctx, t, seed, k) {
    ctx.fillStyle = '#020a04'; ctx.fillRect(0, 0, k.W, k.H);
    const R = k.R, cols = 8, cell = R.w / cols, rows = Math.ceil(R.h / cell);
    ctx.save(); ctx.strokeStyle = '#0c3318'; ctx.lineWidth = 2; ctx.beginPath();
    for (let i = 0; i <= cols; i++) { ctx.moveTo(R.x + i * cell, R.y); ctx.lineTo(R.x + i * cell, R.y + rows * cell); }
    for (let j = 0; j <= rows; j++) { ctx.moveTo(R.x, R.y + j * cell); ctx.lineTo(R.x + R.w, R.y + j * cell); }
    ctx.stroke(); ctx.strokeStyle = '#124a23'; ctx.beginPath();   // minor ticks on the centre axes
    const mx = R.x + R.w / 2, my = R.y + Math.floor(rows / 2) * cell;
    for (let i = 0; i <= cols * 5; i++) { ctx.moveTo(R.x + i * cell / 5, my - 8); ctx.lineTo(R.x + i * cell / 5, my + 8); }
    for (let j = 0; j <= rows * 5; j++) { ctx.moveTo(mx - 8, R.y + j * cell / 5); ctx.lineTo(mx + 8, R.y + j * cell / 5); }
    ctx.stroke(); ctx.restore();
    // idle carrier wave scrolling under everything: moves from frame 0
    const y0 = R.y + R.h * 0.93, pts = [...Array(120)].map((_, i) => [R.x + R.w * i / 119, y0 + Math.sin(i / 119 * TAU * 2 - t * 3) * R.h * 0.015 * (1 + vnoise(t * 2))]);
    ctx.save(); ctx.globalAlpha = 0.35; trace(ctx, pts, 1, G, 3); ctx.restore();
  },
  scene(ctx, sc, lt, seed, k) { k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) {
    ctx.save(); ctx.fillStyle = 'rgba(0,0,0,0.22)';
    for (let y = 0; y < k.H; y += 4) ctx.fillRect(0, y, k.W, 1.5);   // scanlines
    ctx.restore();
    ctx.save(); ctx.globalAlpha = 0.04 + 0.03 * hash(k.frame); ctx.fillStyle = G; ctx.fillRect(0, 0, k.W, k.H); ctx.restore();
    k.vignette(ctx, k, 0.6, '0,0,0', 0.5);
  },
  hook(ctx, text, t, a, k) {   // CRT powers on: a beam line opens into the readout
    const R = k.R, open = 0.6 + 0.4 * eo(seg(t, 0, 0.22)), cy = R.y + R.h * 0.45;
    trace(ctx, [[R.x, cy], [R.x + R.w, cy]], 1, G, 4 + 10 * (1 - open));
    ctx.save(); ctx.beginPath(); ctx.rect(0, cy - R.h * 0.4 * open, k.W, R.h * 0.4 * open - 6); ctx.clip();
    k.heading(ctx, text, R.x, cy - k.base * 0.36, R.w, k.base * 0.14, L, 0.3 + t * 3, { align: 'center', maxLines: 3 });
    ctx.restore();
  },
};
export default L;

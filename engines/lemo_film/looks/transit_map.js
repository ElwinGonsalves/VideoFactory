// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: transit_map. Every point is a station on a growing coloured line; 45-degree bends, no boxes.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, back, clamp, lerp, TAU, hash, partial, poly, wrap } from '../kit.js';

const LINES = ['#e3262f', '#0072bc', '#00a651', '#f7a800', '#8f4199', '#00a0b0'];
const INK = '#1d1d1b', PAPER = '#f6f4ee';
let current = LINES[0];   // this scene's line colour
const col = (k, i = 0) => LINES[(k.index + i + Math.floor(hash(k.seed) * 6)) % LINES.length];

function metro(ctx, pts, p, color, w) {
  if (p <= 0) return;
  ctx.save(); ctx.lineCap = ctx.lineJoin = 'round'; ctx.strokeStyle = color; ctx.lineWidth = w;
  const q = partial(pts, p); poly(ctx, q); ctx.stroke();
  if (p < 1) {   // the train at the head of the line
    const [x, y] = q[q.length - 1]; ctx.fillStyle = INK; ctx.beginPath(); ctx.arc(x, y, w * 0.75, 0, TAU); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x, y, w * 0.3, 0, TAU); ctx.fill();
  }
  ctx.restore();
}
function station(ctx, x, y, r, color, p, big) {
  if (p <= 0) return;
  const s = back(p);
  ctx.save(); ctx.fillStyle = '#fff'; ctx.strokeStyle = big ? INK : color; ctx.lineWidth = r * (big ? 0.42 : 0.5);
  ctx.beginPath(); ctx.arc(x, y, r * s * (big ? 1.35 : 1), 0, TAU); ctx.fill(); ctx.stroke(); ctx.restore();
}
// a route through the body area: stations alternate sides after a 45-degree jog
function route(A, n, k) {
  const vert = k.H >= k.W, pts = [];
  for (let i = 0; i < n; i++) {
    const f = (i + 0.5) / n;
    if (vert) pts.push([A.x + k.base * (i % 2 ? 0.2 : 0.08) , A.y + A.h * f]);
    else pts.push([A.x + A.w * f, A.y + A.h * (i % 2 ? 0.42 : 0.28)]);
  }
  return pts;
}
function line45(pts) {   // turn straight hops into vertical runs with 45-degree bends
  const out = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], dx = x1 - x0, dy = y1 - y0;
    const d = Math.min(Math.abs(dx), Math.abs(dy));
    if (Math.abs(dy) >= Math.abs(dx)) { const m = y0 + (dy - Math.sign(dy) * d) / 2; out.push([x0, m], [x1, m + Math.sign(dy) * d], [x1, y1]); }
    else { const m = x0 + (dx - Math.sign(dx) * d) / 2; out.push([m, y0], [m + Math.sign(dx) * d, y1], [x1, y1]); }
  }
  return out;
}
function stops(ctx, its, A, lt, dur, S, k, color) {
  const n = its.length, pts = route(A, n, k), path = line45(pts), size = k.base * 0.058, vert = k.H >= k.W;
  const tk = i => 0.3 + i * Math.min(0.85, Math.max(0.25, dur * 0.6 / n));
  const p = eo(seg(lt, 0.2, tk(n - 1) + 0.2));
  metro(ctx, path, p, color, k.base * 0.03);
  its.forEach((s, i) => {
    const t0 = tk(i), ps = eo(seg(lt, t0, t0 + 0.35)), [x, y] = pts[i];
    station(ctx, x, y, k.base * 0.028, color, ps, i === 0 || i === n - 1);
    if (vert) k.para(ctx, s, A.x + k.base * 0.3, y - size * 0.62, A.w - k.base * 0.3, size, S, lt, t0, 'left', 2);
    else k.para(ctx, s, x, y + k.base * 0.07, A.w / n * 0.9, size, S, lt, t0, 'center', 3);
  });
}
function roundel(ctx, cx, cy, r, color, p, label, S) {
  if (p <= 0) return;
  ctx.save(); ctx.translate(cx, cy); ctx.scale(back(p), back(p));
  ctx.strokeStyle = color; ctx.lineWidth = r * 0.28; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.stroke();
  ctx.fillStyle = '#10357a'; ctx.fillRect(-r * 1.45, -r * 0.24, r * 2.9, r * 0.48);
  if (label) { const size = r * 0.3; ctx.font = S.font(size, 'head'); ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    let s = label; while (ctx.measureText(s).width > r * 2.7 && s.length > 3) s = s.slice(0, -2) + '…'; ctx.fillText(s, 0, 2); }
  ctx.restore();
}

const L = {
  fonts: [],
  ink: INK, sub: '#8a8a85', bg: PAPER, acc: LINES,
  font: (s, role) => `${role === 'body' ? 600 : 800} ${s}px "Segoe UI", "Helvetica Neue", Arial, sans-serif`,
  headDeco(ctx, r, lt) {   // line badge: a coloured bar beside the station name
    const p = eo(seg(lt, 0, 0.4));
    ctx.save(); ctx.fillStyle = current; ctx.fillRect(r.x - r.size * 0.45, r.y, r.size * 0.22, r.h * p); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) { metro(ctx, pts, p, color, Math.max(w, 6)); },
  node(ctx, x, y, r, color, p, i) { station(ctx, x, y, r, color, p, i === 0); },
  panel() {},
  bar(ctx, x, y, w, h, color, p) {   // each bar is a branch line rising to a terminus
    metro(ctx, [[x + w / 2, y + h], [x + w / 2, y + h * (1 - p) + 1]], 1, color, w * 0.32);
    station(ctx, x + w / 2, y + h * (1 - p), w * 0.2, color, seg(p, 0.6, 1), true);
  },
  emblem(ctx, cx, cy, r, lt, k, v) { roundel(ctx, cx, cy, r, col(k), eo(seg(lt, 0, 0.6)), (v && (v.label || v.heading) || '').split(' ').slice(0, 2).join(' '), this); },
  custom: {
    list(ctx, v, A, lt, dur, S, k) { stops(ctx, k.items(v), A, lt, dur, S, k, col(k)); },
    flow(ctx, v, A, lt, dur, S, k) { stops(ctx, k.items(v), A, lt, dur, S, k, col(k)); },
    hub(ctx, v, A, lt, dur, S, k) {   // an interchange: every item is its own line leaving the hub
      const its = k.items(v).slice(0, 6), n = its.length, cx = A.x + A.w / 2, cy = A.y + A.h * 0.42, size = k.base * 0.05;
      its.forEach((s, i) => {
        const a = -Math.PI / 2 + (i + 0.5) * TAU / n, R = Math.min(A.w * 0.36, A.h * 0.36);
        const end = [cx + Math.cos(a) * R, cy + Math.sin(a) * R * 1.15], t0 = 0.4 + i * Math.min(0.6, dur * 0.5 / n);
        const p = eo(seg(lt, t0, t0 + 0.6)), c = LINES[(i + k.index) % LINES.length];
        metro(ctx, line45([[cx, cy], end]), p, c, k.base * 0.024);
        station(ctx, end[0], end[1], k.base * 0.026, c, seg(p, 0.8, 1), false);
        const lx = clamp(end[0], A.x + A.w * 0.2, A.x + A.w * 0.8), ly = end[1] + (Math.sin(a) > 0 ? k.base * 0.05 : -k.base * 0.13);
        k.para(ctx, s, lx, ly, A.w * 0.42, size, S, lt, t0 + 0.3, 'center', 2);
      });
      station(ctx, cx, cy, k.base * 0.05, INK, eo(seg(lt, 0, 0.4)), true);
    },
    stat(ctx, v, A, lt, dur, S, k) {
      roundel(ctx, A.x + A.w / 2, A.y + A.h * 0.8, k.base * 0.17, col(k), eo(seg(lt, 0.6, 1.1)), '', S);
      k.stat(ctx, v, A, lt, dur, S, k);
    },
  },
  ground(ctx, t, seed, k) {
    ctx.fillStyle = PAPER; ctx.fillRect(0, 0, k.W, k.H);
    ctx.save(); ctx.strokeStyle = '#e9e6dc'; ctx.lineWidth = 2; ctx.beginPath();   // faint 45-degree map grid
    for (let x = -k.H; x < k.W; x += 90) { ctx.moveTo(x, 0); ctx.lineTo(x + k.H, k.H); }
    ctx.stroke();
    ctx.strokeStyle = '#d6e9f5'; ctx.lineWidth = k.base * 0.09; ctx.lineCap = 'round'; ctx.beginPath();   // the river
    ctx.moveTo(-50, k.H * 0.83); ctx.bezierCurveTo(k.W * 0.3, k.H * 0.76, k.W * 0.6, k.H * 0.92, k.W + 50, k.H * 0.84); ctx.stroke();
    // a grey background line with a train already running at frame 0
    const y = k.H * 0.88, bg = [[-20, y], [k.W * 0.4, y], [k.W * 0.5, y - k.W * 0.1], [k.W + 20, y - k.W * 0.1]];
    ctx.strokeStyle = '#cfcdc6'; ctx.lineWidth = 14; poly(ctx, bg); ctx.stroke();
    const tp = partial(bg, (t * 0.12) % 1), [tx, ty] = tp[tp.length - 1];
    ctx.fillStyle = '#9b9a94'; ctx.beginPath(); ctx.arc(tx, ty, 12, 0, TAU); ctx.fill();
    ctx.restore();
  },
  scene(ctx, sc, lt, seed, k) { current = col(k); k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) {
    ctx.save(); ctx.strokeStyle = INK; ctx.lineWidth = 6; ctx.strokeRect(k.W * 0.025, k.H * 0.015, k.W * 0.95, k.H * 0.97); ctx.restore();
  },
  hook(ctx, text, t, a, k) {   // a line races across, then the name board
    const R = k.R, y = R.y + R.h * 0.62, c = col(k);
    metro(ctx, [[0, y], [k.W * 0.3, y], [k.W * 0.42, y - k.W * 0.12], [k.W, y - k.W * 0.12]], 0.35 + 0.65 * eo(seg(t, 0, 0.35)), c, k.base * 0.04);
    [0.12, 0.5, 0.85].forEach((f, i) => station(ctx, k.W * f, f < 0.36 ? y : y - k.W * 0.12, k.base * 0.035, c, seg(t, i * 0.08, i * 0.08 + 0.15), i === 1));
    ctx.save(); ctx.font = L.font(k.base * 0.13, 'head');
    const ls = wrap(ctx, text, R.w * 0.86).slice(0, 3), lh = k.base * 0.15, bh = ls.length * lh + k.base * 0.08, by = R.y + R.h * 0.2;
    ctx.fillStyle = '#10357a'; k.rrect(ctx, R.x, by, R.w, bh, 18); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    ls.forEach((l, i) => ctx.fillText(l, R.x + R.w / 2, by + k.base * 0.05 + i * lh));
    ctx.restore();
  },
};
export default L;

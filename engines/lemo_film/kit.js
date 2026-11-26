// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Shared layout kit for the lemo_film looks: one layout per visual type, all inside the safe zone
// (9:16: 6% top/left, 15% right, 22% bottom, as studio/src/format.ts; other ratios 5%).
// Looks restyle it through hooks (write, stroke, node, panel, bar, emblem, frame, headDeco) or replace a
// layout with `custom[kind]`. Helpers come from Lemo-Opuscar's MIT core/lib.js, read from the clone at runtime.
import { clamp, lerp, seg, ss, eo, ei, back, mulberry, hash, vnoise, TAU } from '/core/lib.js';
export { clamp, lerp, seg, ss, eo, ei, back, mulberry, hash, vnoise, TAU };

export const safe = (W, H) => {
  if (H > W) return { x: W * 0.06, y: H * 0.06, w: W * (1 - 0.06 - 0.15), h: H * (1 - 0.06 - 0.22) };
  const m = Math.min(W, H) * 0.05;
  return { x: m, y: m, w: W - 2 * m, h: H - 2 * m };
};

// ---------------------------------------------------------------- text
export function wrap(ctx, text, maxW) {
  const lines = []; let cur = '';
  for (const w of String(text || '').split(/\s+/).filter(Boolean)) {
    const s = cur ? cur + ' ' + w : w;
    if (cur && ctx.measureText(s).width > maxW) { lines.push(cur); cur = w; } else cur = s;
  }
  if (cur) lines.push(cur);
  return lines;
}
export function fit(ctx, text, font, maxW, size, min, maxLines) {
  for (let s = Math.round(size); s >= min; s -= 2) {
    ctx.font = font(s);
    const l = wrap(ctx, text, maxW);
    if (l.length <= maxLines && l.every(x => ctx.measureText(x).width <= maxW)) return { size: s, lines: l };
  }
  ctx.font = font(min);
  return { size: min, lines: wrap(ctx, text, maxW).slice(0, maxLines) };
}
export const headingOf = (v, sc) => String(v.heading || v.text || v.bubble || v.label ||
  String((sc && sc.narration) || '').split(/\s+/).slice(0, 8).join(' '));
export const subOf = v => v.heading ? (v.text || v.label || v.bubble || '') : (v.text && v.label ? v.label : '');
export function items(v) {
  if (v.events && v.events.length) return v.events.slice(0, 6).map(e => [e.when, e.label].filter(Boolean).join(': ').slice(0, 48));
  const it = (v.items && v.items.length ? v.items : v.draw_cues && v.draw_cues.length ? v.draw_cues
    : v.data && v.data.length ? v.data.map(d => `${d.label} ${d.value}`) : v.countries || []);
  return it.slice(0, 6).map(s => String(s).slice(0, 48));
}
export function kind(v) {
  const t = v.type || 'headline', n = items(v).length;
  if (t === 'stat' || t === 'counter') return v.value != null && v.value !== '' ? 'stat' : n ? 'list' : 'headline';
  if (t === 'chart') return (v.data || []).length >= 2 ? 'chart' : n ? 'list' : 'headline';
  if (t === 'flow' || t === 'timeline') return n >= 2 ? 'flow' : 'headline';
  if (t === 'image') return v.src ? 'image' : 'headline';
  if (t === 'diagram') return n >= 2 ? 'hub' : 'headline';
  return n ? 'list' : 'headline';
}
// "$4.2bn" counting up: keeps prefix, suffix and decimals
export function counter(value, p) {
  const m = /^([^\d-]*)(-?[\d,]*\.?\d+)(.*)$/.exec(String(value ?? ''));
  if (!m) return String(value ?? '');
  const num = parseFloat(m[2].replace(/,/g, '')), dec = (m[2].split('.')[1] || '').length;
  let s = (num * clamp(p)).toFixed(dec);
  if (m[2].includes(',')) s = Number(s).toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec });
  return m[1] + s + m[3];
}
const num = (x, p) => { const v = x * p; return Number.isInteger(x) ? String(Math.round(v)) : v.toFixed(1); };

// ---------------------------------------------------------------- geometry
export function partial(pts, p) {
  if (p >= 1 || pts.length < 2) return pts;
  const L = []; let tot = 0;
  for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); L.push(d); tot += d; }
  let left = tot * Math.max(0, p); const out = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    if (left >= L[i - 1]) { out.push(pts[i]); left -= L[i - 1]; continue; }
    const f = L[i - 1] ? left / L[i - 1] : 0;
    out.push([lerp(pts[i - 1][0], pts[i][0], f), lerp(pts[i - 1][1], pts[i][1], f)]);
    break;
  }
  return out;
}
export function poly(ctx, pts) { ctx.beginPath(); pts.forEach((q, i) => (i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]))); }
export function rrect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }
export const circlePts = (cx, cy, r, n = 48, a0 = -Math.PI / 2) => [...Array(n + 1)].map((_, i) => [cx + Math.cos(a0 + i / n * TAU) * r, cy + Math.sin(a0 + i / n * TAU) * r]);

// ---------------------------------------------------------------- textures (cached offscreen canvases)
const tiles = {};
export function tile(key, w, h, paint) {
  if (!tiles[key]) { const c = document.createElement('canvas'); c.width = w; c.height = h; paint(c.getContext('2d'), w, h); tiles[key] = c; }
  return tiles[key];
}
export function grain(ctx, k, alpha, op = 'overlay', size = 256) {
  const c = tile('grain' + size, size, size, (g, w, h) => {
    const d = g.createImageData(w, h), r = mulberry(k.seed ^ 0x9e3779b9);
    for (let i = 0; i < d.data.length; i += 4) { const v = r() * 255; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 255; }
    g.putImageData(d, 0, 0);
  });
  const ox = Math.floor(hash(k.frame + 0.13) * size), oy = Math.floor(hash(k.frame + 0.71) * size);
  ctx.save(); ctx.globalAlpha = alpha; ctx.globalCompositeOperation = op;
  ctx.translate(-ox, -oy); ctx.fillStyle = ctx.createPattern(c, 'repeat'); ctx.fillRect(0, 0, k.W + ox, k.H + oy);
  ctx.restore();
}
export function vignette(ctx, k, alpha, rgb = '0,0,0', inner = 0.45) {
  const g = ctx.createRadialGradient(k.W / 2, k.H / 2, Math.min(k.W, k.H) * inner, k.W / 2, k.H / 2, Math.hypot(k.W, k.H) / 2);
  g.addColorStop(0, `rgba(${rgb},0)`); g.addColorStop(1, `rgba(${rgb},${alpha})`);
  ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, 0, k.W, k.H); ctx.restore();
}
export function pixelate(ctx, k, f) {
  const w = Math.ceil(k.W / f), h = Math.ceil(k.H / f);
  const c = tile('pix' + w + 'x' + h, w, h, () => {}), g = c.getContext('2d');
  g.imageSmoothingEnabled = true; g.clearRect(0, 0, w, h); g.drawImage(ctx.canvas, 0, 0, w, h);
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = false; ctx.clearRect(0, 0, k.W, k.H);
  ctx.drawImage(c, 0, 0, w * f, h * f); ctx.restore();
}
export function kenburns(ctx, img, r, p, seed, filter) {
  const s = Math.max(r.w / img.width, r.h / img.height) * (1.06 + 0.12 * p), dw = img.width * s, dh = img.height * s;
  const dir = hash(seed) * TAU, ox = Math.cos(dir) * (dw - r.w) / 2 * (p - 0.5) * 0.9, oy = Math.sin(dir) * (dh - r.h) / 2 * (p - 0.5) * 0.9;
  ctx.save(); ctx.beginPath(); ctx.rect(r.x, r.y, r.w, r.h); ctx.clip();
  if (filter) ctx.filter = filter;
  ctx.drawImage(img, r.x + (r.w - dw) / 2 + ox, r.y + (r.h - dh) / 2 + oy, dw, dh);
  ctx.restore();
}

// ---------------------------------------------------------------- default hooks (looks override them)
export const DEFAULTS = {
  align: 'left', ink: '#fff', sub: '#aaa', bg: '#000', acc: ['#fff', '#aaa'],
  font: s => `700 ${s}px sans-serif`,
  write(ctx, s, x, y, size, o) {
    const p = o.p ?? 1; if (p <= 0) return;
    ctx.save(); ctx.globalAlpha *= clamp(p * 1.6); ctx.font = o.font; ctx.fillStyle = o.color;
    ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    ctx.fillText(s, x, y + (1 - eo(p)) * size * 0.3); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) {
    if (p <= 0) return;
    ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = w; ctx.lineCap = ctx.lineJoin = 'round';
    poly(ctx, partial(pts, p)); ctx.stroke(); ctx.restore();
  },
  node(ctx, x, y, r, color, p) {
    if (p <= 0) return;
    ctx.save(); ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x, y, r * back(p), 0, TAU); ctx.fill(); ctx.restore();
  },
  panel(ctx, x, y, w, h, color, p) {
    if (p <= 0) return;
    ctx.save(); ctx.globalAlpha *= 0.18 * p; ctx.fillStyle = color; rrect(ctx, x, y, w, h, h * 0.2); ctx.fill(); ctx.restore();
  },
  bar(ctx, x, y, w, h, color, p) { if (p > 0) { ctx.save(); ctx.fillStyle = color; ctx.fillRect(x, y + h * (1 - p), w, h * p); ctx.restore(); } },
  emblem(ctx, cx, cy, r, lt, k) {
    for (let i = 0; i < 3; i++) this.stroke(ctx, circlePts(cx, cy, r * (1 - i * 0.22), 40, lt * (i % 2 ? -1 : 1) + i), eo(seg(lt, i * 0.15, 0.8 + i * 0.15)) * 0.8, this.acc[i % this.acc.length], r * 0.06);
  },
};
const cache = new WeakMap();
export function full(st) {
  if (!cache.has(st)) {
    const S = { ...DEFAULTS, ...st };
    for (const key of Object.keys(S)) if (typeof S[key] === 'function') S[key] = S[key].bind(S);
    cache.set(st, S);
  }
  return cache.get(st);
}
const tk = (i, n, dur, t0 = 0.3, cap = 0.85) => t0 + i * Math.min(cap, Math.max(0.2, dur * 0.6 / Math.max(1, n)));

// ---------------------------------------------------------------- layouts
export function heading(ctx, text, x, y, w, size, st, lt, o = {}) {
  const S = full(st);
  const f = fit(ctx, text, s => S.font(s, 'head'), w, size, Math.round(size * 0.55), o.maxLines || 3);
  const lh = f.size * (o.lh || 1.14), h = f.lines.length * lh;
  if (S.headDeco) S.headDeco(ctx, { x, y, w, h, size: f.size }, lt);
  const t0 = o.t0 || 0;
  f.lines.forEach((ln, i) => S.write(ctx, ln, o.align === 'center' ? x + w / 2 : x, y + i * lh, f.size,
    { font: S.font(f.size, 'head'), color: o.color || S.headInk || S.ink, align: o.align, p: seg(lt, t0 + i * 0.12, t0 + i * 0.12 + 0.45), role: 'head' }));
  return y + h;
}
export function para(ctx, text, x, y, w, size, st, lt, t0 = 0, align = 'left', maxLines = 3, color) {
  const S = full(st);
  ctx.font = S.font(size, 'body');
  const lines = wrap(ctx, text, w).slice(0, maxLines), lh = size * 1.25;
  lines.forEach((ln, i) => S.write(ctx, ln, x, y + i * lh, size, { font: S.font(size, 'body'), color: color || S.ink, align, p: seg(lt, t0 + i * 0.1, t0 + i * 0.1 + 0.4), role: 'body' }));
  return y + lines.length * lh;
}
// Looks pick a frame layout with `statStyle` (center | left | ring | low) and `flowStyle`
// (spine | steps | zigzag | across | centre | cards), so two looks never share the same geometry by default.
export function stat(ctx, v, A, lt, dur, S, k) {
  const p = eo(seg(lt, 0.2, Math.min(1.6, dur * 0.5))), cx = A.x + A.w / 2, st = S.statStyle || 'center';
  const num = (x, y, w, size, align) => {
    const f = fit(ctx, String(v.value), s => S.font(s, 'num'), w, size, Math.round(k.base * 0.1), 1);
    S.write(ctx, counter(v.value, p), x, y, f.size, { font: S.font(f.size, 'num'), color: S.acc[0], align, p: seg(lt, 0.05, 0.4), role: 'num' });
    return f.size;
  };
  if (st === 'left') {   // huge number flush left, a short rule, the label under it
    const vy = A.y + A.h * 0.12, fs = num(A.x, vy, A.w, k.base * 0.36, 'left'), uy = vy + fs * 1.1;
    S.stroke(ctx, [[A.x, uy], [A.x + A.w * 0.55, uy]], eo(seg(lt, 0.4, 1.2)), S.acc[1 % S.acc.length], k.base * 0.02);
    if (v.label) para(ctx, v.label, A.x, uy + k.base * 0.05, A.w * 0.85, k.base * 0.072, S, lt, 0.8, 'left', 3);
    return;
  }
  if (st === 'ring') {   // the number inside a ring that draws itself, the label below
    const r = Math.min(A.w * 0.4, A.h * 0.26), cy = A.y + r * 1.15;
    S.stroke(ctx, circlePts(cx, cy, r, 64), eo(seg(lt, 0.1, Math.min(1.8, dur * 0.6))), S.acc[1 % S.acc.length], k.base * 0.016);
    const fs = fit(ctx, String(v.value), s => S.font(s, 'num'), r * 1.55, k.base * 0.22, Math.round(k.base * 0.1), 1).size;
    num(cx, cy - fs * 0.55, r * 1.55, fs, 'center');
    if (v.label) para(ctx, v.label, cx, cy + r + k.base * 0.06, A.w * 0.92, k.base * 0.066, S, lt, 0.8, 'center', 3);
    return;
  }
  if (st === 'low') {   // the label reads first, then the number lands big in the lower half
    let y = A.y + A.h * 0.04;
    if (v.label) y = para(ctx, v.label, A.x, y, A.w * 0.9, k.base * 0.075, S, lt, 0.1, 'left', 3);
    S.stroke(ctx, [[A.x, y + k.base * 0.05], [A.x + A.w, y + k.base * 0.05]], eo(seg(lt, 0.3, 1.0)), S.acc[1 % S.acc.length], k.base * 0.01);
    num(A.x + A.w, Math.max(y + k.base * 0.12, A.y + A.h * 0.42), A.w, k.base * 0.34, 'right');
    return;
  }
  const f = fit(ctx, String(v.value), s => S.font(s, 'num'), A.w * 0.92, k.base * 0.3, Math.round(k.base * 0.1), 1);
  const vy = A.y + A.h * 0.22;
  S.write(ctx, counter(v.value, p), cx, vy, f.size, { font: S.font(f.size, 'num'), color: S.acc[0], align: 'center', p: seg(lt, 0.05, 0.4), role: 'num' });
  const uy = vy + f.size * 1.1;
  S.stroke(ctx, [[cx - A.w * 0.32, uy], [cx + A.w * 0.32, uy]], eo(seg(lt, 0.4, 1.2)), S.acc[1 % S.acc.length], k.base * 0.014);
  if (v.label) para(ctx, v.label, cx, uy + k.base * 0.05, A.w * 0.92, k.base * 0.068, S, lt, 0.8, 'center', 3);
}
export function chart(ctx, v, A, lt, dur, S, k) {
  const d = (v.data || []).slice(0, 6).map(x => ({ label: String(x.label ?? ''), value: +x.value || 0 }));
  const max = Math.max(...d.map(x => Math.abs(x.value)), 1e-9), n = d.length, lab = k.base * 0.048;
  const top = A.y + lab * 1.8, bottom = A.y + A.h - lab * 3.2, slot = A.w / n, bw = slot * 0.58;
  S.stroke(ctx, [[A.x, bottom], [A.x + A.w, bottom]], eo(seg(lt, 0, 0.5)), S.sub, k.base * 0.007);
  d.forEach((x, i) => {
    const t0 = tk(i, n, dur, 0.3, 0.5), p = eo(seg(lt, t0, t0 + 0.8));
    const h = (bottom - top) * Math.abs(x.value) / max, bx = A.x + slot * i + (slot - bw) / 2;
    S.bar(ctx, bx, bottom - h, bw, h, S.acc[i % S.acc.length], p, i);
    S.write(ctx, num(x.value, p), bx + bw / 2, bottom - h * p - lab * 1.35, lab, { font: S.font(lab, 'num'), color: S.ink, align: 'center', p: seg(lt, t0, t0 + 0.3) });
    para(ctx, x.label, bx + bw / 2, bottom + lab * 0.5, slot * 0.96, lab * 0.8, S, lt, t0, 'center', 2);
  });
}
function flowCards(ctx, its, A, lt, dur, S, k, grid) {   // numbered panels: a stack (steps) or a 2-column grid (cards)
  const n = its.length, size = k.base * 0.056, cols = grid ? 2 : 1, rows = Math.ceil(n / cols), gap = k.base * 0.035;
  const cw = (A.w - gap * (cols - 1)) / cols, ch = Math.min((A.h - gap * (rows - 1)) / rows, grid ? A.w * 0.5 : size * 3.6);
  its.forEach((s, i) => {
    const t0 = tk(i, n, dur), p = eo(seg(lt, t0, t0 + 0.45)), c = i % cols, r = Math.floor(i / cols);
    const x = A.x + c * (cw + gap) + (grid ? 0 : (1 - p) * -k.base * 0.06), y = A.y + r * (ch + gap);
    S.panel(ctx, x, y, cw, ch, S.acc[i % S.acc.length], p, i);
    const ns = grid ? size * 1.6 : size * 1.25;
    S.write(ctx, String(i + 1), x + size * 0.5, y + (grid ? size * 0.4 : (ch - ns) / 2), ns, { font: S.font(ns, 'num'), color: S.acc[i % S.acc.length], align: 'left', p, role: 'num' });
    if (grid) para(ctx, s, x + size * 0.5, y + size * 2.3, cw - size, size, S, lt, t0, 'left', 3, S.panelInk);
    else para(ctx, s, x + size * 2.1, y + ch / 2 - size * 0.62, cw - size * 2.6, size, S, lt, t0, 'left', 2, S.panelInk);
    if (i < n - 1 && !grid) S.stroke(ctx, [[x + size * 0.85, y + ch], [x + size * 0.85, y + ch + gap]], p, S.sub, k.base * 0.008);
  });
}
export function flow(ctx, v, A, lt, dur, S, k) {
  const its = items(v), n = its.length, vert = k.H >= k.W, size = k.base * 0.058, fs = S.flowStyle || 'spine';
  if (fs === 'steps' || fs === 'cards') return flowCards(ctx, its, A, lt, dur, S, k, fs === 'cards');
  const at = i => A.y + A.h * ((i + 0.5) / n) * 0.92;
  const pts = S.flowPath ? S.flowPath(A, n, k)
    : !vert ? its.map((_, i) => [A.x + A.w * ((i + 0.5) / n), A.y + A.h * 0.35])
    : fs === 'zigzag' ? its.map((_, i) => [i % 2 ? A.x + A.w * 0.62 : A.x + k.base * 0.07, at(i)])
    : fs === 'across' ? its.map((_, i) => [A.x + k.base * 0.07 + (A.w * 0.3) * (i / Math.max(1, n - 1)), at(i)])
    : fs === 'centre' ? its.map((_, i) => [A.x + A.w / 2, at(i)])
    : its.map((_, i) => [A.x + k.base * 0.07, A.y + A.h * ((i + 0.5) / n)]);
  let q = 0;
  for (let i = 0; i < n - 1; i++) q += seg(lt, tk(i, n, dur) + 0.1, tk(i + 1, n, dur));
  S.stroke(ctx, pts, n > 1 ? q / (n - 1) : 1, S.line || S.acc[0], k.base * 0.016);
  its.forEach((s, i) => {
    const t0 = tk(i, n, dur), p = eo(seg(lt, t0, t0 + 0.45)), [x, y] = pts[i];
    S.node(ctx, x, y, k.base * 0.032, S.acc[i % S.acc.length], p, i);
    if (vert && fs === 'centre') {   // a plate in the ground colour keeps the spine from running through the label
      ctx.font = S.font(size, 'body');
      const ls = wrap(ctx, s, A.w * 0.9).slice(0, 2), lw = Math.max(...ls.map(l => ctx.measureText(l).width)) + size, ly = y + k.base * 0.05;
      ctx.save(); ctx.globalAlpha *= p; ctx.fillStyle = S.bg; ctx.fillRect(x - lw / 2, ly - size * 0.2, lw, ls.length * size * 1.25 + size * 0.3); ctx.restore();
      para(ctx, s, x, ly, A.w * 0.9, size, S, lt, t0, 'center', 2);
    }
    else if (vert && fs === 'zigzag' && i % 2) para(ctx, s, x - k.base * 0.08, y - size * 0.65, x - A.x - k.base * 0.1, size, S, lt, t0, 'right', 2);
    else if (vert) para(ctx, s, x + k.base * 0.08, y - size * 0.65, A.x + A.w - x - k.base * 0.08, size, S, lt, t0, 'left', 2);
    else para(ctx, s, x, y + k.base * 0.08, A.w / n * 0.92, size, S, lt, t0, 'center', 3);
  });
}
export function hub(ctx, v, A, lt, dur, S, k) {
  const its = items(v).slice(0, 6), n = its.length, cx = A.x + A.w / 2, cy = A.y + A.h * 0.45;
  const rx = A.w * 0.3, ry = A.h * 0.34, rr = k.base * 0.11, size = k.base * 0.05, bw = A.w * 0.4;
  S.emblem(ctx, cx, cy, rr, lt, k, v);
  its.forEach((s, i) => {
    const a = -Math.PI / 2 + (i + (n % 2 === 0 && n > 2 ? 0.5 : 0)) * TAU / n;
    const x = cx + Math.cos(a) * rx, y = cy + Math.sin(a) * ry, t0 = tk(i, n, dur, 0.4, 0.7), p = eo(seg(lt, t0, t0 + 0.5));
    S.stroke(ctx, [[cx + Math.cos(a) * rr * 1.15, cy + Math.sin(a) * rr * 1.15], [lerp(cx, x, 0.68), lerp(cy, y, 0.68)]], p, S.sub, k.base * 0.008);
    ctx.font = S.font(size, 'body');
    const ls = wrap(ctx, s, bw * 0.86).slice(0, 3), bh = ls.length * size * 1.25 + size * 0.8;
    const bx = clamp(x - bw / 2, A.x, A.x + A.w - bw), by = clamp(y - bh / 2, A.y, A.y + A.h - bh);
    S.panel(ctx, bx, by, bw, bh, S.acc[i % S.acc.length], p, i);
    ls.forEach((l, j) => S.write(ctx, l, bx + bw / 2, by + size * 0.4 + j * size * 1.25, size, { font: S.font(size, 'body'), color: S.panelInk || S.ink, align: 'center', p }));
  });
}
export function list(ctx, v, A, lt, dur, S, k) {
  const its = items(v), n = its.length, size = k.base * 0.06, rowH = Math.min(A.h / n, size * 3.4);
  const y0 = A.y + (A.h - rowH * n) * 0.3;
  its.forEach((s, i) => {
    const t0 = tk(i, n, dur), p = eo(seg(lt, t0, t0 + 0.5)), y = y0 + i * rowH;
    S.panel(ctx, A.x, y + rowH * 0.08, A.w, rowH * 0.84, S.acc[i % S.acc.length], p, i);
    S.node(ctx, A.x + size * 0.9, y + rowH / 2, size * 0.3, S.acc[i % S.acc.length], p, i);
    ctx.font = S.font(size, 'body');
    const lines = Math.min(2, wrap(ctx, s, A.w - size * 2.2).length);
    para(ctx, s, A.x + size * 1.7, y + rowH / 2 - lines * size * 0.62, A.w - size * 2.2, size, S, lt, t0, 'left', 2, S.panelInk);
  });
}
export function image(ctx, v, A, lt, dur, S, k, sc) {
  const img = k.images[v.src];
  if (!img) return headline(ctx, v, A, lt, dur, S, k, sc);
  const r = { x: A.x, y: A.y, w: A.w, h: A.h * 0.74 }, p = eo(seg(lt, 0, 0.5));
  ctx.save(); ctx.globalAlpha *= p; kenburns(ctx, img, r, lt / dur, k.seed + k.index, S.imgFilter); ctx.restore();
  if (S.frame) S.frame(ctx, r, p, k);
  let y = r.y + r.h + k.base * 0.02;
  if (v.credit) { S.write(ctx, String(v.credit).slice(0, 60), r.x + r.w, y, k.base * 0.026, { font: S.font(k.base * 0.026, 'body'), color: S.sub, align: 'right', p }); y += k.base * 0.05; }
  const sub = v.label || (v.heading && v.text) || '';
  if (sub) para(ctx, sub, r.x, y, r.w, k.base * 0.055, S, lt, 0.6, 'left', 2);
}
export function headline(ctx, v, A, lt, dur, S, k, sc) {
  S.emblem(ctx, A.x + A.w / 2, A.y + A.h * 0.26, Math.min(A.w, A.h) * 0.2, lt, k, v);
  const y = heading(ctx, headingOf(v, sc), A.x, A.y + A.h * 0.5, A.w, k.base * 0.12, S, lt, { align: 'center', maxLines: 4, t0: 0.15 });
  const sub = subOf(v);
  if (sub) para(ctx, sub, A.x + A.w / 2, y + k.base * 0.04, A.w, k.base * 0.058, S, lt, 0.7, 'center', 3);
}
export const BODY = { stat, chart, flow, hub, list, image, headline };

export function layout(ctx, sc, lt, st, k, A = k.R) {
  const S = full(st), v = sc.visual || {}, K = kind(v), dur = sc.end - sc.start;
  const body = (S.custom && S.custom[K]) || BODY[K];
  ctx.save();
  ctx.globalAlpha *= 1 - seg(lt, dur - 0.2, dur);
  if (K === 'headline') body(ctx, v, A, lt, dur, S, k, sc);
  else {
    const head = K === 'stat' && !v.heading ? '' : headingOf(v, sc);   // a bare stat shows its label under the number only
    const y = head ? heading(ctx, head, A.x, A.y, A.w, k.base * 0.095, S, lt, { align: S.align }) + k.base * 0.07 : A.y + k.base * 0.08;
    body(ctx, v, { x: A.x, y, w: A.w, h: A.y + A.h - y }, lt, dur, S, k, sc);
  }
  ctx.restore();
  return K;
}
// default hook card: the cover text, big and centered, popping in from frame 0
export function hookCard(ctx, text, t, a, k, st) {
  const S = full(st), R = k.R, s = lerp(0.86, 1, back(seg(t, 0, 0.3)));
  ctx.save(); ctx.translate(k.W / 2, R.y + R.h * 0.42); ctx.scale(s, s); ctx.translate(-k.W / 2, -(R.y + R.h * 0.42));
  heading(ctx, text, R.x, R.y + R.h * 0.34, R.w, k.base * 0.16, S, 1, { align: 'center', maxLines: 3 });
  ctx.restore();
}

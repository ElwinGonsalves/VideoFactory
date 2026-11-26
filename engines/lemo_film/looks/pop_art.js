// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: pop_art. Primaries, thick black outlines, Ben-Day dot screens, comic panels and burst captions.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, back, clamp, TAU, hash, partial, poly, tile, wrap } from '../kit.js';

const Y = '#ffde00', RED = '#e4002b', BLUE = '#0057b8', K = '#111111', WH = '#ffffff';

function dots(ctx, color, bg, size) {   // Ben-Day dot screen as a pattern
  const c = tile('dots' + color + bg + size, size, size, (g, w) => {
    g.fillStyle = bg; g.fillRect(0, 0, w, w); g.fillStyle = color;
    for (const [x, y] of [[w / 4, w / 4], [w * 3 / 4, w * 3 / 4]]) { g.beginPath(); g.arc(x, y, w * 0.17, 0, TAU); g.fill(); }
  });
  return ctx.createPattern(c, 'repeat');
}
function burst(ctx, cx, cy, r, s, fill, n = 14) {
  ctx.save(); ctx.translate(cx, cy); ctx.scale(s, s); ctx.beginPath();
  for (let i = 0; i < n * 2; i++) { const a = i / (n * 2) * TAU, rr = i % 2 ? r * 0.68 : r * (1 + 0.12 * hash(i)); ctx.lineTo(Math.cos(a) * rr * 1.15, Math.sin(a) * rr); }
  ctx.closePath(); ctx.fillStyle = fill; ctx.fill(); ctx.lineWidth = r * 0.06; ctx.strokeStyle = K; ctx.lineJoin = 'miter'; ctx.stroke(); ctx.restore();
}
function outlined(ctx, s, x, y, size, fill, align = 'center') {
  ctx.save(); ctx.font = L.font(size, 'head'); ctx.textAlign = align; ctx.textBaseline = 'top'; ctx.lineJoin = 'round';
  ctx.fillStyle = K; ctx.fillText(s, x + size * 0.07, y + size * 0.07);   // hard offset shadow
  ctx.lineWidth = size * 0.14; ctx.strokeStyle = K; ctx.strokeText(s, x, y); ctx.fillStyle = fill; ctx.fillText(s, x, y); ctx.restore();
}

const L = {
  statStyle: 'center', flowStyle: 'cards',   // frame layout (kit.js), unique per look
  fonts: ["48px 'Lilita One'"],
  ink: K, sub: '#333', bg: Y, acc: [RED, BLUE, Y], panelInk: K,
  font: (s, role) => `${role === 'body' ? 700 : 900} ${s}px Impact, 'Lilita One', "Arial Black", sans-serif`,
  imgFilter: 'saturate(2.2) contrast(1.4)',
  headDeco(ctx, r, lt) {   // the caption box of a comic panel
    const p = back(seg(lt, 0, 0.3)), pad = r.size * 0.3;
    ctx.save(); ctx.translate(r.x, r.y); ctx.scale(p, p); ctx.fillStyle = WH; ctx.fillRect(-pad, -pad, r.w + pad * 2, r.h + pad * 2);
    ctx.lineWidth = 8; ctx.strokeStyle = K; ctx.strokeRect(-pad, -pad, r.w + pad * 2, r.h + pad * 2); ctx.restore();
  },
  write(ctx, s, x, y, size, o) {
    const p = o.p ?? 1; if (p <= 0) return;
    const sc = back(clamp(p * 1.4));
    ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc);
    if (o.role === 'num') outlined(ctx, s, 0, 0, size, RED, o.align);
    else { ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top'; ctx.fillStyle = o.color; ctx.fillText(s, 0, 0); }
    ctx.restore();
  },
  stroke(ctx, pts, p, color, w) {   // black casing under a coloured core
    if (p <= 0) return;
    const q = partial(pts, p), lw = Math.max(8, w * 1.4);
    ctx.save(); ctx.lineCap = ctx.lineJoin = 'round'; ctx.strokeStyle = K; ctx.lineWidth = lw * 1.9; poly(ctx, q); ctx.stroke();
    ctx.strokeStyle = color === K ? RED : color; ctx.lineWidth = lw; poly(ctx, q); ctx.stroke(); ctx.restore();
  },
  node(ctx, x, y, r, color, p) {
    if (p <= 0) return;
    ctx.save(); ctx.beginPath(); ctx.arc(x, y, r * 1.5 * back(p), 0, TAU); ctx.fillStyle = dots(ctx, color, WH, 14); ctx.fill();
    ctx.lineWidth = 6; ctx.strokeStyle = K; ctx.stroke(); ctx.restore();
  },
  panel(ctx, x, y, w, h, color, p, i) {   // comic panel: white, thick border, hard shadow
    if (p <= 0) return;
    const s = back(p);
    ctx.save(); ctx.translate(x + w / 2, y + h / 2); ctx.rotate(((i || 0) % 2 ? 1 : -1) * 0.015); ctx.scale(s, s); ctx.translate(-w / 2, -h / 2);
    ctx.fillStyle = K; ctx.fillRect(10, 10, w, h); ctx.fillStyle = WH; ctx.fillRect(0, 0, w, h);
    ctx.lineWidth = 7; ctx.strokeStyle = K; ctx.strokeRect(0, 0, w, h); ctx.restore();
  },
  bar(ctx, x, y, w, h, color, p, i) {
    if (p <= 0) return;
    const top = y + h * (1 - back(p) * 1);
    ctx.save(); ctx.fillStyle = K; ctx.fillRect(x + 10, top + 10, w, y + h - top); ctx.fillStyle = dots(ctx, i % 2 ? BLUE : RED, WH, 16); ctx.fillRect(x, top, w, y + h - top);
    ctx.lineWidth = 7; ctx.strokeStyle = K; ctx.strokeRect(x, top, w, y + h - top); ctx.restore();
  },
  frame(ctx, r, p) { ctx.save(); ctx.lineWidth = 14; ctx.strokeStyle = K; ctx.globalAlpha *= p; ctx.strokeRect(r.x, r.y, r.w, r.h); ctx.restore(); },
  emblem(ctx, cx, cy, r, lt, k, v) {   // comic burst with the scene's key word
    const s = back(seg(lt, 0, 0.35)) * (1 + 0.03 * Math.sin(lt * 8));
    burst(ctx, cx, cy, r * 1.3, s, k.index % 2 ? RED : BLUE);
    burst(ctx, cx, cy, r * 0.95, s, Y, 11);
    const word = String((v && (v.heading || v.text)) || 'WOW').split(/\s+/).sort((a, b) => b.length - a.length)[0].toUpperCase().slice(0, 9) + '!';
    ctx.save(); ctx.font = L.font(r * 0.4, 'head'); const fs = Math.min(r * 0.4, r * 1.6 / Math.max(1, ctx.measureText(word).width / (r * 0.4)));
    ctx.translate(cx, cy); ctx.rotate(-0.08); ctx.scale(s, s); outlined(ctx, word, 0, -fs * 0.55, fs, WH); ctx.restore();
  },
  custom: {
    stat(ctx, v, A, lt, dur, S, k) {   // the number inside a burst, the label in a caption panel below it
      const cx = A.x + A.w / 2, r = k.base * 0.32, cy = A.y + r * 1.15, s = back(seg(lt, 0, 0.35));
      burst(ctx, cx, cy, r, s, Y);
      const f = k.fit(ctx, String(v.value), z => L.font(z, 'num'), r * 1.7, r * 0.75, r * 0.3, 1);
      ctx.save(); ctx.translate(cx, cy); ctx.scale(s, s); ctx.rotate(-0.06);
      outlined(ctx, k.counter(v.value, eo(seg(lt, 0.2, Math.min(1.6, dur * 0.5)))), 0, -f.size * 0.55, f.size, RED); ctx.restore();
      if (!v.label) return;
      const size = k.base * 0.065, y = cy + r * 1.3; ctx.font = L.font(size, 'body');
      const n = Math.min(3, k.wrap(ctx, v.label, A.w * 0.84).length), h = n * size * 1.25 + size;
      S.panel(ctx, A.x + A.w * 0.04, y, A.w * 0.92, h, WH, eo(seg(lt, 0.6, 1)), 1);
      k.para(ctx, v.label, cx, y + size * 0.5, A.w * 0.84, size, S, lt, 0.7, 'center', 3);
    },
  },
  ground(ctx, t, seed, k) {
    ctx.fillStyle = Y; ctx.fillRect(0, 0, k.W, k.H);
    ctx.save(); ctx.translate(k.W / 2, k.H * 0.42); ctx.rotate(t * 0.15);   // speed rays turning from frame 0
    for (let i = 0; i < 18; i++) { ctx.fillStyle = i % 2 ? '#ffe94d' : '#ffd000'; ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, k.H, i / 18 * TAU, (i + 1) / 18 * TAU); ctx.fill(); }
    ctx.restore();
    ctx.save(); ctx.globalAlpha = 0.35; ctx.fillStyle = dots(ctx, RED, 'rgba(0,0,0,0)', 22 + Math.round(2 * Math.sin(t * 2))); ctx.fillRect(0, 0, k.W, k.H); ctx.restore();
  },
  scene(ctx, sc, lt, seed, k) { k.layout(ctx, sc, lt, L, k); },
  post(ctx, t, seed, k) {
    ctx.save(); ctx.lineWidth = k.W * 0.03; ctx.strokeStyle = K; ctx.strokeRect(0, 0, k.W, k.H); ctx.restore();
  },
  hook(ctx, text, t, a, k) {   // the burst explodes in with the hook inside
    const R = k.R, s = 0.55 + 0.45 * back(seg(t, 0, 0.3)), cy = R.y + R.h * 0.42;
    burst(ctx, k.W / 2, cy, R.w * 0.62, s, RED, 16); burst(ctx, k.W / 2, cy, R.w * 0.5, s, Y, 13);
    ctx.save(); ctx.font = L.font(k.base * 0.13, 'head');
    const ls = wrap(ctx, String(text).toUpperCase(), R.w * 0.7).slice(0, 3), lh = k.base * 0.14;
    ls.forEach((l, i) => outlined(ctx, l, k.W / 2, cy + (i - ls.length / 2) * lh * s, k.base * 0.13 * s, WH));
    ctx.restore();
  },
};
export default L;

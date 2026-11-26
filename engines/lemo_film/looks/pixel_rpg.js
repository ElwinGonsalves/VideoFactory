// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: pixel_rpg. A pixel-art game: HUD with level, hearts and an XP bar that fills each scene, dialogue-box
// headings, level-map flows, sprites; the whole frame is drawn on a coarse pixel grid.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, TAU, hash, partial, wrap } from '../kit.js';

const SKY = '#5c94fc', NAVY = '#1c2a8c', WH = '#fcfcfc', K = '#000000', GOLD = '#fcbc3c', RED = '#e40058', GRN = '#00a800', DIRT = '#c84c0c';
const COLORS = { K, W: WH, G: '#58d854', R: RED, Y: GOLD, B: '#a05a2c', S: '#fcb48c', U: '#3c64f4' };
const SPRITES = {
  slime: ['....GGGG....', '..GGGGGGGG..', '.GGGGGGGGGG.', '.GGKWGGKWGG.', 'GGGKKGGKKGGG', 'GGGGGGGGGGGG', 'GGGGGKKGGGGG', '.GGGGGGGGGG.', '..GGGGGGGG..'],
  chest: ['..KKKKKKKK..', '.KBBBBBBBBK.', 'KBBBBBBBBBBK', 'KYYYYYYYYYYK', 'KBBBBYYBBBBK', 'KBBBBYYBBBBK', 'KBBBBBBBBBBK', 'KYYYYYYYYYYK', 'KBBBBBBBBBBK', 'KKKKKKKKKKKK'],
  heart: ['.RR...RR.', 'RRRR.RRRR', 'RRWRRRRRR', 'RRRRRRRRR', '.RRRRRRR.', '..RRRRR..', '...RRR...', '....R....'],
  hero: ['...KKKK...', '..KRRRRK..', '.KRRRRRRK.', '.KSSSSSSK.', '.KSKSSKSK.', '.KSSSSSSK.', '..KUUUUK..', '.KUUUUUUK.', 'KSKUUUUKSK', '.K.UUUU.K.', '..KU..UK..', '..KK..KK..'],
};
const NAMES = Object.keys(SPRITES);
const PX = 4;   // final pixel size; everything is snapped to this grid in post

function sprite(ctx, name, cx, cy, size) {
  const rows = SPRITES[name], s = Math.max(PX, Math.round(size / rows.length / PX) * PX), w = rows[0].length * s, h = rows.length * s;
  const x0 = Math.round((cx - w / 2) / PX) * PX, y0 = Math.round((cy - h / 2) / PX) * PX;
  rows.forEach((r, j) => [...r].forEach((ch, i) => { if (COLORS[ch]) { ctx.fillStyle = COLORS[ch]; ctx.fillRect(x0 + i * s, y0 + j * s, s, s); } }));
}
function box(ctx, x, y, w, h, fill = NAVY) {   // the classic RPG window
  ctx.fillStyle = K; ctx.fillRect(x - 8, y - 8, w + 16, h + 16);
  ctx.fillStyle = WH; ctx.fillRect(x - 4, y - 4, w + 8, h + 8);
  ctx.fillStyle = fill; ctx.fillRect(x, y, w, h);
}
function outlinedText(ctx, s, x, y, size, color, align = 'left') {
  ctx.save(); ctx.font = L.font(size); ctx.textAlign = align; ctx.textBaseline = 'top';
  ctx.fillStyle = K; for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1], [1, 1]]) ctx.fillText(s, x + dx * size * 0.08, y + dy * size * 0.08);
  ctx.fillStyle = color; ctx.fillText(s, x, y); ctx.restore();
}
const hudH = k => k.base * 0.12;

const L = {
  statStyle: 'low', flowStyle: 'steps',   // frame layout (kit.js), unique per look
  fonts: [],
  ink: WH, sub: '#bcbcbc', bg: SKY, acc: [GOLD, RED, '#58d854', '#3cbcfc'], panelInk: WH,
  font: s => `900 ${s}px "Courier New", Consolas, monospace`,
  imgFilter: 'saturate(1.6) contrast(1.2)',
  headDeco(ctx, r, lt) {   // headings sit in a dialogue box
    const pad = r.size * 0.35;
    box(ctx, r.x - pad * 0.5, r.y - pad, r.w + pad, r.h + pad * 2);
    if (Math.floor(lt * 3) % 2 === 0) { ctx.fillStyle = WH; const x = r.x + r.w - pad * 0.4, y = r.y + r.h + pad * 0.1; ctx.beginPath(); ctx.moveTo(x - 14, y); ctx.lineTo(x + 14, y); ctx.lineTo(x, y + 14); ctx.fill(); }
  },
  write(ctx, s, x, y, size, o) {   // typed out, white with a black edge
    const p = o.p ?? 1; if (p <= 0) return;
    outlinedText(ctx, s.slice(0, Math.ceil(s.length * clamp(p * 1.3))), x, y, size, o.role === 'num' ? GOLD : o.color === L.ink || !o.color ? WH : o.color, o.align);
  },
  stroke(ctx, pts, p, color, w) {   // a dotted path of square steps
    const q = partial(pts, p); if (q.length < 2) return;
    const s = Math.max(PX * 3, Math.round(w / PX) * PX);
    ctx.fillStyle = color === L.sub ? WH : color;
    for (let i = 1; i < q.length; i++) {
      const d = Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]);
      for (let t = 0; t < d; t += s * 2) { const f = t / d; ctx.fillRect(Math.round((q[i - 1][0] + (q[i][0] - q[i - 1][0]) * f - s / 2) / PX) * PX, Math.round((q[i - 1][1] + (q[i][1] - q[i - 1][1]) * f - s / 2) / PX) * PX, s, s); }
    }
  },
  node(ctx, x, y, r, color, p) {   // a "?" block that pops up when reached
    if (p <= 0) return;
    const s = Math.round(r * 2.4 / PX) * PX, bump = p < 1 ? -Math.sin(p * Math.PI) * r : 0;
    ctx.fillStyle = K; ctx.fillRect(x - s / 2 - PX, y - s / 2 - PX + bump, s + PX * 2, s + PX * 2);
    ctx.fillStyle = color; ctx.fillRect(x - s / 2, y - s / 2 + bump, s, s);
    ctx.fillStyle = 'rgba(255,255,255,0.6)'; ctx.fillRect(x - s / 2, y - s / 2 + bump, s, PX * 2);
    outlinedText(ctx, '?', x, y - s * 0.38 + bump, s * 0.75, WH, 'center');
  },
  panel(ctx, x, y, w, h, color, p) { if (p > 0) { ctx.save(); ctx.globalAlpha *= clamp(p * 2); box(ctx, x + 8, y + 8, w - 16, h - 16); ctx.restore(); } },
  bar(ctx, x, y, w, h, color, p) {
    if (p <= 0) return;
    const top = Math.round((y + h * (1 - p)) / PX) * PX;
    ctx.fillStyle = K; ctx.fillRect(x - PX * 2, top - PX * 2, w + PX * 4, y + h - top + PX * 2);
    ctx.fillStyle = color; ctx.fillRect(x, top, w, y + h - top);
    ctx.fillStyle = 'rgba(255,255,255,0.45)'; ctx.fillRect(x, top, PX * 3, y + h - top);
  },
  frame(ctx, r) { ctx.save(); ctx.strokeStyle = WH; ctx.lineWidth = PX * 3; ctx.strokeRect(r.x, r.y, r.w, r.h); ctx.strokeStyle = K; ctx.lineWidth = PX; ctx.strokeRect(r.x - PX * 2, r.y - PX * 2, r.w + PX * 4, r.h + PX * 4); ctx.restore(); },
  emblem(ctx, cx, cy, r, lt, k) {   // a sprite bobbing on the grid, sparkles around it
    const name = NAMES[(k.index + k.seed) % NAMES.length], bob = Math.round(Math.sin(lt * 5) * 3) * PX * 2;
    sprite(ctx, name, cx, cy + bob, r * 1.7);
    for (let i = 0; i < 4; i++) {
      if (Math.floor(lt * 4 + i) % 3) continue;
      const a = i / 4 * TAU + 0.6, x = cx + Math.cos(a) * r * 1.4, y = cy + Math.sin(a) * r * 1.2;
      ctx.fillStyle = GOLD; ctx.fillRect(x - PX, y - PX * 4, PX * 2, PX * 8); ctx.fillRect(x - PX * 4, y - PX, PX * 8, PX * 2);
    }
  },
  ground(ctx, t, seed, k) {
    ctx.fillStyle = SKY; ctx.fillRect(0, 0, k.W, k.H);
    for (let i = 0; i < 4; i++) {   // clouds drift from frame 0
      const w = k.W * (0.22 + 0.1 * hash(i + seed % 13)), x = ((hash(i * 3.3) * k.W * 1.4 + t * (18 + i * 6)) % (k.W * 1.4)) - w, y = k.H * (0.08 + 0.17 * i);
      ctx.fillStyle = 'rgba(252,252,252,0.55)'; ctx.fillRect(Math.round(x / PX) * PX, y, w, PX * 10); ctx.fillRect(Math.round((x + w * 0.2) / PX) * PX, y - PX * 6, w * 0.5, PX * 6);
    }
    ctx.fillStyle = '#80d010'; const hy = k.H * 0.86;   // stepped hills, grass and dirt
    for (let x = 0; x < k.W; x += PX * 8) { const h = Math.round((Math.sin(x * 0.004 + seed) * 0.5 + 0.5) * 10) * PX * 3; ctx.fillRect(x, hy - h, PX * 8, h + 4); }
    ctx.fillStyle = GRN; ctx.fillRect(0, hy, k.W, PX * 6); ctx.fillStyle = DIRT; ctx.fillRect(0, hy + PX * 6, k.W, k.H);
    ctx.fillStyle = 'rgba(0,0,0,0.22)'; for (let x = 0; x < k.W; x += PX * 16) ctx.fillRect(x + ((x / (PX * 16)) % 2) * PX * 8, hy + PX * 14, PX * 6, PX * 3);
  },
  scene(ctx, sc, lt, seed, k) {
    const R = k.R, h = hudH(k), dur = sc.end - sc.start, size = h * 0.42;
    // HUD: level, hearts, XP bar filling over the scene
    outlinedText(ctx, `LV ${k.index + 1}`, R.x, R.y, size, WH);
    for (let i = 0; i < 3; i++) sprite(ctx, 'heart', R.x + size * 4 + i * size * 1.25, R.y + size * 0.5, size * 0.9);
    const bx = R.x + size * 8, bw = R.x + R.w - bx, xp = clamp(lt / Math.max(0.5, dur - 0.6));
    ctx.fillStyle = K; ctx.fillRect(bx, R.y + size * 0.1, bw, size * 0.8); ctx.fillStyle = '#3cbcfc'; ctx.fillRect(bx + PX * 2, R.y + size * 0.1 + PX * 2, (bw - PX * 4) * xp, size * 0.8 - PX * 4);
    outlinedText(ctx, 'XP', bx - size * 1.6, R.y, size, GOLD);
    const top = R.y + h + k.base * 0.04, floor = Math.min(R.y + R.h, k.H * 0.84);   // 16:9 / 1:1: stay above the hills
    k.layout(ctx, sc, lt, L, k, { x: R.x, y: top, w: R.w, h: floor - top });
    if (lt > dur - 0.7 && Math.floor(lt * 8) % 2 === 0) outlinedText(ctx, 'LEVEL UP!', R.x + R.w / 2, R.y + R.h * 0.88, size * 1.4, GOLD, 'center');
  },
  post(ctx, t, seed, k) { k.pixelate(ctx, k, PX); },
  hook(ctx, text, t, a, k) {   // the title screen
    const R = k.R;
    ctx.fillStyle = '#000018'; ctx.fillRect(0, 0, k.W, k.H);
    for (let i = 0; i < 60; i++) { if (Math.floor(t * 10 + i) % 4 === 0) continue; ctx.fillStyle = WH; ctx.fillRect(Math.round(hash(i * 1.3) * k.W / PX) * PX, Math.round(hash(i * 2.9) * k.H / PX) * PX, PX * 2, PX * 2); }
    ctx.save(); ctx.font = L.font(k.base * 0.13);
    const ls = wrap(ctx, String(text).toUpperCase(), R.w * 0.84).slice(0, 3), lh = k.base * 0.15, y0 = R.y + R.h * 0.3;
    box(ctx, R.x, y0 - lh * 0.5, R.w, ls.length * lh + lh, '#000060');
    ls.forEach((l, i) => outlinedText(ctx, l, R.x + R.w / 2, y0 + i * lh, k.base * 0.13, GOLD, 'center'));
    ctx.restore();
    if (Math.floor(t * 6) % 2 === 0) outlinedText(ctx, 'PRESS START', R.x + R.w / 2, y0 + ls.length * lh + lh * 1.4, k.base * 0.07, WH, 'center');
    sprite(ctx, 'hero', R.x + R.w / 2, R.y + R.h * 0.15, k.base * 0.22);
  },
};
export default L;

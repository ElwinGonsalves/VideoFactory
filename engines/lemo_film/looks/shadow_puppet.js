// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: shadow_puppet. A backlit cloth screen with an oil-lamp flicker; text and shapes are cut-out silhouettes
// on rods, and a jointed puppet acts in every scene. Style idea from Lemo-Opuscar by Lemomo (LemoLab),
// https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, back, clamp, lerp, TAU, hash, vnoise, partial, poly } from '../kit.js';

const SIL = '#160b05', LIGHT = '#ffd58a', DEEP = '#7a3410';

function soft(ctx, b = 5) { ctx.shadowColor = 'rgba(20,8,2,0.7)'; ctx.shadowBlur = b; }
function rod(ctx, x, y, len) { ctx.save(); ctx.strokeStyle = 'rgba(22,11,5,0.75)'; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + len * 0.15, y + len); ctx.stroke(); ctx.restore(); }
// jointed figure: torso, head, two arms that swing on rods
function puppet(ctx, x, y, s, t, kind) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s); soft(ctx, 6); ctx.fillStyle = SIL;
  const sway = Math.sin(t * 2.2) * 0.12;
  ctx.rotate(sway * 0.3);
  if (kind % 2) {   // a bird with flapping wings
    const f = Math.sin(t * 6) * 0.6;
    ctx.beginPath(); ctx.ellipse(0, 0, 60, 26, 0, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.arc(58, -18, 18, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.moveTo(74, -20); ctx.lineTo(100, -12); ctx.lineTo(74, -10); ctx.fill();
    for (const sgn of [1, -1]) { ctx.save(); ctx.rotate(sgn * f - 0.3); ctx.beginPath(); ctx.moveTo(-10, -10); ctx.quadraticCurveTo(-40, -110, -110, -90); ctx.quadraticCurveTo(-60, -40, 20, -6); ctx.fill(); ctx.restore(); }
    ctx.beginPath(); ctx.moveTo(-55, 0); ctx.lineTo(-110, -20); ctx.lineTo(-100, 20); ctx.fill();
    ctx.restore(); rod(ctx, x, y + 26 * s, 180 * s); return;
  }
  ctx.beginPath(); ctx.moveTo(-34, 0); ctx.quadraticCurveTo(-40, 90, -50, 150); ctx.lineTo(50, 150); ctx.quadraticCurveTo(40, 90, 34, 0); ctx.closePath(); ctx.fill();   // robe
  ctx.beginPath(); ctx.arc(0, -36, 30, 0, TAU); ctx.fill();   // head
  ctx.beginPath(); ctx.moveTo(-10, -66); ctx.lineTo(0, -110); ctx.lineTo(12, -64); ctx.fill();   // hat point
  ctx.beginPath(); ctx.moveTo(26, -40); ctx.lineTo(44, -32); ctx.lineTo(26, -28); ctx.fill();   // nose
  for (const [sgn, ph] of [[1, 0], [-1, 1.7]]) {   // arms on joints
    ctx.save(); ctx.translate(sgn * 30, 12); ctx.rotate(sgn * (0.6 + Math.sin(t * 2 + ph) * 0.5));
    ctx.fillRect(-6, 0, 12, 62); ctx.translate(0, 62); ctx.rotate(sgn * (0.4 + Math.sin(t * 2.6 + ph) * 0.4)); ctx.fillRect(-5, 0, 10, 52); ctx.restore();
  }
  ctx.restore(); rod(ctx, x, y + 150 * s, 160 * s);
}

const L = {
  statStyle: 'center', flowStyle: 'zigzag',   // frame layout (kit.js), unique per look
  fonts: [],
  ink: SIL, sub: '#5a2a0e', bg: LIGHT, acc: [SIL, '#3b1a08', '#5a2a0e'], panelInk: SIL, align: 'center',
  font: (s, role) => `${role === 'body' ? 'italic 600' : 'italic 700'} ${s}px "Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif`,
  imgFilter: 'grayscale(1) contrast(4) brightness(0.9) sepia(1) saturate(2.2) hue-rotate(-12deg)',
  write(ctx, s, x, y, size, o) {   // cut-out letters held against the screen
    const p = o.p ?? 1; if (p <= 0) return;
    ctx.save(); ctx.globalAlpha *= clamp(p * 1.8); ctx.font = o.font; ctx.textAlign = o.align || 'left'; ctx.textBaseline = 'top';
    soft(ctx, size * 0.12); ctx.fillStyle = o.color; ctx.fillText(s, x + (1 - eo(p)) * size * 0.6, y); ctx.restore();
  },
  stroke(ctx, pts, p, color, w) {
    if (p <= 0) return;
    ctx.save(); soft(ctx, 4); ctx.strokeStyle = SIL; ctx.lineWidth = Math.max(5, w); ctx.lineCap = 'round'; poly(ctx, partial(pts, p)); ctx.stroke(); ctx.restore();
  },
  node(ctx, x, y, r, color, p, i) {   // shapes cut from card: star, crescent, diamond
    if (p <= 0) return;
    ctx.save(); ctx.translate(x, y); ctx.scale(back(p), back(p)); soft(ctx, 4); ctx.fillStyle = SIL; ctx.beginPath();
    const kind = (i || 0) % 3;
    if (kind === 0) for (let j = 0; j < 10; j++) { const a = -Math.PI / 2 + j / 10 * TAU, rr = j % 2 ? r * 0.6 : r * 1.5; ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); }
    else if (kind === 1) { ctx.arc(0, 0, r * 1.3, 0, TAU); ctx.fill(); ctx.globalCompositeOperation = 'destination-out'; ctx.beginPath(); ctx.arc(r * 0.6, -r * 0.3, r * 1.1, 0, TAU); }
    else { ctx.moveTo(0, -r * 1.5); ctx.lineTo(r * 1.1, 0); ctx.lineTo(0, r * 1.5); ctx.lineTo(-r * 1.1, 0); }
    ctx.fill(); ctx.restore();
  },
  panel(ctx, x, y, w, h, color, p) {   // a scalloped lace border, never a filled card
    if (p <= 0) return;
    ctx.save(); ctx.globalAlpha *= p * 0.75; ctx.fillStyle = SIL; const n = Math.max(4, Math.round(w / 34));
    for (let i = 0; i < n; i++) { ctx.beginPath(); ctx.arc(x + (i + 0.5) * w / n, y + h, w / n * 0.42, Math.PI, 0); ctx.fill(); }
    ctx.restore();
  },
  bar(ctx, x, y, w, h, color, p, i) {   // silhouette towers with cut windows
    if (p <= 0) return;
    const top = y + h * (1 - p);
    ctx.save(); soft(ctx, 5); ctx.fillStyle = SIL; ctx.beginPath(); ctx.moveTo(x, y + h); ctx.lineTo(x, top + w * 0.3); ctx.lineTo(x + w / 2, top); ctx.lineTo(x + w, top + w * 0.3); ctx.lineTo(x + w, y + h); ctx.fill();
    ctx.globalCompositeOperation = 'destination-out'; ctx.shadowBlur = 0;
    for (let yy = top + w * 0.5; yy < y + h - 30; yy += 46) ctx.fillRect(x + w * 0.35, yy, w * 0.3, 22);
    ctx.restore();
  },
  emblem(ctx, cx, cy, r, lt, k) { puppet(ctx, cx, cy - r * 0.3, r / 110, lt + k.index, k.index + (k.seed % 2)); },
  ground(ctx, t, seed, k) {
    const fl = 0.9 + 0.1 * vnoise(t * 5 + seed % 100);   // the oil lamp flickers from frame 0
    const cx = k.W / 2 + Math.sin(t * 0.8) * 20, cy = k.H * 0.42;
    const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, Math.hypot(k.W, k.H) * 0.55 * fl);
    g.addColorStop(0, '#fff1c9'); g.addColorStop(0.35, LIGHT); g.addColorStop(0.75, DEEP); g.addColorStop(1, '#1a0b04');
    ctx.fillStyle = g; ctx.fillRect(0, 0, k.W, k.H);
    ctx.save(); ctx.strokeStyle = 'rgba(120,60,20,0.07)'; ctx.lineWidth = 1;   // cloth weave
    for (let x = 0; x < k.W; x += 6) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, k.H); ctx.stroke(); }
    for (let y = 0; y < k.H; y += 6) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(k.W, y); ctx.stroke(); }
    ctx.restore();
    // grass and a far hill cut from card along the bottom of the screen
    ctx.save(); ctx.fillStyle = 'rgba(22,11,5,0.85)'; ctx.beginPath(); ctx.moveTo(0, k.H);
    for (let x = 0; x <= k.W; x += 20) ctx.lineTo(x, k.H * 0.9 - Math.sin(x * 0.004 + 1) * k.H * 0.03 - (x / 20 % 2) * 14);
    ctx.lineTo(k.W, k.H); ctx.fill(); ctx.restore();
  },
  scene(ctx, sc, lt, seed, k) {
    const K = k.kind(sc.visual || {});
    k.layout(ctx, sc, lt, L, k);
    if (K === 'stat' || K === 'list' || K === 'flow') puppet(ctx, k.R.x + k.R.w * 0.9, k.R.y + k.R.h - k.base * 0.11, k.base / 1500, lt + k.index, k.index + 1);   // a small actor in the corner
  },
  post(ctx, t, seed, k) {
    k.vignette(ctx, k, 0.75, '26,11,4', 0.35);
    ctx.save(); ctx.globalAlpha = 0.06 * vnoise(t * 7); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, k.W, k.H); ctx.restore();
  },
  hook(ctx, text, t, a, k) {   // the lamp is lit and the title board slides on, held by two rods
    const R = k.R, y = R.y + R.h * 0.3, slide = (1 - eo(seg(t, 0, 0.3))) * k.W * 0.08;
    ctx.save(); ctx.translate(-slide, 0);
    const end = k.heading(ctx, text, R.x, y, R.w, k.base * 0.15, L, 1, { align: 'center', maxLines: 3 });
    rod(ctx, R.x + R.w * 0.25, end + 10, R.h * 0.35); rod(ctx, R.x + R.w * 0.75, end + 10, R.h * 0.35);
    ctx.restore();
    puppet(ctx, R.x + R.w * 0.5, R.y + R.h * 0.14, k.base / 1000, t * 3, 1);
  },
};
export default L;

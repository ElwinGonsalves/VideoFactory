// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Film page contract for the Lemo-Opuscar renderer (Lemo-Opuscar by Lemomo (LemoLab),
// https://github.com/lemomo-ai/lemo-opuscar): window.READY, window.DUR, window.render(t), window.TEXTS(t).
// film.json (written by engines/lemo_opuscar_engine.py) holds scenes, timing, look id and seed.
import * as kit from './kit.js';

const film = await (await fetch('film.json')).json();
const look = (await import(`./looks/${film.look}.js`)).default;
const cv = document.getElementById('c');
cv.width = film.w; cv.height = film.h;
const ctx = cv.getContext('2d');

const images = {};
await Promise.all(film.scenes.map(s => s.visual && s.visual.src).filter(Boolean).map(src => new Promise(res => {
  const im = new Image();
  im.onload = () => { images[src] = im; res(); };
  im.onerror = () => res();   // a missing photo falls back to the headline layout
  im.src = src;
})));
await Promise.all((look.fonts || []).map(f => document.fonts.load(f).catch(() => [])));
await document.fonts.ready;

const R = kit.safe(film.w, film.h);
const k = { ...kit, W: film.w, H: film.h, R, base: Math.min(R.w, R.h), seed: film.seed, images, film, n: film.scenes.length, t: 0, index: 0, frame: 0 };
const at = t => { const i = film.scenes.findIndex(s => t < s.end); return i < 0 ? film.scenes.length - 1 : i; };

const bgOnly = new URLSearchParams(location.search).get('qa') === 'bg';   // QA twin: ground + post only

window.DUR = film.duration;
window.render = t => {
  const i = at(t), sc = film.scenes[i];
  Object.assign(k, { t, index: i, frame: Math.round(t * film.fps) });
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.filter = 'none'; ctx.shadowBlur = 0;
  ctx.clearRect(0, 0, k.W, k.H);
  look.ground(ctx, t, film.seed, k);
  // hook card (cover_text) over frames 0-0.42 s, gone by 0.6 s; the ground already moves from frame 0
  const a = t < 0.6 && film.cover_text ? 1 - kit.seg(t, 0.42, 0.6) : 0;
  if (bgOnly) { look.post(ctx, t, film.seed, k); return; }
  if (a < 1) { ctx.save(); ctx.globalAlpha = 1 - a; look.scene(ctx, sc, Math.max(0, t - sc.start), film.seed, k); ctx.restore(); }
  if (a > 0) { ctx.save(); ctx.globalAlpha = a; (look.hook || ((c, s, tt, aa, kk) => kit.hookCard(c, s, tt, aa, kk, look)))(ctx, film.cover_text, t, a, k); ctx.restore(); }
  look.post(ctx, t, film.seed, k);
};
window.TEXTS = t => {
  if (t < 0.5 && film.cover_text) return [film.cover_text];
  const v = film.scenes[at(t)].visual || {};
  return [kit.headingOf(v, film.scenes[at(t)]), ...kit.items(v)].filter(Boolean);
};
window.READY = true;

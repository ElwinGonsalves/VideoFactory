// SPDX-License-Identifier: MIT. Copyright (c) 2026 video-factory contributors.
// Look: ascii_crt. An amber text-mode terminal (green belongs to oscilloscope_math): every visual becomes typed monospace lines (bars of blocks, trees,
// ASCII photos, a spinning ASCII torus), with scanlines and a boot sequence as the hook.
// Style idea from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar (our own code).
import { seg, eo, clamp, TAU, hash, vnoise, tile, counter } from '../kit.js';

const G = '#ffb000', DIM = '#8a5c10', AMB = '#fff1c4', BG = '#0a0602';
const RAMP = ' .:-=+*#%@';
const font = s => `700 ${s}px Consolas, "Lucida Console", "Courier New", monospace`;

// landscape: the cell is sized by height so every line fits
function cell(ctx, k) { const fs = Math.round(Math.min(k.R.w, k.R.h * 0.95) / 22); ctx.font = font(fs); return { fs, cw: ctx.measureText('M').width, lh: Math.round(fs * 1.3) }; }
function wrapCols(s, n) {
  const out = []; let cur = '';
  for (const w of String(s).split(/\s+/).filter(Boolean)) { if ((cur + ' ' + w).trim().length > n && cur) { out.push(cur); cur = w; } else cur = (cur + ' ' + w).trim(); }
  if (cur) out.push(cur.slice(0, n)); return out;
}
function donut(cols, rows, A, B) {   // the classic spinning torus in characters
  const out = [...Array(rows)].map(() => Array(cols).fill(' ')), z = [...Array(rows)].map(() => Array(cols).fill(0));
  for (let j = 0; j < TAU; j += 0.07) for (let i = 0; i < TAU; i += 0.02) {
    const c = Math.sin(i), d = Math.cos(j), e = Math.sin(A), f = Math.sin(j), g = Math.cos(A), h = d + 2, D = 1 / (c * h * e + f * g + 5);
    const l = Math.cos(i), m = Math.cos(B), n = Math.sin(B), t = c * h * g - f * e;
    const x = Math.floor(cols / 2 + cols * 0.4 * D * (l * h * m - t * n)), y = Math.floor(rows / 2 + rows * 0.7 * D * (l * h * n + t * m));
    const N = Math.floor(8 * ((f * e - c * d * g) * m - c * d * e - f * g - l * d * n));
    if (y >= 0 && y < rows && x >= 0 && x < cols && D > z[y][x]) { z[y][x] = D; out[y][x] = '.,-~:;=!*#$@'[Math.max(0, N)]; }
  }
  return out.map(r => r.join(''));
}
function asciiImage(img, cols, rows, cw, lh, p, seed) {   // photo sampled into the character ramp, slow zoom
  const w = Math.max(2, Math.round(cols * cw / 4)), h = Math.max(2, Math.round(rows * lh / 4));
  const c = tile('ascii' + w + 'x' + h, w, h, () => {}), g = c.getContext('2d', { willReadFrequently: true });
  const s = Math.max(w / img.width, h / img.height) * (1.05 + 0.12 * p), dw = img.width * s, dh = img.height * s;
  g.fillStyle = '#000'; g.fillRect(0, 0, w, h); g.drawImage(img, (w - dw) / 2 + Math.cos(seed) * (dw - w) * (p - 0.5) * 0.4, (h - dh) / 2, dw, dh);
  const d = g.getImageData(0, 0, w, h).data, out = [];
  for (let r = 0; r < rows; r++) { let line = ''; for (let q = 0; q < cols; q++) {
    const x = Math.floor((q + 0.5) / cols * w), y = Math.floor((r + 0.5) / rows * h), i = (y * w + x) * 4;
    line += RAMP[Math.min(9, Math.floor((0.3 * d[i] + 0.59 * d[i + 1] + 0.11 * d[i + 2]) / 256 * 10))];
  } out.push(line); }
  return out;
}
// lines: [{s, size (in cells), color}], typed in order at `cps` characters per second
function type(ctx, lines, x, y, lt, cps, k, C) {
  let left = Math.max(0, (lt - 0.05) * cps), yy = y, cur = null;
  for (const ln of lines) {
    const fs = C.fs * (ln.size || 1), n = ln.instant ? ln.s.length : Math.min(ln.s.length, Math.floor(left));
    if (!ln.instant) left -= ln.s.length;
    if (n > 0 || ln.instant) {
      ctx.save(); ctx.font = font(fs); ctx.fillStyle = ln.color || G; ctx.shadowColor = ln.color || G; ctx.shadowBlur = fs * 0.4; ctx.textBaseline = 'top';
      ctx.fillText(ln.s.slice(0, n), x, yy); ctx.restore();
      cur = [x + C.cw * (ln.size || 1) * n, yy, fs];
    }
    yy += C.lh * (ln.size || 1);
    if (left <= 0 && !ln.instant) break;
  }
  if (cur && Math.floor(k.t * 2.5) % 2 === 0) { ctx.save(); ctx.fillStyle = G; ctx.fillRect(cur[0] + 2, cur[1] + cur[2] * 0.1, C.cw * 0.8 * cur[2] / C.fs, cur[2] * 0.95); ctx.restore(); }
  return yy;
}

const L = {
  fonts: [],
  ground(ctx, t, seed, k) {
    ctx.fillStyle = BG; ctx.fillRect(0, 0, k.W, k.H);
    const g = ctx.createRadialGradient(k.W / 2, k.H * 0.45, 0, k.W / 2, k.H * 0.45, k.H * 0.6);
    g.addColorStop(0, 'rgba(130,80,20,0.18)'); g.addColorStop(1, 'rgba(0,0,0,0)'); ctx.fillStyle = g; ctx.fillRect(0, 0, k.W, k.H);
    const band = ((t * 0.35) % 1.2 - 0.1) * k.H;   // rolling refresh band from frame 0
    const b = ctx.createLinearGradient(0, band - 120, 0, band + 120);
    b.addColorStop(0, 'rgba(255,190,90,0)'); b.addColorStop(0.5, 'rgba(255,190,90,0.06)'); b.addColorStop(1, 'rgba(255,190,90,0)');
    ctx.fillStyle = b; ctx.fillRect(0, band - 120, k.W, 240);
  },
  scene(ctx, sc, lt, seed, k) {
    const v = sc.visual || {}, K = k.kind(v), C = cell(ctx, k), R = k.R, cols = Math.floor(R.w / C.cw), dur = sc.end - sc.start;
    const its = k.items(v), lines = [], head = K === 'stat' && !v.heading ? '' : k.headingOf(v, sc);
    lines.push({ s: `C:\\FILM> scene ${String(k.index + 1).padStart(2, '0')}/${String(k.n).padStart(2, '0')}`, color: DIM, instant: true });
    const big = K === 'headline' ? 1.8 : 1.45;
    wrapCols(head, Math.floor(cols / big)).slice(0, 3).forEach(s => lines.push({ s, size: big }));
    lines.push({ s: '', instant: true });
    let art = null;
    if (K === 'stat') {
      const sz = Math.min(5, Math.floor(cols / Math.max(3, String(v.value).length)));
      lines.push({ s: counter(v.value, eo(seg(lt, 0.3, Math.min(1.6, dur * 0.5)))), size: sz, color: AMB, instant: lt > 0.3 });
      wrapCols(v.label || '', cols).slice(0, 3).forEach(s => lines.push({ s }));
      const n = cols - 2, f = Math.round(n * eo(seg(lt, 0.5, dur * 0.7)));
      lines.push({ s: '[' + '█'.repeat(f) + '░'.repeat(n - f) + ']', instant: lt > 0.5, color: DIM });
    } else if (K === 'chart') {
      const d = (v.data || []).slice(0, 6), max = Math.max(...d.map(x => Math.abs(+x.value || 0)), 1e-9), bars = cols - 18;
      d.forEach((x, i) => { const p = eo(seg(lt, 0.4 + i * 0.3, 1.2 + i * 0.3)), n = Math.round(bars * Math.abs(+x.value || 0) / max * p);
        lines.push({ s: String(x.label ?? '').slice(0, 9).padEnd(10) + '█'.repeat(n) + ' ' + x.value, instant: p > 0, color: i % 2 ? G : AMB }); lines.push({ s: '', instant: true }); });
    } else if (K === 'flow') {
      its.forEach((s, i) => { wrapCols(s, cols - 5).slice(0, 2).forEach((w, j) => lines.push({ s: (j ? '     ' : `[${String(i + 1).padStart(2, '0')}] `) + w })); if (i < its.length - 1) lines.push({ s: '  │', color: DIM }, { s: '  ▼', color: DIM }); });
    } else if (K === 'hub') {
      lines.push({ s: '┌─ ' + (v.heading || '').slice(0, cols - 4), color: AMB });
      its.forEach((s, i) => lines.push({ s: (i === its.length - 1 ? '└── ' : '├── ') + s.slice(0, cols - 5) }, ...(i < its.length - 1 ? [{ s: '│', color: DIM }] : [])));
    } else if (K === 'list') {
      its.forEach(s => { wrapCols(s, cols - 3).slice(0, 2).forEach((w, j) => lines.push({ s: (j ? '   ' : ' * ') + w })); lines.push({ s: '', instant: true }); });
    } else if (K === 'image') {
      art = 'image';
    } else {
      const sub = k.subOf(v); if (sub) wrapCols(sub, cols).slice(0, 3).forEach(s => lines.push({ s, color: DIM }));
      art = 'donut';
    }
    ctx.save(); ctx.globalAlpha *= 1 - seg(lt, dur - 0.15, dur);
    const cps = Math.max(60, lines.reduce((a, l) => a + (l.instant ? 0 : l.s.length), 0) / Math.max(0.6, dur * 0.55));
    const tall = lines.reduce((a, l) => a + C.lh * (l.size || 1), 0);   // text-only screens sit a third of the way down
    const y = type(ctx, lines, R.x, art ? R.y : R.y + Math.max(0, (R.h - tall) * 0.3), lt, cps, k, C);
    const rows = Math.floor((R.y + R.h - y) / C.lh) - 1;
    let rowsArt = [];
    if (art === 'donut' && rows > 4) rowsArt = donut(cols, Math.min(rows, Math.round(cols * 0.55)), lt * 1.1 + k.index, lt * 0.6 + seed % 7);
    if (art === 'image' && rows > 4 && k.images[v.src]) rowsArt = asciiImage(k.images[v.src], cols, Math.min(rows, Math.round(cols * 0.9)), C.cw, C.lh, lt / dur, k.seed + k.index);
    if (rowsArt.length) {
      const shown = Math.floor(rowsArt.length * eo(seg(lt, 0.2, 0.9)));
      ctx.save(); ctx.font = font(C.fs); ctx.fillStyle = G; ctx.shadowColor = G; ctx.shadowBlur = C.fs * 0.3; ctx.textBaseline = 'top';
      rowsArt.slice(0, shown).forEach((s, i) => ctx.fillText(s, R.x, y + i * C.lh));
      ctx.restore();
      if (art === 'image' && v.credit) { ctx.save(); ctx.font = font(C.fs * 0.7); ctx.fillStyle = DIM; ctx.textBaseline = 'top'; ctx.fillText(String(v.credit).slice(0, cols), R.x, y + rowsArt.length * C.lh + 6); ctx.restore(); }
    }
    ctx.restore();
  },
  post(ctx, t, seed, k) {
    ctx.save(); ctx.fillStyle = 'rgba(0,0,0,0.32)'; for (let y = 0; y < k.H; y += 4) ctx.fillRect(0, y, k.W, 2); ctx.restore();   // scanlines
    if (hash(k.frame * 3.1) > 0.92) { const y = hash(k.frame) * k.H; ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = 'rgba(255,180,70,0.08)'; ctx.fillRect(0, y, k.W, 30); ctx.restore(); }
    k.vignette(ctx, k, 0.9, '0,0,0', 0.42);
  },
  hook(ctx, text, t, a, k) {   // the boot sequence types the hook
    const C = cell(ctx, k), R = k.R, cols = Math.floor(R.w / C.cw);
    const lines = [
      { s: 'VF-BIOS 2.6  MEMORY 640K OK', color: DIM, instant: true },
      { s: 'LOADING FILM ........ OK', color: DIM, instant: true },
      { s: '', instant: true },
      ...wrapCols(String(text).toUpperCase(), Math.floor(cols / 2)).slice(0, 3).map(s => ({ s, size: 2 })),
    ];
    ctx.fillStyle = BG; ctx.globalAlpha *= 1; ctx.fillRect(0, 0, k.W, k.H);
    const chars = lines.reduce((n, l) => n + (l.instant ? 0 : l.s.length), 0);
    type(ctx, lines, R.x, R.y + R.h * 0.25, 0.1 + t, Math.max(90, chars / 0.3), k, C);   // fully typed by ~0.25 s
  },
};
export default L;

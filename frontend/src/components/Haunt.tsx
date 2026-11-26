import {AnimatePresence, motion} from 'framer-motion';
import {useEffect, useId, useMemo, useRef, useState} from 'react';
import {Ghost as GhostIcon, Mic, WandSparkles} from 'lucide-react';
import {useLocalFlag, useMedia, useReducedMotion, useRoute} from '../lib/hooks';
import {useStudio} from '../lib/studio';
import {flashAllowed, matchesSpell, rank, SCARE, scareAllowed, SPELLS} from '../lib/haunt-rules';
import {Button, Field, Input} from './ui';

/*
 * The haunting: authored moments, not wallpaper (DESIGN.md, "The Haunt Rule").
 *   - Bat burst: once, when the setup guide is finished (haunt('bats')).
 *   - It's alive!: a lightning strike when a render finishes (haunt('alive')).
 *   - Click zaps: forked sparks burst from primary buttons; other buttons get a volt ring.
 *   - Scroll ghosts: the first scroll on each page, then now and then (random chance, cooldown, minimum
 *     scroll), a ghost drifts along a random diagonal, sometimes with company; they fade when scrolling
 *     stops. Short pages use the wheel or a swipe. Frequency: Apothecary > System.
 *   - Page bolt: a lightning strike into the page when you switch sections.
 *   - Candle light follows the pointer across the lab floor; fog drifts along the bottom.
 *   - Jump scares: rare (see SCARE in haunt-rules.ts), under 1 s, silent, never while typing; own off switch.
 * Everything is pointer-events:none, aria-hidden, off under prefers-reduced-motion (except the
 * "It's alive!" words, which fade without movement), and off when Settings > System > Haunted effects is off.
 */

type Moment = 'bats' | 'alive' | 'scare' | 'scare-now';
export const haunt = (m: Moment) => window.dispatchEvent(new CustomEvent('vf:haunt', {detail: m}));

/** Effects are on unless the user chose a calm lab. */
export function useHaunted() {
  const [calm, setCalm] = useLocalFlag('vf-calm');
  const [noScares, setNoScares] = useLocalFlag('vf-no-scares');
  const reduce = useReducedMotion();
  return {on: !calm, setOn: (v: boolean) => setCalm(!v), motion: !calm && !reduce, reduce, scares: !calm && !reduce && !noScares, setScares: (v: boolean) => setNoScares(!v)};
}

const rand = (a: number, b: number) => a + Math.random() * (b - a);

// one gate shared by every full-screen flash, so effects can't stack past 3 flashes a second
let lastFlash = -Infinity;
export const flash = () => {
  const n = performance.now();
  if (!flashAllowed(n, lastFlash)) return false;
  lastFlash = n;
  return true;
};

// ------------------------------------------------------------------ shapes
export function BatShape({className}: {className?: string}) {
  // one silhouette, two wings that flap from the shoulders (see .bat-wing in index.css)
  return (
    <svg viewBox="0 0 64 32" className={className} aria-hidden>
      <g className="bat-wing bat-wing-l">
        <path d="M30 13 C26 7 19 4.5 11 6 C13 8 13.6 10 13 12.4 C10.6 11.4 7.4 11.6 4.6 13.4 C2.8 12.2 1.4 12 0 12.4 C4.4 15.6 7.2 19.6 8.4 24 C10.2 21.8 12.8 21 15.4 21.8 C16 19.4 18 18 20.4 18.4 C22 20.2 23.6 22.6 25.2 25.6 C26.6 21.8 28.4 17.8 30 15 Z" />
      </g>
      <g className="bat-wing bat-wing-r">
        <path d="M34 13 C38 7 45 4.5 53 6 C51 8 50.4 10 51 12.4 C53.4 11.4 56.6 11.6 59.4 13.4 C61.2 12.2 62.6 12 64 12.4 C59.6 15.6 56.8 19.6 55.6 24 C53.8 21.8 51.2 21 48.6 21.8 C48 19.4 46 18 43.6 18.4 C42 20.2 40.4 22.6 38.8 25.6 C37.4 21.8 35.6 17.8 34 15 Z" />
      </g>
      <path d="M32 8.5 L29.6 5.2 L30.2 9.4 C28.6 10.6 28 12.6 28.4 14.8 C28.8 18.6 30.2 21.6 32 23.4 C33.8 21.6 35.2 18.6 35.6 14.8 C36 12.6 35.4 10.6 33.8 9.4 L34.4 5.2 Z" />
    </svg>
  );
}

/** 0: classic sheet, 1: round with a wavy hem, 2: arms raised. */
export type GhostKind = 0 | 1 | 2;
const GHOST_BODY: Record<GhostKind, string> = {
  0: 'M20 2C9.5 2 4 10 4 19.5V44l5.3-4.2 5.4 4.2 5.3-4.2 5.3 4.2 5.4-4.2L36 44V19.5C36 10 30.5 2 20 2Z',
  1: 'M20 3C10 3 5 11 5 21V42c2.5 3 5 3 7.5 0s5-3 7.5 0 5 3 7.5 0 5-3 7.5 0V21C35 11 30 3 20 3Z',
  2: 'M20 2C11 2 7 9 7 18v6l-5 6 5-1v15l4.3-3 4.3 3 4.4-3 4.3 3 4.4-3 4.3 3V29l5 1-5-6v-6C33 9 29 2 20 2Z',
};
export function GhostShape({className, look = 0, kind = 0}: {className?: string; look?: number; kind?: GhostKind}) {
  return (
    <svg viewBox="0 0 40 48" className={className} aria-hidden>
      <path className="ghost-body" d={GHOST_BODY[kind]} />
      <g style={{transform: `translateY(${look}px)`, transition: 'transform 200ms'}}>
        {kind === 2 ? (
          <>
            <ellipse cx="15" cy="18" rx="2.2" ry="3.2" transform="rotate(-15 15 18)" className="ghost-eye" />
            <ellipse cx="25" cy="18" rx="2.2" ry="3.2" transform="rotate(15 25 18)" className="ghost-eye" />
            <path d="M15.5 27q4.5 3.5 9 0" fill="none" stroke="#0a0f0c" strokeWidth="1.8" strokeLinecap="round" />
          </>
        ) : (
          <>
            <ellipse cx="14.5" cy="19" rx={kind === 1 ? 2.2 : 2.6} ry={kind === 1 ? 2.2 : 3.6} className="ghost-eye" />
            <ellipse cx="25.5" cy="19" rx={kind === 1 ? 2.2 : 2.6} ry={kind === 1 ? 2.2 : 3.6} className="ghost-eye" />
            <ellipse cx="20" cy={kind === 1 ? 27.5 : 28.5} rx={kind === 1 ? 3.2 : 2.4} ry={kind === 1 ? 3.8 : 3} className="ghost-eye" />
          </>
        )}
      </g>
    </svg>
  );
}

// ------------------------------------------------------------------ bat burst (end of the setup guide)
type Bat = {id: number; x: number; y: number; r: number; s: number; d: number; delay: number};
function BatBurst() {
  const {motion: allowed} = useHaunted();
  const [bats, setBats] = useState<Bat[] | null>(null);
  const [moon, setMoon] = useState(false);
  useEffect(() => {
    const on = (e: Event) => {
      if ((e as CustomEvent<Moment>).detail !== 'bats' || !allowed) return;
      setMoon(flash());
      const far = Math.hypot(window.innerWidth, window.innerHeight) * 0.62;
      const n = window.innerWidth < 640 ? 16 : 28;
      setBats(
        Array.from({length: n}, (_, i) => {
          const a = (i / n) * Math.PI * 2 + rand(-0.25, 0.25);
          const dist = far * rand(0.6, 1.1);
          return {id: i, x: Math.cos(a) * dist, y: Math.sin(a) * dist * 0.8 - rand(40, 140), r: rand(-25, 25), s: rand(0.7, 1.5), d: rand(2, 2.9), delay: rand(0, 0.35)};
        }),
      );
      window.setTimeout(() => setBats(null), 3500);
    };
    window.addEventListener('vf:haunt', on);
    return () => window.removeEventListener('vf:haunt', on);
  }, [allowed]);
  return (
    <AnimatePresence>
      {bats ? (
        <motion.div key="bats" className="pointer-events-none fixed inset-0 z-[80] overflow-hidden" aria-hidden initial={{opacity: 1}} exit={{opacity: 0, transition: {duration: 0.3}}}>
          <motion.div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,transparent_0,rgb(5_8_6/0.55)_70%)]" initial={{opacity: 0}} animate={{opacity: [0, 1, 1, 0]}} transition={{duration: 3.2, times: [0, 0.1, 0.75, 1]}} />
          {/* the moon the bats burst out of */}
          {moon ? <motion.div
            className="absolute top-1/2 left-1/2 size-56 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[radial-gradient(circle_at_40%_38%,#fff7e0_0,#ffd88a_45%,#ffa64d_70%,transparent_72%)] shadow-[0_0_120px_40px_rgb(255_216_138/0.25)]"
            initial={{scale: 0.2, opacity: 0}}
            animate={{scale: [0.2, 1.05, 1, 1.6], opacity: [0, 1, 0.95, 0]}}
            transition={{duration: 3, times: [0, 0.12, 0.6, 1], ease: [0.16, 1, 0.3, 1]}}
          /> : null}
          {bats.map((b) => (
            <motion.div
              key={b.id}
              className="absolute top-1/2 left-1/2 -mt-4 -ml-8"
              initial={{x: 0, y: 0, scale: 0.15, opacity: 0, rotate: 0}}
              animate={{x: b.x, y: b.y, scale: [0.15, b.s, b.s * 1.15], opacity: [0, 1, 1, 0], rotate: b.r}}
              transition={{duration: b.d, delay: 0.25 + b.delay, ease: [0.45, 0.05, 0.55, 0.95], times: [0, 0.08, 0.85, 1]}}
            >
              <BatShape className="bat h-8 w-16" />
            </motion.div>
          ))}
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

// ------------------------------------------------------------------ bat flights (ambient, across the top third)
type Flight = {t: number; ltr: boolean; bats: {id: number; y: number; wob: number; delay: number; d: number; s: number}[]};
function BatFlight() {
  const {motion: allowed} = useHaunted();
  const [flight, setFlight] = useState<Flight | null>(null);
  useEffect(() => {
    if (!allowed) return;
    let t = 0;
    let end = 0;
    const tick = () => {
      if (!document.hidden) {
        const n = 3 + Math.floor(Math.random() * 3);
        const top = rand(0.06, 0.26) * window.innerHeight;
        const f: Flight = {
          t: Date.now(),
          ltr: Math.random() > 0.5,
          bats: Array.from({length: n}, (_, i) => ({id: i, y: top + rand(-30, 30), wob: rand(10, 24), delay: i * rand(0.15, 0.4), d: rand(4, 6), s: rand(0.7, 1.1)})),
        };
        setFlight(f);
        window.clearTimeout(end);
        end = window.setTimeout(() => setFlight(null), 7500);
      }
      t = window.setTimeout(tick, rand(50_000, 90_000));
    };
    t = window.setTimeout(tick, 15_000);
    return () => {
      window.clearTimeout(t);
      window.clearTimeout(end);
      setFlight(null);
    };
  }, [allowed]);
  if (!allowed || !flight) return null;
  const w = window.innerWidth;
  return (
    <div key={flight.t} className="pointer-events-none fixed inset-0 z-[65] overflow-hidden" aria-hidden>
      {flight.bats.map((b) => (
        <motion.div
          key={b.id}
          className="absolute top-0 left-0"
          initial={{x: flight.ltr ? -80 : w + 20, y: b.y, scale: b.s}}
          animate={{x: flight.ltr ? w + 20 : -80, y: [b.y, b.y - b.wob, b.y + b.wob, b.y - b.wob / 2, b.y]}}
          transition={{duration: b.d, delay: b.delay, ease: 'linear', y: {duration: b.d, delay: b.delay, ease: 'easeInOut'}}}
        >
          <BatShape className="bat h-5 w-10" />
        </motion.div>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ "It's alive!" (a render finished)
function ItsAlive() {
  const {on, motion: allowed} = useHaunted();
  const [shot, setShot] = useState<{t: number; lit: boolean} | null>(null);
  useEffect(() => {
    const fire = (e: Event) => {
      if ((e as CustomEvent<Moment>).detail === 'alive' && on) setShot({t: Date.now(), lit: allowed && flash()});
    };
    window.addEventListener('vf:haunt', fire);
    return () => window.removeEventListener('vf:haunt', fire);
  }, [on, allowed]);
  useEffect(() => {
    if (!shot) return;
    const t = window.setTimeout(() => setShot(null), 1900);
    return () => window.clearTimeout(t);
  }, [shot]);
  return (
    <AnimatePresence>
      {shot ? (
        <motion.div key={shot.t} className="pointer-events-none fixed inset-0 z-[80] grid place-items-center overflow-hidden" aria-hidden exit={{opacity: 0, transition: {duration: 0.25}}}>
          {allowed ? (
            <>
              {/* one soft flash (never strobing) over the whole screen, strongest at the top where the bolt starts */}
              {shot.lit ? <motion.div className="absolute inset-0 bg-[linear-gradient(to_bottom,rgb(194_173_255/0.32),rgb(142_240_166/0.12)_50%,rgb(194_173_255/0.08))]" initial={{opacity: 0}} animate={{opacity: [0, 1, 0]}} transition={{duration: 0.6, times: [0, 0.12, 1]}} /> : null}
              <svg viewBox="0 0 400 300" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
                <motion.polyline points="250,0 214,56 238,62 188,124 214,130 170,196 194,202 150,262 168,268 140,300" fill="none" stroke="#e9ffe9" strokeWidth="3" strokeLinejoin="round" initial={{pathLength: 0, opacity: 1}} animate={{pathLength: 1, opacity: [1, 1, 0]}} transition={{duration: 0.7, times: [0, 0.4, 1]}} style={{filter: 'drop-shadow(0 0 6px #8ef0a6) drop-shadow(0 0 18px #c2adff)'}} />
              </svg>
            </>
          ) : null}
          <motion.p
            className="font-display text-[clamp(3rem,11vw,8rem)] leading-none text-volt [text-shadow:0_0_24px_rgb(142_240_166/0.7),0_0_60px_rgb(142_240_166/0.35)]"
            initial={allowed ? {opacity: 0, scale: 0.85, rotate: -3} : {opacity: 0}}
            animate={allowed ? {opacity: [0, 1, 1, 0], scale: [0.85, 1.04, 1, 1.02], rotate: -3} : {opacity: [0, 1, 1, 0]}}
            transition={{duration: 1.7, times: [0, 0.14, 0.75, 1], ease: [0.16, 1, 0.3, 1]}}
          >
            It&rsquo;s alive!
          </motion.p>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

// ------------------------------------------------------------------ galvanic zap on clicks
// Primary buttons throw a small burst of forked sparks (the lab's current); others get a quick volt ring.
type Zap = {id: number; x: number; y: number; big: boolean; seed: number};
const BOLT = (len: number, seed: number) => {
  // a jagged 4-segment bolt pointing right, from (0,0) to (len,0)
  const j = (k: number) => ((Math.sin(seed * 12.9898 + k * 78.233) * 43758.5453) % 1) * 7;
  return `M0 0 L${len * 0.3} ${j(1)} L${len * 0.5} ${-j(2)} L${len * 0.75} ${j(3)} L${len} 0`;
};
function ClickZaps() {
  const {motion: allowed} = useHaunted();
  const [zaps, setZaps] = useState<Zap[]>([]);
  const seq = useRef(0);
  useEffect(() => {
    if (!allowed) return;
    const on = (e: MouseEvent) => {
      const el = (e.target as Element | null)?.closest<HTMLElement>('[data-variant]');
      if (!el || el.closest('[data-no-fx]') || (el as HTMLButtonElement).disabled) return;
      const r = el.getBoundingClientRect();
      const keyboard = e.detail === 0; // Enter / Space: start from the button's centre
      const id = ++seq.current;
      const z = {id, x: keyboard ? r.left + r.width / 2 : e.clientX, y: keyboard ? r.top + r.height / 2 : e.clientY, big: el.dataset.variant === 'primary', seed: Math.random() * 100};
      setZaps((s) => [...s.slice(-5), z]);
      window.setTimeout(() => setZaps((s) => s.filter((p) => p.id !== id)), 520);
    };
    document.addEventListener('click', on, true);
    return () => document.removeEventListener('click', on, true);
  }, [allowed]);
  if (!allowed) return null;
  return (
    <div className="pointer-events-none fixed inset-0 z-[90]" aria-hidden>
      {zaps.map((z) => (
        <div key={z.id} className="absolute" style={{left: z.x, top: z.y}}>
          <motion.span
            className="absolute -mt-6 -ml-6 size-12 rounded-full border-2 border-volt/80 shadow-[0_0_14px_rgb(142_240_166/0.55)]"
            initial={{scale: 0.15, opacity: 0.95}}
            animate={{scale: z.big ? 1.5 : 1.1, opacity: 0}}
            transition={{duration: 0.42, ease: 'easeOut'}}
          />
          {z.big
            ? Array.from({length: 6}, (_, i) => {
                const a = (i / 6) * 360 + z.seed;
                return (
                  <motion.svg
                    key={i}
                    width="44" height="16" viewBox="-2 -8 48 16"
                    className="absolute -mt-2 overflow-visible"
                    style={{rotate: a, transformOrigin: '0 50%'}}
                    initial={{opacity: 0, scaleX: 0.2}}
                    animate={{opacity: [0, 1, 1, 0], scaleX: [0.2, 1, 1, 1.15]}}
                    transition={{duration: 0.42, times: [0, 0.2, 0.6, 1], ease: 'easeOut'}}
                  >
                    <path d={BOLT(40, z.seed + i)} fill="none" stroke="#e9ffe9" strokeWidth="1.6" strokeLinejoin="round" style={{filter: 'drop-shadow(0 0 3px #8ef0a6) drop-shadow(0 0 6px #8ef0a6)'}} />
                  </motion.svg>
                );
              })
            : null}
        </div>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ the ghosts of scrolling (and how to banish them)
// While you scroll: a lead ghost drifts diagonally from the top-left toward the bottom-right as you go
// down the page, and two companions circle somewhere on screen. They vanish once scrolling stops.
// The header's Exorcise button starts an exorcism in the mode picked in Settings: the wand (default)
// turns the cursor into a wand and you click each ghost, or the spell card, where you speak or type
// the incantation to banish them all at once. Only one of the two is active.

const WAND_EVENT = 'vf:wand';
const setWand = (on: boolean) => window.dispatchEvent(new CustomEvent(WAND_EVENT, {detail: on}));
function useWand() {
  const [on, setOn] = useState(false);
  const [spellMode] = useSpellMode();
  useEffect(() => {
    const f = (e: Event) => setOn(Boolean((e as CustomEvent<boolean>).detail));
    window.addEventListener(WAND_EVENT, f);
    return () => window.removeEventListener(WAND_EVENT, f);
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle('wand-mode', on && !spellMode); // the wand cursor, wand mode only
    if (!on) return;
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setWand(false);
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [on, spellMode]);
  return on;
}

/** Header control: start the exorcism, or summon the ghosts back. */
export function ExorciseButton() {
  const {motion: allowed} = useHaunted();
  const [exorcised, setExorcised] = useLocalFlag('vf-exorcised');
  const wand = useWand();
  const [spellMode] = useSpellMode();
  if (!allowed) return null;
  const label = exorcised ? 'Summon the ghosts back' : wand ? (spellMode ? 'Stop the exorcism' : 'Put the wand away') : 'Exorcise the ghosts';
  return (
    <button
      type="button"
      onClick={() => (exorcised ? setExorcised(false) : setWand(!wand))}
      aria-label={label}
      aria-pressed={wand}
      title={label}
      className={cx(
        'grid size-10 shrink-0 place-items-center rounded-full border transition-[background-color,border-color,color,box-shadow] duration-200',
        wand ? 'border-ghost bg-ghost-deep text-ghost shadow-[0_0_18px_-4px_rgb(194_173_255/0.8)]' : 'border-lab-600 bg-lab-900 text-moss hover:border-ghost hover:text-ghost',
      )}
    >
      {exorcised ? <GhostIcon aria-hidden className="size-[18px]" /> : <WandSparkles aria-hidden className="size-[18px]" />}
    </button>
  );
}

export type GhostFreq = 'rare' | 'sometimes' | 'always' | 'off';
const FREQ_KEY = 'vf-ghost-freq';
/** How often scroll ghosts may appear. Rare by default: a visit, not a swarm. */
const FREQ: Record<GhostFreq, {chance: number; cooldown: [number, number]; minScroll: number}> = {
  rare: {chance: 0.3, cooldown: [45_000, 90_000], minScroll: 700},
  sometimes: {chance: 0.6, cooldown: [15_000, 35_000], minScroll: 450},
  always: {chance: 1, cooldown: [0, 0], minScroll: 120},
  off: {chance: 0, cooldown: [0, 0], minScroll: Infinity},
};
/** How long between hovering ghosts when nobody is scrolling (ms range). */
const HOVER: Record<GhostFreq, [number, number] | null> = {rare: [90_000, 150_000], sometimes: [40_000, 70_000], always: [20_000, 35_000], off: null};
export function useGhostFreq(): [GhostFreq, (v: GhostFreq) => void] {
  const read = () => {
    const v = (typeof localStorage !== 'undefined' && localStorage.getItem(FREQ_KEY)) || 'rare';
    return (v in FREQ ? v : 'rare') as GhostFreq;
  };
  const [v, setV] = useState<GhostFreq>(read);
  useEffect(() => {
    const on = () => setV(read());
    window.addEventListener('vf-ghost-freq', on);
    return () => window.removeEventListener('vf-ghost-freq', on);
  }, []);
  return [v, (next: GhostFreq) => {
    localStorage.setItem(FREQ_KEY, next);
    window.dispatchEvent(new Event('vf-ghost-freq'));
  }];
}

/** A haunting: picked fresh each time ghosts appear, so no two visits look alike. */
type Path4 = 'tl-br' | 'tr-bl' | 'bl-tr' | 'br-tl';
type Look = {kind: GhostKind; tint: string};
const TINTS = ['', 'ghost-lav', 'ghost-moss'];
const newLook = (): Look => ({kind: Math.floor(Math.random() * 3) as GhostKind, tint: TINTS[Math.floor(Math.random() * TINTS.length)]});
type Haunting = {path: Path4; count: number; size: number; opacity: number; sway: number; look: Look};
const newHaunting = (exorcism = false): Haunting => {
  const r = Math.random();
  return {
    path: (['tl-br', 'tr-bl', 'bl-tr', 'br-tl'] as const)[Math.floor(Math.random() * 4)],
    // a visit is often a lone ghost, sometimes a small crowd; an exorcism gathers 4 to 7
    count: exorcism ? 4 + Math.floor(Math.random() * 4) : r < 0.35 ? 1 : r < 0.65 ? 2 : r < 0.85 ? 3 : r < 0.95 ? 4 : 5,
    size: rand(0.75, 1.1),
    opacity: rand(0.5, 0.78),
    sway: rand(6, 16) * (Math.random() > 0.5 ? 1 : -1),
    look: newLook(),
  };
};

// a companion ghost: its own look, size, path (a loop or a wander) and timing
// fx: centre across the page (0 left, 1 right); fy: between the header and the ghost floor (0 top, 1 bottom)
type Orbit = {fx: number; fy: number; rx: number; ry: number; wander: boolean; pts: [number, number][]; dur: number; delay: number; size: number; look: Look};
const newOrbits = (n: number): Orbit[] =>
  Array.from({length: n}, (_, i) => {
    const rx = rand(40, 140);
    const ry = rand(30, 110);
    const wander = Math.random() < 0.45;
    const dir = Math.random() > 0.5 ? 1 : -1;
    const phase = rand(0, Math.PI * 2);
    // loop: 13 points round an ellipse; wander: 5 random points it drifts between and back
    const pts: [number, number][] = wander
      ? Array.from({length: 5}, () => [rand(-1, 1), rand(-1, 1)])
      : Array.from({length: 13}, (_, k) => {
          const a = phase + (dir * k * Math.PI * 2) / 12;
          return [Math.cos(a), Math.sin(a)];
        });
    return {
      fx: Math.min(1, Math.max(0, (i + rand(0.15, 0.85)) / n)), // spread across the page, one band each
      fy: rand(0.05, 0.95),
      rx,
      ry,
      wander,
      pts,
      dur: rand(5, 11),
      delay: rand(0, 0.9),
      size: rand(0.65, 1.3),
      look: newLook(),
    };
  });

// lifetime count of banished ghosts
const BANISHED_KEY = 'vf-banished';
const banishedCount = () => parseInt(localStorage.getItem(BANISHED_KEY) ?? '0', 10) || 0;
const addBanished = (n: number) => localStorage.setItem(BANISHED_KEY, String(banishedCount() + n));

// Web Speech recognition (Chromium, Safari); TS's lib.dom has no types for it
type Rec = {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: ((e: {results: ArrayLike<ArrayLike<{transcript: string}>>}) => void) | null;
  onerror: ((e: {error: string}) => void) | null;
  onend: (() => void) | null;
};
const speechWindow = window as unknown as {SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec};
const Recognition = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
const MISSED = "Didn't catch that. Try again, or type it.";
const BLOCKED = 'Microphone blocked. Type the spell instead.';
const UNAVAILABLE = "Speech isn't available here. Type the spell instead.";

// how ghosts are banished, chosen in Settings > System: the wand (default) or a spell
const SPELL_MODE_KEY = 'vf-spell-mode';
export const useSpellMode = () => useLocalFlag(SPELL_MODE_KEY);

/** Wand mode's bar: just the count and the way out, so nothing covers the ghosts. */
function WandBar({left}: {left: number}) {
  const n = banishedCount();
  return (
    <div className="pointer-events-auto flex max-w-full flex-wrap items-center justify-center gap-x-3 gap-y-1 rounded-full border border-lab-700 bg-lab-900 py-1.5 pr-1.5 pl-4 text-sm text-moss shadow-[var(--shadow-lift)]">
      <p>Click each ghost · {left} left · {rank(n)}</p>
      <Button size="sm" variant="ghost" onClick={() => setWand(false)}>Put the wand away</Button>
    </div>
  );
}

/** Spell mode's card: say or type the incantation to banish every ghost at once. */
function SpellCard({left, onSpell}: {left: number; onSpell: () => void}) {
  const [spell] = useState(() => SPELLS[Math.floor(Math.random() * SPELLS.length)]); // one per wand session
  const [typed, setTyped] = useState('');
  const [listening, setListening] = useState(false);
  const [msg, setMsg] = useState('');
  const rec = useRef<Rec | null>(null);
  const cast = useRef(false);
  const id = useId();
  useEffect(() => () => rec.current?.abort(), []);
  const spellCast = () => {
    if (cast.current) return;
    cast.current = true;
    onSpell();
  };
  const speak = () => {
    rec.current?.abort();
    setMsg('');
    try {
      const r = new Recognition!();
      r.lang = 'en-US';
      r.interimResults = true;
      r.maxAlternatives = 3;
      r.continuous = false;
      r.onresult = (e) => {
        for (const res of Array.from(e.results)) {
          for (const alt of Array.from(res)) {
            if (matchesSpell(spell, alt.transcript)) {
              spellCast();
              r.stop();
              return;
            }
          }
        }
      };
      r.onerror = (e) => setMsg(e.error === 'no-speech' ? MISSED : e.error === 'not-allowed' || e.error === 'service-not-allowed' ? BLOCKED : UNAVAILABLE);
      r.onend = () => {
        setListening(false);
        if (!cast.current) setMsg((m) => m || MISSED);
      };
      rec.current = r;
      r.start();
      setListening(true);
    } catch {
      setListening(false);
      setMsg(BLOCKED);
    }
  };
  const n = banishedCount();
  return (
    <div className="pointer-events-auto flex w-[min(24rem,100%)] flex-col gap-3 rounded-lg border border-lab-700 bg-lab-900 p-4 text-sm text-bone shadow-[var(--shadow-lift)]">
      <div className="flex items-start justify-between gap-2">
        <p className="pt-1.5 text-moss">Cast the spell to banish {left === 1 ? 'the last ghost' : `all ${left} ghosts`} · Esc to stop</p>
        <Button size="sm" variant="ghost" onClick={() => setWand(false)}>Stop</Button>
      </div>
      <p className="font-display text-2xl leading-tight text-ghost">&ldquo;{spell}&rdquo;</p>
      {Recognition ? (
        <div className="flex items-center gap-3">
          <Button size="sm" icon={Mic} onClick={speak} disabled={listening}>Speak it</Button>
          <p className="text-[0.8125rem] text-fog">Your browser&rsquo;s speech service hears the audio.</p>
        </div>
      ) : null}
      <Field label="Or type the spell" htmlFor={id}>
        <Input
          id={id}
          value={typed}
          onChange={(e) => {
            setTyped(e.target.value);
            if (matchesSpell(spell, e.target.value)) spellCast();
          }}
          onKeyDown={(e) => e.key === 'Enter' && matchesSpell(spell, typed) && spellCast()}
        />
      </Field>
      <p aria-live="polite" className="min-h-5 text-[0.8125rem] text-moss">{listening ? 'Listening…' : msg}</p>
      <p className="text-[0.8125rem] text-fog">Ghosts banished: {n} · {rank(n)}</p>
    </div>
  );
}

function ScrollGhosts() {
  const {motion: allowed} = useHaunted();
  const [exorcised, setExorcised] = useLocalFlag('vf-exorcised');
  const wand = useWand(); // an exorcism is under way (wand or spell)
  const [spellMode] = useSpellMode();
  const clickable = wand && !spellMode;
  const route = useRoute();
  const {toast} = useStudio();
  const [s, setS] = useState({show: false, p: 0, dir: 1});
  const [orbits, setOrbits] = useState<Orbit[]>([]);
  const [gone, setGone] = useState<number[]>([]); // ghosts banished in this exorcism
  const goneRef = useRef<number[]>([]);
  const markGone = (g: number[]) => {
    goneRef.current = g;
    setGone(g);
  };
  const [puffs, setPuffs] = useState<{id: number; x: number; y: number}[]>([]);
  // the exorcism panel's top edge: ghosts stay above it
  const panel = useRef<HTMLDivElement>(null);
  const [floor, setFloor] = useState<number | null>(null);
  useEffect(() => {
    const el = panel.current;
    if (!wand || !el) return setFloor(null);
    const measure = () => setFloor(el.getBoundingClientRect().top - 12);
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    window.addEventListener('resize', measure);
    return () => {
      ro.disconnect();
      window.removeEventListener('resize', measure);
    };
  }, [wand, spellMode, allowed, exorcised]);
  const [freq] = useGhostFreq();
  const [visit, setVisit] = useState<Haunting>(() => newHaunting());
  const wandOn = useRef(false); // scrolling mid-exorcism must not swap the ghosts being banished
  useEffect(() => {
    wandOn.current = wand;
  }, [wand]);
  useEffect(() => {
    if (!allowed || exorcised || freq === 'off') return;
    const f = FREQ[freq];
    let y = window.scrollY;
    let hide = 0;
    let travelled = 0; // px scrolled in this session
    let decided: boolean | null = null; // does this session get a ghost? decided once per session
    let quietUntil = 0; // cooldown after a visit
    let first = true; // the first scroll on each page always brings a ghost; later ones roll the dice
    // short pages: half their scroll room is enough (a page with < 700px to scroll never reached minScroll)
    const room = () => document.documentElement.scrollHeight - window.innerHeight;
    const need = () => Math.min(f.minScroll, Math.max(120, room() * 0.5));
    let min = need();
    const travel = (dy: number) => {
      if (wandOn.current || Math.abs(dy) < 1) return;
      if (travelled === 0) min = need();
      travelled += Math.abs(dy);
      window.clearTimeout(hide);
      hide = window.setTimeout(() => {
        travelled = 0;
        decided = null;
        setS((o) => ({...o, show: false}));
      }, 900);
      if (decided === null && travelled >= min) {
        decided = first || (Date.now() >= quietUntil && Math.random() < f.chance);
        first = false;
        if (decided) {
          const h = newHaunting();
          setVisit(h);
          setOrbits(newOrbits(h.count - 1));
          quietUntil = Date.now() + rand(f.cooldown[0], f.cooldown[1]);
        }
      }
      if (!decided) return;
      // the ghost drifts along its diagonal as you scroll: one screen and a half crosses it
      const p = Math.min(1, Math.max(0, (travelled - min) / (window.innerHeight * 1.5)));
      setS({show: true, p, dir: Math.sign(dy) || 1});
    };
    const onScroll = () => {
      const dy = window.scrollY - y;
      y = window.scrollY;
      if (!stuck()) travel(dy);
    };
    // a page with (almost) nothing to scroll fires few or no scroll events, so the wheel or a swipe counts there instead
    const stuck = () => room() < 200;
    const onWheel = (e: WheelEvent) => stuck() && travel(e.deltaY);
    let ty = 0;
    const onTouchStart = (e: TouchEvent) => (ty = e.touches[0]?.clientY ?? 0);
    const onTouchMove = (e: TouchEvent) => {
      const t = e.touches[0]?.clientY ?? ty;
      if (stuck()) travel(ty - t);
      ty = t;
    };
    window.addEventListener('scroll', onScroll, {passive: true});
    window.addEventListener('wheel', onWheel, {passive: true});
    window.addEventListener('touchstart', onTouchStart, {passive: true});
    window.addEventListener('touchmove', onTouchMove, {passive: true});
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('wheel', onWheel);
      window.removeEventListener('touchstart', onTouchStart);
      window.removeEventListener('touchmove', onTouchMove);
      window.clearTimeout(hide);
      setS((o) => ({...o, show: false})); // a new page starts without the old page's ghost
    };
  }, [allowed, exorcised, freq, route.page]);
  // between scrolls, a lone ghost sometimes hovers somewhere along its diagonal for a few seconds
  const [hovering, setHovering] = useState(false);
  const busy = useRef(false);
  useEffect(() => {
    busy.current = wand || s.show;
  }, [wand, s.show]);
  useEffect(() => {
    const range = HOVER[freq];
    if (!allowed || exorcised || !range) return;
    let t = 0;
    let off = 0;
    const tick = () => {
      if (!document.hidden && !busy.current) {
        setVisit({...newHaunting(), count: 1});
        setS((o) => ({...o, p: rand(0.1, 0.9)}));
        setHovering(true);
        off = window.setTimeout(() => setHovering(false), 8000);
      }
      t = window.setTimeout(tick, rand(range[0], range[1]));
    };
    t = window.setTimeout(tick, rand(range[0], range[1]));
    return () => {
      window.clearTimeout(t);
      window.clearTimeout(off);
      setHovering(false);
    };
  }, [allowed, exorcised, freq]);
  // effects switched off (or ghosts gone) mid-exorcism: put the wand away so its cursor doesn't linger
  useEffect(() => {
    if (!allowed || exorcised) setWand(false);
  }, [allowed, exorcised]);
  useEffect(() => {
    if (wand) {
      goneRef.current = [];
      setGone([]);
      const h = newHaunting(true);
      setVisit(h);
      setOrbits(newOrbits(h.count - 1));
    }
  }, [wand]);
  if (!allowed || exorcised) return null;
  const visible = wand || s.show || hovering;
  const puff = (x: number, y: number, i: number) => {
    const id = Date.now() + i;
    setPuffs((p) => [...p, {id, x, y}]);
    window.setTimeout(() => setPuffs((p) => p.filter((q) => q.id !== id)), 900);
  };
  const finish = () =>
    window.setTimeout(() => {
      setWand(false);
      setExorcised(true);
      toast('The lab is purified. Summon the ghosts back with the ghost button.', 'ok');
      // after the spell card (and its focused input) unmounts, or scareBusy() blocks the revenge
      window.setTimeout(() => haunt('scare'), 50);
    }, 650);
  const banish = (i: number, e: React.MouseEvent<HTMLElement>) => {
    if (!clickable || gone.includes(i)) return;
    const r = e.currentTarget.getBoundingClientRect();
    const keyboard = e.detail === 0; // Enter / Space report (0,0): puff from the ghost's centre
    puff(keyboard ? r.left + r.width / 2 : e.clientX, keyboard ? r.top + r.height / 2 : e.clientY, i);
    addBanished(1);
    const next = [...gone, i];
    markGone(next);
    if (next.length >= visit.count) finish();
  };
  const onSpell = () => {
    // a recognizer started earlier calls an old onSpell, so read the ghosts banished so far from the ref
    const done = goneRef.current;
    // and the ghosts still on screen from the DOM, which is current even when this closure is not
    if (!wand) return;
    const left: number[] = [];
    for (const el of document.querySelectorAll<HTMLElement>('[data-ghost]')) {
      const i = Number(el.dataset.ghost);
      if (done.includes(i) || left.includes(i)) continue;
      left.push(i);
      const r = el.getBoundingClientRect();
      puff(r.left + r.width / 2, r.top + r.height / 2, i);
    }
    if (!left.length) return;
    addBanished(left.length);
    markGone([...done, ...left]);
    finish();
  };
  // lead ghost: crosses the page area along this haunting's diagonal (centre of the page while exorcising)
  const p = wand ? 0.45 : s.p;
  const fromLeft = visit.path === 'tl-br' || visit.path === 'bl-tr';
  const fromTop = visit.path === 'tl-br' || visit.path === 'tr-bl';
  const px = fromLeft ? p : 1 - p;
  const py = fromTop ? p : 1 - p;
  // ghosts stay between the header (84px) and the floor: the top of the exorcism panel, or near the bottom
  const gf = floor ?? window.innerHeight - 106;
  const lead = {
    left: `calc(var(--vf-sb, 0px) + 24px + ${px} * (100vw - var(--vf-sb, 0px) - 120px))`,
    top: 84 + py * Math.max(0, gf - 148), // 64px: the ghost's height plus its bob
  };
  // companions: each path's box (centre ± rx/ry, plus 28px of ghost) stays inside the page area and above the floor
  const sb = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--vf-sb')) || 0;
  const pageW = window.innerWidth - sb - 56;
  const companions = orbits.slice(0, Math.max(0, visit.count - 1)).map((o) => {
    const rx = Math.min(o.rx, Math.max(0, pageW / 2));
    const ry = Math.min(o.ry, Math.max(0, (gf - 140) / 2));
    return {...o, rx, ry, cx: sb + 28 + rx + o.fx * Math.max(0, pageW - 2 * rx), cy: 112 + ry + o.fy * Math.max(0, gf - 140 - 2 * ry)};
  });
  const ghostBtn = 'pointer-events-auto rounded-full outline-none focus-visible:outline-2 focus-visible:outline-ghost';
  return (
    <div className={cx('pointer-events-none fixed inset-0 z-[70]', wand && 'bg-lab-950/20')} aria-hidden={!wand}>
      <AnimatePresence>
        {visible && !gone.includes(0) ? (
          <motion.button
            key="lead"
            type="button"
            tabIndex={clickable ? 0 : -1}
            aria-hidden={!clickable}
            aria-label="Banish this ghost"
            data-ghost={0}
            onClick={(e) => banish(0, e)}
            className={cx('absolute', clickable ? ghostBtn : 'pointer-events-none')}
            style={lead}
            initial={{opacity: 0, scale: 0.6}}
            animate={{opacity: wand ? 0.95 : visit.opacity, scale: wand ? 1 : visit.size, rotate: wand ? 0 : (fromLeft ? 1 : -1) * visit.sway}}
            exit={{opacity: 0, scale: gone.includes(0) ? 1.8 : 0.85, transition: {duration: 0.35}}}
            transition={{type: 'spring', stiffness: 160, damping: 22, opacity: {duration: 0.2}}}
          >
            <div className="ghost-bob"><GhostShape className={cx('ghost h-14 w-12', visit.look.tint)} kind={visit.look.kind} look={wand ? 0 : (fromTop ? 1 : -1) * 2.5} /></div>
          </motion.button>
        ) : null}
        {visible
          ? companions.map((o, k) =>
              gone.includes(k + 1) ? null : (
                <motion.div key={`orbit-${k}`} className="absolute" style={{left: o.cx, top: o.cy, width: 0, height: 0}} initial={{opacity: 0}} animate={{opacity: wand ? 1 : visit.opacity}} exit={{opacity: 0, transition: {duration: 0.35}}} transition={{duration: 0.4, delay: o.delay}}>
                  <motion.button
                    type="button"
                    tabIndex={clickable ? 0 : -1}
                    aria-hidden={!clickable}
                    aria-label="Banish this ghost"
                    data-ghost={k + 1}
                    onClick={(e) => banish(k + 1, e)}
                    className={cx('absolute -mt-5 -ml-4', clickable ? ghostBtn : 'pointer-events-none')}
                    style={{scale: wand ? Math.max(o.size, 0.9) : o.size}}
                    initial={{x: o.pts[0][0] * o.rx, y: o.pts[0][1] * o.ry}}
                    animate={{x: o.pts.map(([x]) => x * o.rx), y: o.pts.map(([, y]) => y * o.ry)}}
                    transition={{duration: o.dur, delay: o.delay, repeat: Infinity, ease: o.wander ? 'easeInOut' : 'linear', repeatType: o.wander ? 'mirror' : 'loop'}}
                  >
                    <GhostShape className={cx('ghost h-10 w-8 opacity-80', o.look.tint)} kind={o.look.kind} />
                  </motion.button>
                </motion.div>
              ),
            )
          : null}
      </AnimatePresence>
      {/* after the ghosts so an orbiting ghost passes behind the card, not over its field */}
      {/* the panel sits at the bottom (above the phone nav) and its top is the ghosts' floor, so it never covers them */}
      {wand ? (
        <div ref={panel} className="pointer-events-none absolute inset-x-0 bottom-[calc(6rem+env(safe-area-inset-bottom))] flex justify-center px-3 md:bottom-6 md:left-[var(--vf-sb,0px)]">
          {spellMode ? <SpellCard left={visit.count - gone.length} onSpell={onSpell} /> : <WandBar left={visit.count - gone.length} />}
        </div>
      ) : null}
      {puffs.map((pf) => (
        <div key={pf.id} className="pointer-events-none absolute" style={{left: pf.x, top: pf.y}}>
          {Array.from({length: 10}, (_, i) => {
            const a = (i / 10) * Math.PI * 2;
            return <motion.span key={i} className="absolute -mt-1 -ml-1 size-2 rounded-full bg-ghost shadow-[0_0_8px_#c2adff]" initial={{x: 0, y: 0, opacity: 1, scale: 1}} animate={{x: Math.cos(a) * 46, y: Math.sin(a) * 46, opacity: 0, scale: 0.3}} transition={{duration: 0.6, ease: 'easeOut'}} />;
          })}
          <motion.span className="absolute -top-10 -left-10 w-20 text-center font-display text-xl text-ghost" initial={{opacity: 0, y: 4}} animate={{opacity: [0, 1, 0], y: -18}} transition={{duration: 0.85}}>Begone!</motion.span>
        </div>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ lightning between rooms (page switches)
function PageBolt() {
  const {motion: allowed} = useHaunted();
  const route = useRoute();
  const first = useRef(true);
  const [shot, setShot] = useState<{t: number; lit: boolean} | null>(null);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (allowed) setShot({t: Date.now(), lit: flash()});
  }, [route.page, allowed]);
  useEffect(() => {
    if (!shot) return;
    const t = window.setTimeout(() => setShot(null), 650);
    return () => window.clearTimeout(t);
  }, [shot]);
  // a fresh jagged path each strike, from the top of the screen to the bottom
  const d = useMemo(() => {
    const pts: string[] = [];
    let x = 40 + Math.random() * 20;
    for (let i = 0; i <= 6; i++) {
      pts.push(`${x.toFixed(1)},${(i * 100) / 6}`);
      x += (Math.random() - 0.5) * 14;
    }
    return pts.join(' ');
  }, [shot]);
  return (
    <AnimatePresence>
      {shot ? (
        <motion.div key={shot.t} className="pointer-events-none fixed inset-0 z-[60]" aria-hidden exit={{opacity: 0, transition: {duration: 0.15}}}>
          {shot.lit ? <motion.div className="absolute inset-0 bg-[linear-gradient(to_bottom,rgb(194_173_255/0.22),rgb(142_240_166/0.08)_50%,rgb(194_173_255/0.05))]" initial={{opacity: 0}} animate={{opacity: [0, 1, 0]}} transition={{duration: 0.5, times: [0, 0.2, 1]}} /> : null}
          {/* the bolt is revealed top-down (clip) from the top of the screen to the bottom, then fades out once; a wide soft stroke is its glow */}
          <motion.svg
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            className="absolute inset-0 h-full w-full"
            initial={{clipPath: 'inset(0 0 100% 0)', opacity: 1}}
            animate={{clipPath: 'inset(0 0 0% 0)', opacity: [1, 1, 0]}}
            transition={{clipPath: {duration: 0.22, ease: 'easeIn'}, opacity: {duration: 0.5, times: [0, 0.5, 1]}}}
          >
            <polyline points={d} fill="none" stroke="#8ef0a6" strokeOpacity="0.35" strokeWidth="10" vectorEffect="non-scaling-stroke" strokeLinejoin="round" strokeLinecap="round" />
            <polyline points={d} fill="none" stroke="#c2adff" strokeOpacity="0.7" strokeWidth="4" vectorEffect="non-scaling-stroke" strokeLinejoin="round" strokeLinecap="round" />
            <polyline points={d} fill="none" stroke="#f6fff6" strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" strokeLinecap="round" />
          </motion.svg>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

// ------------------------------------------------------------------ candle light + fog on the lab floor
function Atmosphere() {
  const {on, motion: allowed} = useHaunted();
  const fine = useMedia('(pointer: fine)');
  const lamp = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!allowed || !fine) return;
    let raf = 0;
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        lamp.current?.style.setProperty('--lx', `${e.clientX}px`);
        lamp.current?.style.setProperty('--ly', `${e.clientY}px`);
      });
    };
    window.addEventListener('pointermove', move, {passive: true});
    return () => {
      window.removeEventListener('pointermove', move);
      cancelAnimationFrame(raf);
    };
  }, [allowed, fine]);
  if (!on) return null;
  return (
    <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden>
      {allowed && fine ? <div ref={lamp} className="absolute inset-0 [background:radial-gradient(520px_circle_at_var(--lx,70%)_var(--ly,-10%),rgb(255_166_77/0.10),transparent_70%)]" /> : null}
      <div className={cx('fog fog-a', !allowed && 'fog-still')} />
      <div className={cx('fog fog-b', !allowed && 'fog-still')} />
    </div>
  );
}
// ------------------------------------------------------------------ cobwebs (static, top-right corners)
/** A corner web anchored at the top-right of its positioned parent. */
export function Cobweb({className}: {className?: string}) {
  const {on} = useHaunted();
  if (!on) return null;
  // threads radiate from the corner (64,0); arcs sag toward it between threads
  const ends: [number, number][] = [[0, 0], [8, 26], [26, 48], [48, 62], [64, 64]];
  const ring = (k: number) =>
    ends
      .map(([x, y], i) => {
        const px = 64 + (x - 64) * k;
        const py = y * k;
        if (i === 0) return `M${px} ${py}`;
        const [x0, y0] = ends[i - 1];
        const mx = 64 + ((x0 + x) / 2 - 64) * k * 0.82;
        const my = ((y0 + y) / 2) * k * 0.82;
        return `Q${mx.toFixed(1)} ${my.toFixed(1)} ${px.toFixed(1)} ${py.toFixed(1)}`;
      })
      .join(' ');
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden focusable="false" fill="none" stroke="currentColor" strokeWidth="1.1">
      {ends.map(([x, y]) => <line key={`${x}-${y}`} x1="64" y1="0" x2={x} y2={y} />)}
      {[0.3, 0.55, 0.8].map((k) => <path key={k} d={ring(k)} />)}
    </svg>
  );
}

// ------------------------------------------------------------------ haunted tab title while the tab is hidden
function TabTitle() {
  const {on} = useHaunted();
  useEffect(() => {
    if (!on) return;
    let saved: string | null = null;
    const swap = () => {
      if (document.hidden) {
        saved = document.title;
        document.title = 'Come back… the lab misses you';
      } else if (saved !== null) {
        document.title = saved;
        saved = null;
      }
    };
    document.addEventListener('visibilitychange', swap);
    return () => {
      document.removeEventListener('visibilitychange', swap);
      if (saved !== null) document.title = saved;
    };
  }, [on]);
  return null;
}
// ------------------------------------------------------------------ jump scares (rare; own off switch in Settings > System)
type Scare = {id: number; kind: 'lunge' | 'swarm'; ltr: boolean; bats: {y: number; dy: number; delay: number; s: number}[]};
const SCARES_KEY = 'vf-scares'; // per session
const scareCount = () => parseInt(sessionStorage.getItem(SCARES_KEY) ?? '0', 10) || 0;
const scareBusy = () =>
  document.hidden ||
  Boolean(document.activeElement?.matches('input, textarea, select, [contenteditable="true"]')) ||
  Boolean(document.querySelector('[role="dialog"], [aria-modal="true"]'));
function JumpScare() {
  const {scares} = useHaunted();
  const {toast} = useStudio();
  const route = useRoute();
  const [scare, setScare] = useState<Scare | null>(null);
  const loadedAt = useRef(performance.now());
  const last = useRef(-Infinity);
  const hiddenAt = useRef(0);
  const first = useRef(true);
  useEffect(() => {
    const fire = (force: boolean) => {
      if (!scares) return;
      const now = performance.now();
      if (!force && (scareBusy() || !scareAllowed({now, loadedAt: loadedAt.current, last: last.current, count: scareCount()}))) return;
      // the lunge is a large bright flash too, so every scare (forced or not) waits for the flash gate
      if (!flash()) return;
      last.current = now;
      sessionStorage.setItem(SCARES_KEY, String(scareCount() + 1));
      const h = window.innerHeight;
      setScare({
        id: Date.now(),
        kind: Math.random() < 0.5 ? 'lunge' : 'swarm',
        ltr: Math.random() > 0.5,
        bats: Array.from({length: 30}, () => ({y: rand(0.05, 0.9) * h, dy: rand(-60, 60), delay: rand(0, 0.15), s: rand(0.8, 1.8)})),
      });
      if (!localStorage.getItem('vf-scared-once')) {
        localStorage.setItem('vf-scared-once', '1');
        toast('Boo! Jump scares can be switched off in The Apothecary > System.', 'info');
      }
    };
    let back = 0;
    const onHaunt = (e: Event) => {
      const m = (e as CustomEvent<Moment>).detail;
      if (m === 'scare' || m === 'scare-now') fire(m === 'scare-now');
    };
    const onVisible = () => {
      if (document.hidden) hiddenAt.current = performance.now();
      else if (hiddenAt.current && performance.now() - hiddenAt.current >= SCARE.awayMs) back = window.setTimeout(() => fire(false), 600);
    };
    window.addEventListener('vf:haunt', onHaunt);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      window.removeEventListener('vf:haunt', onHaunt);
      document.removeEventListener('visibilitychange', onVisible);
      window.clearTimeout(back);
    };
  }, [scares, toast]);
  // now and then, a room switch
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (Math.random() >= SCARE.roomChance) return;
    // wait out PageBolt's flash from the same room switch, or the gate always refuses this scare
    const t = window.setTimeout(() => haunt('scare'), 500);
    return () => window.clearTimeout(t);
  }, [route.page]);
  useEffect(() => {
    if (!scare) return;
    const t = window.setTimeout(() => setScare(null), 900);
    return () => window.clearTimeout(t);
  }, [scare]);
  if (!scare) return null;
  const w = window.innerWidth;
  // bone, ghost and black only: no red, no strobe, no sound
  return (
    <div key={scare.id} data-scare={scare.kind} className="pointer-events-none fixed inset-0 z-[85] grid place-items-center overflow-hidden" aria-hidden>
      <motion.div className="absolute inset-0 bg-[radial-gradient(circle,rgb(5_8_6/0.8)_30%,transparent_85%)]" initial={{opacity: 0}} animate={{opacity: [0, 1, 0]}} transition={{duration: 0.9, times: [0, 0.2, 1]}} />
      {scare.kind === 'lunge' ? (
        <motion.div
          className="relative grid place-items-center"
          initial={{scale: 0.2, opacity: 0}}
          animate={{scale: 2.8, opacity: [0, 1, 1, 0]}}
          transition={{duration: 0.9, ease: [0.55, 0, 0.8, 0.2], opacity: {duration: 0.9, times: [0, 0.12, 0.8, 1]}}}
        >
          <GhostShape className="ghost h-48 w-40" />
          <p className="absolute top-[38%] font-display text-5xl leading-none text-bone [text-shadow:0_2px_12px_rgb(5_8_6/0.9)]">BOO!</p>
        </motion.div>
      ) : (
        scare.bats.map((b, i) => (
          <motion.div
            key={i}
            className="absolute top-0 left-0"
            initial={{x: scare.ltr ? -90 : w + 20, y: b.y, scale: b.s}}
            animate={{x: scare.ltr ? w + 20 : -90, y: b.y + b.dy}}
            transition={{duration: 0.8 - b.delay, delay: b.delay, ease: 'easeIn'}}
          >
            <BatShape className="bat h-8 w-16" />
          </motion.div>
        ))
      )}
    </div>
  );
}

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ');

/** Mount once, at the app root. */
export function Haunt() {
  return (
    <>
      <Atmosphere />
      <TabTitle />
      <BatFlight />
      <ScrollGhosts />
      <ClickZaps />
      <PageBolt />
      <BatBurst />
      <ItsAlive />
      <JumpScare />
    </>
  );
}

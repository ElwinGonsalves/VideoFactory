# Design: Haunted effects

## Files

| File | Role |
| --- | --- |
| `frontend/src/lib/haunt-rules.ts` | The pure safety rules: `FLASH_GAP_MS = 400` with `flashAllowed`, `SCARE` (`warmupMs` 45 s, `cooldownMs` 180 s, `perSession` 3) with `scareAllowed`, the `SPELLS`, `matchesSpell` and `rank`. No DOM, so Node can test it. |
| `frontend/src/components/Haunt.tsx` | The effect layer: bats, lightning, sparks, scroll ghosts, candle light, fog, scares, wand mode. `haunt(moment)` dispatches a `vf:haunt` event that the layer answers. |
| `frontend/src/lib/hooks.ts` | `useLocalFlag` (`vf-calm`, `vf-no-scares`), `useReducedMotion`, `useMedia`. |
| `frontend/scripts/haunt-rules.check.ts` | The rule checks, run with `node --experimental-strip-types`. |
| `DESIGN.md`, "The Haunt Rule" | The design rules: decorative, aria-hidden, reduced-motion safe, one effect per moment. |

## One flash gate

Every full-screen flash calls `flash()`. That function keeps a single module-level `lastFlash` and asks `flashAllowed(now, lastFlash)`, so two effects that fire together cannot add up to more than 3 flashes a second.

## Switches

```
useHaunted() -> { on: !calm,
                  motion: !calm && !reduce,
                  scares: !calm && !reduce && !noScares }
```

`on` gates the static decoration, `motion` gates anything that moves, and `scares` gates the jump scares. The flags live in local storage, so the browser checks can set `vf-calm=1` before the page loads.

## Kiro guard rails

- `.kiro/steering/haunt-safety.md` is included whenever a frontend file is in context. It lists the numbers above, so the agent cannot "improve" an effect past them.
- `.kiro/hooks/haunt-safety.json` re-runs `haunt-rules.check.ts` whenever `haunt-rules.ts` or `Haunt.tsx` is saved.
- `.kiro/hooks/studio-ui-review.json` runs the Impeccable detector and the UI audit, which treat sanctioned effects as decoration rather than findings.

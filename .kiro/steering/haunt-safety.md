---
inclusion: fileMatch
fileMatchPattern: "frontend/**"
---
# Haunt safety (Halloween effects)

The effects are decoration. These limits are product rules, not suggestions. The full spec is in `.kiro/specs/haunted-effects/`.

- **Flash limit.** Every full-screen flash goes through `flash()` in `components/Haunt.tsx`, which uses `flashAllowed` with `FLASH_GAP_MS = 400` (at most 3 flashes a second, WCAG 2.3.1). Never add a flash that bypasses it, and never lower the gap.
- **Jump scares.**
  - Change them only through `SCARE` in `lib/haunt-rules.ts`: a 45 s warm-up, 180 s apart, 3 a session.
  - Under 1 s and silent.
  - Never while the user is typing or a dialog is open.
- **Off switches.** `useHaunted()` is the only gate: `on` (`vf-calm`), `motion` (also off under `prefers-reduced-motion`) and `scares` (also `vf-no-scares`). New effects must check the right one.
- **Never in the way.** Effect layers are `pointer-events: none` and `aria-hidden`. They must not cover a control, take focus or shift the layout.
- **Backend independence.** Effects read only `GET /api/studio`. A feature must work the same with `vf-calm=1`, and the browser checks run both ways.
- **After any change** to `haunt-rules.ts` or `Haunt.tsx`, the `haunt-safety` hook runs `frontend/scripts/haunt-rules.check.ts`. Add an assert there for every new rule.

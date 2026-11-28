# Tasks: Haunted effects

Built on the `halloween-theme` branch before Wave 0 and carried through every wave. This spec was written afterwards (Wave 3, lane F) from the code, so the next change has the rules in one place.

- [x] 1. `lib/haunt-rules.ts`: the flash gap, the scare gates, the spells and the rank, plus `scripts/haunt-rules.check.ts`. _(R2, R3, R7; AC 1, 2)_
- [x] 2. `components/Haunt.tsx`: the authored moments, the single `flash()` gate, `useHaunted` and its switches, pointer-events none and aria-hidden layers. _(R1, R4–R6)_
- [x] 3. Settings > System: the Haunted effects and Jump scares switches. _(R4)_
- [x] 4. Wand mode that never blocks the app (fix 8b2757a). _(R6, R7)_
- [x] 5. The browser checks of lanes A to E run with effects on and with `vf-calm=1`. _(R8; AC 3, 5)_
- [x] 6. Kiro guard rails: `steering/haunt-safety.md` and `hooks/haunt-safety.json` (lane F). _(AC 1)_

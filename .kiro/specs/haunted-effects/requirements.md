# Requirements: Haunted effects (the Halloween look of the studio)

## Summary

The studio is themed as a film lab after midnight. A few authored moments (bats, lightning, ghosts, rare jump scares) make it memorable for Kiroween. They must never hurt anyone: people with photosensitive epilepsy, people who get motion sick, and people who simply want a calm tool. The effects are decoration only. Every feature works the same with them off.

## Functional requirements

**R1 Authored moments.** Effects happen at moments, not as wallpaper:
- a bat burst once, when the setup guide is finished;
- "It's alive!" with a lightning strike when a render finishes;
- click sparks on the primary button and a volt ring on other buttons;
- a ghost on the first scroll of a page, then now and then, with a cooldown;
- a lightning bolt when switching sections;
- candle light that follows the pointer, and fog along the bottom;
- rare jump scares.

**R2 Flash limit.** WHEN any effect flashes the full screen, THEN the studio SHALL keep flashes at least 400 ms apart across all effects (no more than 3 flashes in any second, WCAG 2.3.1).

**R3 Jump scares.** Jump scares SHALL be rare and gentle:
- none in the first 45 s;
- at least 3 minutes apart;
- at most 3 a session;
- under 1 s, silent, and never while the user is typing or a dialog is open;
- with their own off switch, separate from the main one.

**R4 Off switch.** Settings > System > Haunted effects turns every effect off (stored as `vf-calm` in local storage). Jump scares have a second switch (`vf-no-scares`).

**R5 Reduced motion.** WHEN the system asks for reduced motion, THEN movement SHALL stop: no ghosts, bats, bolts or scares. The "It's alive!" words still fade in, without movement.

**R6 Never in the way.** Effect layers are `pointer-events: none` and `aria-hidden`. They never cover a control, steal focus or change the layout.

**R7 Exorcism (play).** Wand mode lets the user banish ghosts by clicking or by saying or typing a spell. A rank counts the ghosts banished (Apprentice Exorcist, Ghost Hunter from 5, Grand Exorcist from 20). Wand mode never blocks the app.

**R8 Backend independence.** The effects read only the studio's job status (`GET /api/studio`). New backend features (series, Stitching Room, Boneyard, Ghost Critic) work with the effects on and off.

## Acceptance criteria

1. `frontend/scripts/haunt-rules.check.ts` passes: the flash gap, the scare gates and the spell matching.
2. A greedy stream of flash requests, one every 10 ms for a second, lets at most 3 through in any 1 s window.
3. With `vf-calm=1`, the effect layers render nothing, and `ui_audit.py` reports every view clean.
4. With reduced motion emulated (browser DevTools), ghosts, bats, bolts and scares do not appear; checked by hand.
5. The browser checks of the new features (`series_check.py`, `coldspot_check.py`, `edit_flow_check.py`, `vault_flow_check.py`) pass with effects on and with `vf-calm=1`.

# Requirements: Cold Spot detector (lane D, Wave 2, "the Ghost Critic")

## Summary

This is a check before rendering. It reads a project's `script.json` and its timing, then marks the places on a timeline where viewers are likely to drop off:

- a slow hook;
- a scene that runs too long;
- too much text on screen;
- low motion;
- a pacing dip.

Each mark, a "cold spot", says why it was flagged. Most offer a one-click fix that edits `script.json`, and the fix can be undone. The check is labelled honestly everywhere: it is a heuristic forecast from the script, not real viewer data. A ghost critic presents it in the Halloween theme. The findings must still be specific enough to act on.

## Functional requirements

**R1 Input.**
- The check runs on any project with a `script.json`: written, built by the editor, or written by a series.
- It uses `projects/<slug>/assets/timing.json` when that file exists and is newer than `script.json` (measured timing).
- Otherwise it estimates timing from the words (2.6 words per second at rate +0%, adjusted for the script's voice rate, plus a 0.25 s gap per scene and the scene's `hold_sec`).
- The result states which timing it used.

**R2 Rules.** Each rule has a fixed threshold, listed in design.md, and gives a severity: `chilly` (minor) or `frozen` (likely drop-off).
- **slow_hook** (first 3 s), any of:
  - the hook scene's narration starts with filler ("in this video", "hi", "hey guys", "welcome", "today we", "so,", "let's talk about");
  - the first narration sentence is over 14 words;
  - `cover_text` is empty;
  - the first scene lasts over 3.5 s with a text-first visual.
- **long_scene:** a scene lasts longer than its visual type allows: text-first scenes 6 s, image 5 s, video 7 s, other concrete scenes 8 s. Scenes longer than twice the median scene length are also flagged.
- **text_heavy:** too many words on screen for the scene's length:
  - over 12 words of heading plus text;
  - over 4 bullets;
  - over 18 bullet words in total;
  - more than 3 on-screen words per second of the scene.
- **low_motion:** a static visual (headline, quote, an image with `ken_burns: none`, or a clip with `visual.motion` < 0.08) held over 4 s. Images with Ken Burns and the animated concrete visuals count as moving.
- **pacing_dip:** a scene's speech rate (words per second) is below 0.65 × the video's median, or a silent stretch over 1.5 s. Holds on intro, credits and outro scenes do not count.

**R3 Result.** The check returns:
- a list of spots: `id`, `kind`, `severity`, `scene`, `start`, `end`, `message` (plain, specific, quoting the numbers), and an optional `fix`;
- a 0–100 "warmth" score, as a summary only;
- the timing source;
- the disclaimer text.

**R4 One-click fixes.** The fixes are deterministic, need no language model, and each changes only what it names:

| Fix | Applies to | What it does |
| --- | --- | --- |
| `drop_filler` | slow_hook | removes the leading filler phrase from the hook narration |
| `set_cover` | slow_hook | sets `cover_text` to 2–5 words from the hook |
| `split_scene` | long_scene, pacing_dip | splits a scene at its middle clause boundary into two scenes. The visual stays on the first half, and the second half gets a concrete visual from `ensure_concrete`. A `video` visual is reused on both halves, with `trim_start` offset |
| `trim_hold` | long_scene, pacing_dip | lowers `hold_sec` to fit the limit |
| `cut_text` | text_heavy | keeps the first 3 bullets and clips the heading to 6 words. The narration is unchanged |
| `make_concrete` | low_motion | replaces a text-first visual with the look's concrete visual (`pipeline.visuals.ensure_concrete`) |
| `add_motion` | low_motion | sets `ken_burns: "in"` on a still image, or `punch_in: true` on any visual |

When a fix changes the narration (`drop_filler`, `split_scene`), the UI says so. After each fix, the check runs again.

**R5 Undo.** Before each fix, the previous `script.json` is saved to `projects/<slug>/.coldspots/undo-<n>.json`. At most 10 are kept; the oldest one is overwritten in rotation, and none are ever deleted outside that folder. "Undo" restores the latest one.

**R6 UI.**
- On the Operating Table (Render page) editor and on the editor's last step, a "Ghost Critic" panel appears before the Render lever. It shows a timeline strip with the scenes as blocks and cold spots as frosted overlays, sized and placed by their time.
- A list of spots appears below, each with its message and a fix button.
- A permanent notice says: "Heuristic forecast from your script. Not real viewer data."
- The panel works the same with effects off. The frost becomes a solid pattern with a text label, and nothing animates under reduced motion.

**R7 No blocking.** The check never blocks rendering. The Render lever stays available, with the spot count beside it.

## Non-functional requirements

- **Speed.** The check runs in under 300 ms for 40 scenes, with no network calls, no LLM and no rendering.
- **Pure functions.** The rules and fixes are pure functions of `(script, timing)`, with no I/O, so they can be unit tested.
- **Plain messages.** Messages quote the measured value and the threshold ("Scene 4 holds a headline for 7.8 s; text-only scenes over 6 s lose viewers"). They never claim a measured retention number.
- **No new dependencies.**

## Acceptance criteria

1. A fixture script whose hook starts "In this video we will talk about…" gives a `slow_hook` `frozen` spot. `drop_filler` removes the phrase, and the check then has no `slow_hook` for that reason.
2. A headline scene of 7.8 s gives `long_scene` and `low_motion`. `split_scene` turns it into two scenes whose combined narration equals the original.
3. A bullets visual with 6 items gives `text_heavy`. `cut_text` leaves 3 items and the narration is unchanged.
4. A scene at 1.2 words per second in a video with a median of 2.6 words per second gives `pacing_dip`.
5. With no `timing.json`, the result says `timing: "estimated"`. After a render, it says `"measured"` and uses the real scene times.
6. Undo after a fix restores the exact previous `script.json` (byte-equal).
7. The disclaimer text appears in the API result and in the panel, with effects on and with effects off.
8. Running the check on the E2E series episode before rendering shows at least the timeline and either spots or "No cold spots found". Applying one fix and then rendering gives a valid MP4.
9. The browser test covers the Render page check, one fix, undo, and render still enabled, with effects on and with effects off.

## Out of scope

- Real retention data, and analytics imported from platforms.
- Checking rendered MP4 frames: this version checks the script only. Clip motion comes from the editor's `visual.motion` measurement.
- Rewrites by the language model, for example "rewrite the hook".

# Demo script and shot list (about 3 minutes)

Use this to screen-record VideoFactory end to end for the Kiroween submission. It opens with the pitch Short, walks one game-theory episode from series plan to rendered MP4, and ends on the Kiro files.

## Before you record

- **Start a test server** on a free port, for example `.venv\Scripts\python.exe ui\server.py --port 8786 --no-browser`. Then open `http://127.0.0.1:8786/`. Do not use 8765.
- **Leave Haunted effects on** (The Apothecary > System) so the bats and the "It's alive!" lightning are on camera. Leave Jump scares off while recording.
- **Have these files ready** on the desktop:
  - one short clip;
  - two photos;
  - one music track, for example from `audio_pipeline/music_library/documentary/`;
  - optionally, a voice recording of the episode script.
- **Pre-render one episode** so you can cut from "Render" straight to the finished video. A render takes a few minutes, and the Status Pill shows its progress if you want a shot of it.
- **Open the repo in Kiro** in a second window, with `.kiro/` expanded.
- **Record at 1440 px wide** or more. Zoom the browser to 110% so the text reads on a phone.

## Shot list

| # | Time | Screen | Action | Voice-over (say it, or put it on a title card) |
| --- | --- | --- | --- | --- |
| 1 | 0:00 | `output/videofactory-pitch/videofactory-pitch.mp4`, full screen | Play the first 15 s of the pitch Short | "Every faceless Shorts creator hits the same wall. This Short was made by the tool I'm about to show you." |
| 2 | 0:15 | The Laboratory | Slow pan over the style cards. Hover a Lemo-Opuscar card to show its credit | "VideoFactory is one local studio. Write from an idea or keep your own exact words, then pick from 32 looks." |
| 3 | 0:25 | The Grimoire | Open the series "Game Theory Shorts": the bible, then the concept map (payoff matrix, then dominant strategy and Nash equilibrium, then prisoner's dilemma) | "For a series, the Grimoire remembers the bible, the concepts and every past episode." |
| 4 | 0:35 | The Grimoire, plan | **Plan Next Episodes**, wait for the proposals, **Accept** each, then select episode 1 and click **Write 1 script** | "The planner proposes the next episodes in prerequisite order, and the writer adds the recap and teaser lines." |
| 5 | 0:50 | Episode log | Click **Stitch With My Files** on episode 1 | "Now I want my own footage in it." |
| 6 | 0:55 | The Stitching Room, step 1 | Drag in the clip, photos and music. Show a quality badge (low resolution or near-duplicate) | "Drop in clips, photos, music, even your own voice." |
| 7 | 1:05 | Stitching Room, plan | Run the plan and show the match board: each file next to a line. Pin one photo to a line with drag, or with the keyboard | "Each file is matched to a line, and you can pin it yourself." |
| 8 | 1:15 | Recommendations | Refuse one "not needed" drop, approve one over-length cut. Point at the Fit Meter going under 60 s | "It recommends what to drop or cut, and changes nothing until you approve. Nothing is deleted." |
| 9 | 1:30 | **Find in Boneyard** on an empty line | Search "chess board", then show the licence badge, the author and the commercial-safe switch on a result. Click **Use** | "Missing a shot? The Boneyard searches NASA, the Smithsonian, Wikimedia, Openverse and more, keeps the licence and credit, and refuses unclear licences." |
| 10 | 1:45 | Step 5, Ghost Critic | Show the timeline of cold spots. Apply one fix (shorten the hold or split the scene), then Undo, then apply it again | "Before rendering, the Ghost Critic forecasts where viewers drop off. One click fixes it, one click undoes it. It's a heuristic, and it says so." |
| 11 | 2:00 | Operating Table, then the Status Pill | Click **Render**, then cut to the finished render: "It's alive!" lightning | "Render." |
| 12 | 2:05 | Dracula's Vault | Play 5 s of the episode in the phone bezel. Open its description and scroll to the **Credits:** block | "Captions, music ducking, a thumbnail, and credits written into the description." |
| 13 | 2:15 | The Grimoire, episode log | Episode 1 now shows **rendered** | "The series log updates itself, so episode two builds on episode one." |
| 14 | 2:20 | The Apothecary > System | Toggle Haunted effects off, then on | "The Halloween effects are flash-limited, respect reduced motion and switch off in one click." |
| 15 | 2:25 | Kiro: `.kiro/specs/` | Open `cold-spot-detector/requirements.md`, then its `tasks.md` with the R and AC references | "Built with Kiro: every feature started as a spec, with numbered requirements and tasks." |
| 16 | 2:35 | Kiro: `.kiro/hooks/` | Save a project's `script.json` in Kiro and show the `asset-validation` hook output. Open `secret-guard.json` | "Hooks check licences on every save, run the right tests, and block a commit that contains a key." |
| 17 | 2:45 | Kiro chat | Ask: "Use the videofactory MCP tools: what did the game theory series cover, and check cold spots on episode 1." Show the `series_memory` and `coldspots` tool calls | "Our own MCP server gives the agent the studio's memory and its critic." |
| 18 | 2:55 | The pitch Short's last frame | Hold on "Built with Kiro" | "VideoFactory. Stitch your next Short tonight." |

## Pitch Short narration

This is what was pasted into **The Laboratory > From Script** to make the pitch Short (style `lemo_shadow_puppet`, 9:16, mood dramatic, 58 s target, grounding off). It is 154 words and renders to 58.8 s.

> Every faceless Shorts creator hits the same wall: ten tools, stock sites with murky licences, and an edit that still runs ninety seconds long.
> VideoFactory is one studio that stitches it all together.
> Type an idea or paste your own script, then pick a look, from clean explainers to woodcut, newsreel and shadow puppet films.
> Got your own clips, photos, music or voice? Drop them in. The Stitching Room matches each file to a line, flags what you don't need, and cuts only what you approve, to sixty seconds or less.
> Missing a shot? The Boneyard searches NASA, the Smithsonian, Wikimedia and Openverse, and keeps every licence and credit.
> Planning a series? The library remembers your concepts and past episodes, so episode two builds on episode one.
> Before you render, the Ghost Critic finds the cold spots where viewers drop off.
> Built with Kiro, from specs to hooks. VideoFactory. Stitch your next Short tonight.

## Visuals changed on the Operating Table before rendering

| Scene | Visual |
| --- | --- |
| 2 | flow "One studio": idea or script, pick a look, voice + music, render |
| 7 | timeline "Series memory": Ep 1 payoff matrix, Ep 2 Nash equilibrium, Ep 3 prisoner's dilemma |
| 8 | diagram "Ghost Critic": pacing dip, long scene, filler line, one-click fix |
| 9 | diagram "Built with Kiro": specs, steering, hooks, MCP |

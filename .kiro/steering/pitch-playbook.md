---
inclusion: manual
---
# Pitch playbook (run as /pitch-playbook)

Use this to remake the pitch Short or a demo video with the product itself.

1. Start a test server (`ui\server.py --port 8786 --no-browser`), or use 8771. Never use 8765.
2. Create, From Script: paste the narration from `docs/DEMO_SCRIPT.md` ("Pitch Short narration").
   - Style: a Lemo-Opuscar look, `lemo_shadow_puppet` for Kiroween.
   - Settings: 9:16, mood dramatic, length 58 s, grounding off.
   - Keep it at about 150 words: Andrew at +5% reads that in about 58 s.
3. Open the script on the Operating Table. Replace any visual whose items read like drawing notes ("arrow to gear") with concrete flow, timeline or diagram items. Save.
4. Before rendering, ask the `videofactory` MCP server for `coldspots` and `check_assets` on the slug.
5. Render, one at a time. Then run `probe_video`: it must show H.264, AAC and 60 s or less.
6. Build a contact sheet (`ffmpeg -i <mp4> -vf "fps=1/7,scale=270:480,tile=4x2" -frames:v 1 sheet.jpg`) and look at it before sharing: no clipped words, nothing in the bottom 22% or the right 15% except the captions.
7. Note the MP4 path and duration in the lane report.

## 16:9 YouTube version (2:30-2:50)

Slug `videofactory-pitch-yt`, `news_breakdown`, 1920x1080, about 390 words in 30 one-paragraph scenes (Andrew reads it in about 2:30). Narration, scene table and reproduction steps are in `docs/PITCH_SCRIPT.md`; `scripts/pitch_capture.py media` then `project` builds it. Music is the synthesized own bed only. One render, nothing else heavy in parallel; validate with ffprobe and a full decode, hard limit under 3:00.

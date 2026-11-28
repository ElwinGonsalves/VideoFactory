# Credits

VideoFactory stands on the projects, data and services below. Licences are the upstream ones as we know them; check the linked page before redistributing.

## Python libraries (requirements*.txt)

| Name | Licence | Use in VideoFactory |
|---|---|---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | Download reference videos for "learn from a link" |
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | BSD-3-Clause | Scene cuts in the analyzer |
| [opencv-python-headless](https://github.com/opencv/opencv-python) | Apache-2.0 (wheel bundles LGPL FFmpeg) | Frame analysis |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | Local captions and transcripts |
| [edge-tts](https://github.com/rany2/edge-tts) | LGPL-3.0 | Default narration voices |
| [pydub](https://github.com/jiaaro/pydub) | MIT | Audio mixing |
| [requests](https://github.com/psf/requests) | Apache-2.0 | HTTP calls to APIs and vault sources |
| [PyYAML](https://github.com/yaml/pyyaml) | MIT | Scheduler and config files |
| [APScheduler](https://github.com/agronholm/apscheduler) | MIT | Scheduled generation and uploads |
| [tzdata](https://github.com/python/tzdata) | Apache-2.0 | Time zones for the scheduler |
| [SoundFile](https://github.com/bastibe/python-soundfile) | BSD-3-Clause | Reading and writing audio |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause | Audio and image maths |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU (HPND) | Thumbnails and images |
| [FastAPI](https://github.com/fastapi/fastapi) | MIT | Web UI backend |
| [Uvicorn](https://github.com/encode/uvicorn) | BSD-3-Clause | ASGI server |
| [python-multipart](https://github.com/Kludex/python-multipart) | Apache-2.0 | File uploads |
| [openpyxl](https://foss.heptapod.net/openpyxl/openpyxl) | MIT | Batch spreadsheets |
| [google-api-python-client](https://github.com/googleapis/google-api-python-client) | Apache-2.0 | YouTube upload API |
| [google-auth-oauthlib](https://github.com/googleapis/google-auth-library-python-oauthlib) | Apache-2.0 | YouTube OAuth |
| [Ruff](https://github.com/astral-sh/ruff) | MIT | Linting (dev) |
| [pytest](https://github.com/pytest-dev/pytest) | MIT | Tests (dev) |
| [HTTPX](https://github.com/encode/httpx) | BSD-3-Clause | Test client (dev) |
| [Hypothesis](https://github.com/HypothesisWorks/hypothesis) | MPL-2.0 | Property-based tests (dev) |
| [Kokoro](https://github.com/hexgrad/kokoro) | Apache-2.0 | Optional local GPU voices |
| [handanim](https://github.com/subroy13/handanim) | MIT | Optional hand-drawn animation engine |
| [Manim](https://github.com/ManimCommunity/manim) | MIT | Optional math/diagram animation engine |
| [nvidia-cublas-cu12, nvidia-cudnn-cu12](https://pypi.org/project/nvidia-cudnn-cu12/) | NVIDIA proprietary licence | Optional GPU runtime for faster-whisper |

## Node packages

| Name | Licence | Use |
|---|---|---|
| [React](https://github.com/facebook/react) / react-dom | MIT | Web UI (`frontend/`) and video scenes (`studio/`) |
| [Framer Motion](https://github.com/motiondivision/motion) | MIT | UI animation |
| [lucide-react](https://github.com/lucide-icons/lucide) | ISC | Icons |
| [Vite](https://github.com/vitejs/vite), [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react) | MIT | UI build |
| [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss), @tailwindcss/vite | MIT | UI styling |
| [TypeScript](https://github.com/microsoft/TypeScript), @types/* | Apache-2.0 / MIT | Type checks |
| [Remotion](https://github.com/remotion-dev/remotion) (`remotion`, `@remotion/bundler`, `@remotion/cli`, `@remotion/renderer`) | Remotion License (see below) | Main video renderer |
| [d3-geo](https://github.com/d3/d3-geo) | ISC | Map projections |
| [Rough.js](https://github.com/rough-stuff/rough) | MIT | Hand-drawn look |

## Engines and cloned repositories

| Name | Link | Licence | Use |
|---|---|---|---|
| OpenMontage | [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | see repo | Cloned by bootstrap; composition engine |
| Explainroo | [vincentsch/explainroo](https://github.com/vincentsch/explainroo) | see repo | Cloned by bootstrap; explainer engine |
| clipsmith (clipper) | [AbdulSamad94/clipsmith](https://github.com/AbdulSamad94/clipsmith) | see repo | Cloned by bootstrap; clipping engine |
| Lemo-Opuscar | [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) | MIT code, CC BY-NC 4.0 docs | Cloned by bootstrap; style renderer. Credit: Lemo-Opuscar by Lemomo (LemoLab) |
| social-auto-upload | [dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload) | see repo | Cloned by bootstrap; cookie-based uploads |
| short-video-maker | [gyoridavid/short-video-maker](https://github.com/gyoridavid/short-video-maker) | see repo | Source of the seeded mood music (`scripts/seed_music.py`) |
| claude-code-video-toolkit | [digitalsamba/claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) | see `studio/LICENSE-claude-code-video-toolkit` | Studio scene components |
| Agent skill packs | `scripts/install_skills.py` REPOS | MIT per pack (`.agent/skills/*/LICENSE`) | Skills for the Kiro agent. `lemo-opuscar` and `skills` are not committed (see below) |

## System tools

| Name | Link | Licence | Use |
|---|---|---|---|
| FFmpeg | [ffmpeg.org](https://ffmpeg.org) | LGPL/GPL (build dependent) | Encoding, mixing, loudness |
| Chromium via Playwright | [playwright.dev](https://playwright.dev) | Apache-2.0 / BSD | Remotion rendering, UI audits |
| Node.js | [nodejs.org](https://nodejs.org) | MIT | Runs UI and Remotion |
| yt-dlp | [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | Link downloads |

## Fonts (`frontend/src/fonts`)

| Font | Licence | Use |
|---|---|---|
| [Big Shoulders](https://github.com/xotypeco/big_shoulders) | SIL OFL 1.1 (`BigShoulders-OFL.txt`) | UI headings |
| [Work Sans](https://github.com/weiweihuanghuang/Work-Sans) | SIL OFL 1.1 (`WorkSans-OFL.txt`) | UI body |
| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) | SIL OFL 1.1 (`JetBrainsMono-OFL.txt`) | Code and numbers |

## Data and media sources (vault, see `docs/VAULT_SOURCES.md`)

| Source | Link | Terms | Use |
|---|---|---|---|
| Openverse | [openverse.org](https://openverse.org) | Per item (CC) | Image/audio search |
| Wikimedia Commons | [commons.wikimedia.org](https://commons.wikimedia.org) | Per item (CC, PD) | Footage and images |
| NASA | [images.nasa.gov](https://images.nasa.gov) | Mostly public domain; no logos or endorsement | Space footage |
| Smithsonian Open Access | [si.edu/openaccess](https://www.si.edu/openaccess) | CC0 | Images |
| Library of Congress | [loc.gov](https://www.loc.gov) | Per item | Archive images |
| Internet Archive | [archive.org](https://archive.org) | Per item | Footage, music fallback |
| Pixabay | [pixabay.com](https://pixabay.com/service/license-summary/) | Pixabay Content Licence | Stock media |
| Freesound | [freesound.org](https://freesound.org) | Per item (CC0/CC BY); free API is non-commercial | Sound effects |
| Our World in Data | [ourworldindata.org](https://ourworldindata.org) | CC BY 4.0 | Chart data |
| World Bank Open Data | [data.worldbank.org](https://data.worldbank.org) | CC BY 4.0 | Chart data |
| Natural Earth | [naturalearthdata.com](https://www.naturalearthdata.com) | Public domain | Map shapes |

## APIs and voices

| Service | Link | Terms | Use |
|---|---|---|---|
| Google Gemini | [ai.google.dev](https://ai.google.dev) | Gemini API terms | Default writing model (free tier) |
| Groq | [groq.com](https://groq.com) | Groq terms | Fallback writing model |
| OpenRouter | [openrouter.ai](https://openrouter.ai) | OpenRouter terms | Fallback free models |
| Ollama | [ollama.com](https://ollama.com) | MIT (runtime); model licences vary | Offline writing |
| Edge-TTS | [rany2/edge-tts](https://github.com/rany2/edge-tts) | Unofficial Microsoft endpoint | Default voices |
| Kokoro | [hexgrad/kokoro](https://github.com/hexgrad/kokoro) | Apache-2.0 | Local voices |

## Needs attention for a public release

- **Lemo-Opuscar:** code is MIT, the style docs are CC BY-NC 4.0 and are read at runtime from the gitignored clone (`engines/lemo_opuscar`). A commercial service needs LemoLab's licence. Credit "Lemo-Opuscar by Lemomo (LemoLab)".
- **Remotion:** free for individuals and companies of up to 3 people. Larger companies need a paid company licence.
- **Freesound:** the free API is for non-commercial use.
- **short-video-maker music:** tracks come from the YouTube Audio Library, so YouTube's terms apply, not CC0.
- **Edge-TTS:** it calls an unofficial Microsoft endpoint that can change or be blocked.
- **Pixabay and NASA:** no logos, no implied endorsement.
- **CC BY-SA:** remixed Wikimedia/Openverse items with share-alike carry that licence into the output.
- **social-auto-upload, OpenMontage, Explainroo, clipsmith, short-video-maker:** licence not verified here; they are cloned at install time and not redistributed in this repo.
- **GPL/LGPL:** edge-tts (LGPL-3.0) and FFmpeg builds (LGPL/GPL) are used as separate tools or libraries, not modified.
- **Agent skills:** `.agent/skills/lemo-opuscar` (CC BY-NC docs) and `.agent/skills/skills` (remotion-dev/skills, no LICENSE in the copy) were untracked and gitignored. `python scripts/install_skills.py` recreates them locally. The other ten packs carry an MIT LICENSE and stay committed.
- **NVIDIA CUDA wheels:** proprietary licence, installed only for the optional GPU path.

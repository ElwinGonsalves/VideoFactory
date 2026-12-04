# Deploying the judge demo

Limits below were checked on 2026-11-29 against the linked official pages. Terms change, so re-check before you rely on them.
**Live:** https://elwing010-videofactory.hf.space (Space `ElwinG010/VideoFactory`, Docker SDK, CPU Basic). The image is built by Hugging Face from this repo's `Dockerfile`; Docker is not needed locally. Server packages are pinned in `requirements.txt` because an unpinned FastAPI with a newer `opentelemetry-api` crashed every request on the first build.

## 1. What judges get

- A URL, plus an access code you put in the private Devpost field.
- Judge Demo Mode (`VF_DEMO_MODE=1`): access-code gate, keys set on the server only, publishing and platform logins off, per-visitor job limit (6/hour), one render at a time, videos up to 60 s, uploads up to 50 MB.
- Needs one language-model key on the server (for example `GROQ_API_KEY` or `GEMINI_API_KEY`). Everything else is optional.

## 2. Hugging Face Space

**Read this first:** the Spaces overview says Docker Spaces run on compute and need a paid plan to create (PRO for personal accounts). Only Static Spaces and up to two ZeroGPU Gradio Spaces are free for a free account. [Spaces overview](https://huggingface.co/docs/hub/spaces-overview). If you have no paid plan, use the Cloudflare Tunnel fallback in section 4. The CPU Basic hardware itself has no hourly cost.

Steps:

1. Create a Space at https://huggingface.co/new-space: SDK **Docker**, hardware **CPU Basic**, visibility **Public**.
2. Push the code, with the Space README swapped in:
   ```sh
   git clone https://huggingface.co/spaces/<user>/<space> hf-space
   git -C <repo> archive integration | tar -x -C hf-space
   cp hf-space/deploy/huggingface/README.md hf-space/README.md
   cd hf-space && git add -A && git commit -m "deploy" && git push
   ```
3. In **Settings > Variables and secrets** add Secrets `VF_DEMO_CODE` and `GROQ_API_KEY` (or `GEMINI_API_KEY`, plus any optional vault keys from `.env.example`). Variables (not secret) are optional: `VF_DEMO_MAX_SEC`, `VF_DEMO_JOBS_PER_HOUR`, `VF_DEMO_MAX_UPLOAD_MB`. Docker Spaces get both as environment variables at runtime. [Docker Spaces](https://huggingface.co/docs/hub/spaces-sdks-docker).
4. Each push rebuilds and restarts the Space. The first build installs Python, Node, Remotion and engine clones, so expect a long build (not measured). Watch **Logs** on the Space page. Restart from the Space menu or **Settings**.
5. Give judges the direct URL `https://<user>-<space>.hf.space`. The app sends `X-Frame-Options: DENY`, so the huggingface.co page that embeds it will not show it.

Limits from the docs:

- CPU Basic: 2 vCPU, 16 GB RAM, free. 50 GB disk, not persistent. [Spaces overview](https://huggingface.co/docs/hub/spaces-overview).
- Free hardware sleeps after about 48 hours of inactivity, and the next visitor restarts it. [Spaces GPUs, sleep time](https://huggingface.co/docs/hub/spaces-gpus#sleep-time).
- Disk is ephemeral: generated videos and projects vanish on restart. Persistence needs an attached Storage Bucket. [Disk usage](https://huggingface.co/docs/hub/spaces-storage).
- The container runs as user ID 1000, and the app must listen on `app_port` (7860). [Docker Spaces](https://huggingface.co/docs/hub/spaces-sdks-docker).
- Outbound requests go through ports 80, 443 and 8080 only. [Spaces overview](https://huggingface.co/docs/hub/spaces-overview).
- Generated media must follow Hugging Face's [content policy](https://huggingface.co/content-policy) and [terms of service](https://huggingface.co/terms-of-service).
- Remotion renders the videos. Its licence is free for individuals and small companies, and a Company License is needed for larger for-profit organisations. [Remotion licence](https://www.remotion.dev/docs/license/pricing).

## 3. Reading the result

Open the URL, enter the code, and write one short video. If the build fails, the Space Logs show the failing Dockerfile step.

## 4. Fallback: Cloudflare Tunnel from your PC

```powershell
$env:VF_DEMO_MODE='1'; $env:VF_DEMO_CODE='<code>'
.venv\Scripts\python ui\server.py --host 0.0.0.0 --port 8771 --no-browser
cloudflared tunnel --url http://127.0.0.1:8771
```

`cloudflared` prints a `https://<random>.trycloudflare.com` URL. Limits of a quick tunnel, from [Cloudflare's docs](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/):

- No uptime guarantee, and the URL stops working when you stop `cloudflared`.
- The hostname changes every time you start a tunnel.
- Up to 200 in-flight requests, more get a 429. (The app does not use Server-Sent Events, which quick tunnels do not support.)

Your PC must stay on and awake while judges test. For a stable hostname, create a named tunnel on a domain you own in Cloudflare: [Cloudflare Tunnel setup](https://developers.cloudflare.com/tunnel/get-started/).

## 5. Checklist before sharing the URL

- [ ] Open the URL in a private window: the login form shows, not the app.
- [ ] A wrong code is refused, the right code opens the app.
- [ ] Settings shows no key inputs, and Publish is disabled.
- [ ] Write one short script and render it once.
- [ ] The access code is in the private Devpost field, not in the repo.

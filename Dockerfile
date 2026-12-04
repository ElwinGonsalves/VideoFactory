# Hugging Face Docker Space (CPU). Not built locally: Docker is not installed on the dev machine; see docs/DEPLOY.md.
FROM python:3.11-slim-bookworm

# ffmpeg + git/curl for the pipeline, cairo/pango for manim (plus compilers and -dev headers: pycairo and manimpango build from source), and the shared libraries headless Chromium needs
# (Remotion renders with it; the lemo engine uses Playwright's).
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg git curl ca-certificates fonts-dejavu \
        libcairo2 libpango-1.0-0 libpangocairo-1.0-0 \
        build-essential pkg-config libcairo2-dev libpango1.0-dev \
        libnss3 libdbus-1-3 libatk1.0-0 libatk-bridge2.0-0 libasound2 libxrandr2 libxkbcommon0 \
        libxfixes3 libxcomposite1 libxdamage1 libgbm1 libcups2 \
    && rm -rf /var/lib/apt/lists/*

# Node 20 from the official image (no curl | bash).
COPY --from=node:20-bookworm-slim /usr/local/ /usr/local/

# Hugging Face runs the container as uid 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/app/.venv/bin:/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1 VF_DEMO_MODE=1
WORKDIR /home/user/app
COPY --chown=user . .

# No --gpu (CPU Space). --publisher installs the uploader so the engine is present; demo mode still blocks publishing.
RUN python scripts/bootstrap.py --python --studio --frontend --engines --publisher --music --assets \
    && cd studio && npx remotion browser ensure

# The Space's key is GROQ_API_KEY (Gemini stays in the fallback chain); config/ is not copied, so set it here.
RUN mkdir -p config && printf '%s' '{"llm": {"provider": "groq"}}' > config/settings.json
EXPOSE 7860
CMD [".venv/bin/python", "ui/server.py", "--host", "0.0.0.0", "--port", "7860", "--no-browser"]

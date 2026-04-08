FROM python:3.12-slim

# Prevent interactive prompts
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1

# ── Playwright Browser Setup ──────────────────────────────────────────────────
ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=0 \
    PLAYWRIGHT_BROWSERS_PATH=/home/user/.cache/ms-playwright

# ── Install system deps (as root) ─────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Network / utils
    wget gnupg curl ca-certificates unzip tzdata \
    # Playwright/Chromium dependencies (CRITICAL)
    libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
    libxkbcommon0 libxcomposite1 libxdamage1 libxrandr2 \
    libgbm1 libpango-1.0-0 libcairo2 libasound2 \
    libxfixes3 libxext6 libx11-6 libxrender1 \
    libfontconfig1 fonts-liberation \
    # Additional Chrome/Chromium deps
    libgtk-3-0 libdbus-glib-1-2 libxss1 libxi6 libxtst6 \
    libxcursor1 libxcomposite1 \
    # Python build tools
    build-essential gcc libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# ── Install Playwright and browsers as root ────────────────────────────────
RUN pip install --no-cache-dir playwright && \
    python -m playwright install chromium

# ── Non-root user (required by Hugging Face) ─────────────────────────────────
RUN useradd -m -u 1000 user && \
    mkdir -p /home/user/.local && \
    mkdir -p /home/user/.cache && \
    chown -R user:user /home/user

USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH

WORKDIR $HOME/app

# ── Python dependencies ───────────────────────────────────────────────────────
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ── Application source ────────────────────────────────────────────────────────
COPY --chown=user . .

# Hugging Face requires port 7860
EXPOSE 7860

# Start the API server on port 7860
CMD ["python", "main.py"]

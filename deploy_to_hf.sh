#!/bin/bash

# Hugging Face Deployment Script
# This script creates a new HF Space and pushes your project

set -e

# Configuration
HF_TOKEN="${HF_TOKEN:-}"
if [ -z "$HF_TOKEN" ]; then
    echo "❌ Error: HF_TOKEN environment variable not set"
    echo "Set it with: export HF_TOKEN='your_token_here'"
    exit 1
fi
SPACE_NAME="cloudflare-bypass-api"
SPACE_TYPE="docker"

echo "🚀 Starting Hugging Face Space deployment..."
echo ""

# Step 1: Install HF CLI if not already installed
echo "📦 Checking for huggingface-hub..."
if ! command -v huggingface-cli &> /dev/null; then
    echo "Installing huggingface-hub..."
    pip install huggingface-hub
fi

# Step 2: Login to Hugging Face
echo "🔐 Logging in to Hugging Face..."
huggingface-cli login --token "$HF_TOKEN" --add-to-git-credential

# Step 3: Get username
echo "👤 Getting your HF username..."
HF_USERNAME=$(python -c "from huggingface_hub import get_user_info; print(get_user_info(token='$HF_TOKEN').user_id)")
echo "Username: $HF_USERNAME"

# Step 4: Create the space
echo "🏗️  Creating new space: $SPACE_NAME..."
SPACE_URL="https://huggingface.co/spaces/$HF_USERNAME/$SPACE_NAME"

# Try to create space (may fail if it already exists, that's ok)
python << 'EOF'
from huggingface_hub import create_repo
import os

token = os.getenv("HF_TOKEN")
if not token:
    print("❌ Error: HF_TOKEN not set")
    exit(1)

username = "$HF_USERNAME"
space_name = "$SPACE_NAME"

try:
    repo_url = create_repo(
        repo_id=f"{username}/{space_name}",
        repo_type="space",
        space_sdk="docker",
        private=False,
        token=token,
        exist_ok=True
    )
    print(f"✅ Space ready: {repo_url}")
except Exception as e:
    print(f"⚠️  Space creation note: {e}")
EOF

# Step 5: Clone the space repo
echo "📥 Cloning space repository..."
REPO_DIR="$SPACE_NAME"
if [ -d "$REPO_DIR" ]; then
    echo "Directory already exists, updating..."
    cd "$REPO_DIR"
    git pull
else
    git clone "https://huggingface.co/spaces/$HF_USERNAME/$SPACE_NAME" "$REPO_DIR"
    cd "$REPO_DIR"
fi

# Step 6: Copy project files
echo "📋 Copying project files..."
cp ../main.py .
cp ../bot.py .
cp ../ultimate_scraper.py .
cp ../requirements.txt .
cp ../Dockerfile .
cp ../.dockerignore .
cp ../HF_DEPLOYMENT_FIXES.md .

# Create README if it doesn't exist
if [ ! -f "README.md" ]; then
    cat > README.md << 'READMEEOF'
# Cloudflare Bypass API

A 3-stage FastAPI service that bypasses Cloudflare protection mechanisms.

## Stages

1. **Stage 1** - curl_cffi (TLS fingerprint spoofing) - ~0.3-0.7s
2. **Stage 2** - Scrapling StealthyFetcher (HTTP/3 + Turnstile solver) - ~3-8s
3. **Stage 3** - cloudscraper (JS engine) - ~1-3s

## Usage

```bash
curl -X POST http://localhost:7860/scrape \
  -H "X-API-Key: my_secret_key_123" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

## Environment Variables

- `API_KEY` - API authentication key (default: my_secret_key_123)
- `PORT` - Server port (default: 7860)
- `ENABLE_STAGE4` - Enable browser automation (default: false)

## Health Check

```bash
curl http://localhost:7860/
```

See `HF_DEPLOYMENT_FIXES.md` for deployment details.
READMEEOF
fi

# Step 7: Commit and push
echo "📤 Committing and pushing to Hugging Face..."
git add .
git commit -m "Deploy Cloudflare Bypass API to HF Spaces" || echo "Nothing to commit"
git push

echo ""
echo "✅ Deployment complete!"
echo "🌐 Your space is live at: https://huggingface.co/spaces/$HF_USERNAME/$SPACE_NAME"
echo ""
echo "⚙️  Next steps:"
echo "1. Go to your space settings"
echo "2. Add secret: API_KEY = your_secret_key_123"
echo "3. Wait for the Docker build to complete (~5-10 minutes)"
echo "4. Test the API once it's running"

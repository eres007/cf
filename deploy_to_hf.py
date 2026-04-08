#!/usr/bin/env python3
"""
Hugging Face Space Deployment Script
Automates creating and deploying the Cloudflare Bypass API to HF Spaces
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def run_command(cmd, description=""):
    """Run a shell command and handle errors"""
    if description:
        print(f"\n{description}")
    print(f"$ {cmd}")
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        if result.returncode != 0:
            if result.stderr:
                print(result.stderr)
            return False
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    # Configuration
    HF_TOKEN = os.getenv('HF_TOKEN', '')
    if not HF_TOKEN:
        print("❌ Error: HF_TOKEN environment variable not set")
        print("Set it with: export HF_TOKEN='your_token_here'")
        sys.exit(1)
    
    SPACE_NAME = "cloudflare-bypass-api"
    
    print("🚀 Hugging Face Space Deployment")
    print("=" * 60)
    
    # Step 1: Install dependencies
    print("\n📦 Installing huggingface-hub...")
    run_command("pip install huggingface-hub", "Installing HF CLI...")
    
    # Step 2: Get username
    print("\n👤 Getting your Hugging Face username...")
    try:
        from huggingface_hub import HfApi
        api = HfApi(token=HF_TOKEN)
        user_info = api.whoami()
        hf_username = user_info["name"]
        print(f"✅ Username: {hf_username}")
    except Exception as e:
        print(f"❌ Failed to get username: {e}")
        print("Make sure your token is valid")
        sys.exit(1)
    
    # Step 3: Create space
    print(f"\n🏗️  Creating space: {SPACE_NAME}...")
    try:
        from huggingface_hub import create_repo
        repo_url = create_repo(
            repo_id=f"{hf_username}/{SPACE_NAME}",
            repo_type="space",
            space_sdk="docker",
            private=False,
            token=HF_TOKEN,
            exist_ok=True
        )
        print(f"✅ Space ready: {repo_url}")
    except Exception as e:
        print(f"⚠️  Space creation: {e}")
    
    # Step 4: Clone or update repo
    print(f"\n📥 Setting up repository...")
    repo_dir = SPACE_NAME
    repo_url = f"https://huggingface.co/spaces/{hf_username}/{SPACE_NAME}"
    
    if os.path.exists(repo_dir):
        print(f"Repository already exists, updating...")
        os.chdir(repo_dir)
        run_command("git pull", "Pulling latest changes...")
    else:
        run_command(f'git clone "{repo_url}" "{repo_dir}"', f"Cloning repository...")
        os.chdir(repo_dir)
    
    # Step 5: Copy project files
    print("\n📋 Copying project files...")
    files_to_copy = [
        "main.py",
        "bot.py",
        "ultimate_scraper.py",
        "requirements.txt",
        "Dockerfile",
        ".dockerignore",
        "HF_DEPLOYMENT_FIXES.md"
    ]
    
    for file in files_to_copy:
        src = f"../{file}"
        if os.path.exists(src):
            shutil.copy(src, file)
            print(f"  ✅ {file}")
        else:
            print(f"  ⚠️  {file} not found")
    
    # Step 6: Create README if needed
    if not os.path.exists("README.md"):
        print("\n📝 Creating README.md...")
        readme_content = """# Cloudflare Bypass API

A 3-stage FastAPI service that bypasses Cloudflare protection mechanisms.

## Stages

1. **Stage 1** - curl_cffi (TLS fingerprint spoofing) - ~0.3-0.7s
2. **Stage 2** - Scrapling StealthyFetcher (HTTP/3 + Turnstile solver) - ~3-8s
3. **Stage 3** - cloudscraper (JS engine) - ~1-3s

## Usage

```bash
curl -X POST https://YOUR_USERNAME-cloudflare-bypass-api.hf.space/scrape \\
  -H "X-API-Key: your_secret_key" \\
  -H "Content-Type: application/json" \\
  -d '{"url": "https://example.com"}'
```

## Environment Variables

- `API_KEY` - API authentication key (set in Space secrets)
- `PORT` - Server port (default: 7860)
- `ENABLE_STAGE4` - Enable browser automation (default: false)

## Health Check

```bash
curl https://YOUR_USERNAME-cloudflare-bypass-api.hf.space/
```

## Deployment

This space is deployed on Hugging Face Spaces with Docker.

See `HF_DEPLOYMENT_FIXES.md` for technical details.
"""
        with open("README.md", "w") as f:
            f.write(readme_content)
        print("  ✅ README.md created")
    
    # Step 7: Commit and push
    print("\n📤 Committing and pushing to Hugging Face...")
    run_command("git add .", "Staging files...")
    run_command(
        'git commit -m "Deploy Cloudflare Bypass API to HF Spaces"',
        "Committing changes..."
    )
    run_command("git push", "Pushing to Hugging Face...")
    
    # Step 8: Summary
    print("\n" + "=" * 60)
    print("✅ Deployment Complete!")
    print("=" * 60)
    print(f"\n🌐 Your space is live at:")
    print(f"   https://huggingface.co/spaces/{hf_username}/{SPACE_NAME}")
    print(f"\n⚙️  Next steps:")
    print(f"   1. Go to your space settings")
    print(f"   2. Add secret: API_KEY = your_secret_key_123")
    print(f"   3. Wait for Docker build (~5-10 minutes)")
    print(f"   4. Test the API once running")
    print(f"\n📝 API Endpoint:")
    print(f"   https://{hf_username}-{SPACE_NAME}.hf.space/scrape")
    print(f"\n💡 Test with:")
    print(f'   curl -X POST https://{hf_username}-{SPACE_NAME}.hf.space/ \\')
    print(f'     -H "X-API-Key: your_secret_key_123"')

if __name__ == "__main__":
    main()

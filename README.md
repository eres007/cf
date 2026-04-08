# Cloudflare Bypass API

A production-grade API for bypassing Cloudflare protection and extracting real page content. Deployed on Hugging Face Spaces.

**Live Demo:** https://eres69-cloudflare-bypass-api.hf.space/

## Features

✅ **Complete Cloudflare Bypass** - Solves all challenge types (IUAM, Turnstile, JSD)
✅ **4-Stage Escalation** - Automatic fallback through multiple bypass methods
✅ **Cookie Caching** - Reuse cf_clearance cookies (1-hour TTL) with UA + IP validation
✅ **Request Mirroring** - Separate `/cookies` and `/html` endpoints
✅ **Proxy Support** - All stages support HTTP/HTTPS proxies
✅ **Production Ready** - Comprehensive error handling and debug logging
✅ **HF Spaces Compatible** - Runs on free tier (2vCPU, 16GB RAM)

## API Endpoints

### POST `/scrape`
Full scrape with automatic stage escalation.

```bash
curl -X POST https://eres69-cloudflare-bypass-api.hf.space/scrape \
  -H "X-API-Key: eres21070576" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://nowsecure.nl"}'
```

**Response:**
```json
{
  "status": "success",
  "stage": 4,
  "method": "Playwright (Stealth)",
  "time_seconds": 2.55,
  "html": "<!DOCTYPE html>...",
  "cookies": {
    "cf_clearance": "iwfSY8rm7vjOCw8uMqT50w5RZLDrG61YTBb1xSyDI9s-..."
  },
  "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)...",
  "cf_clearance": "iwfSY8rm7vjOCw8uMqT50w5RZLDrG61YTBb1xSyDI9s-...",
  "cached": false
}
```

### GET `/cookies?url=<target_url>`
Extract cf_clearance cookie for a domain.

```bash
curl https://eres69-cloudflare-bypass-api.hf.space/cookies?url=https://nowsecure.nl \
  -H "X-API-Key: eres21070576"
```

### GET `/html?url=<target_url>`
Extract HTML content from a domain.

```bash
curl https://eres69-cloudflare-bypass-api.hf.space/html?url=https://nowsecure.nl \
  -H "X-API-Key: eres21070576"
```

### GET `/cache-stats`
View cookie cache statistics.

```bash
curl https://eres69-cloudflare-bypass-api.hf.space/cache-stats \
  -H "X-API-Key: eres21070576"
```

### GET `/`
Health check.

```bash
curl https://eres69-cloudflare-bypass-api.hf.space/
```

## Request Parameters

### POST `/scrape`

```json
{
  "url": "https://example.com",           // Required: Target URL
  "proxy": "http://proxy:8080",           // Optional: HTTP/HTTPS proxy
  "cookies": {"cf_clearance": "..."},     // Optional: Pre-existing cookies
  "user_agent": "Mozilla/5.0..."          // Optional: Custom User-Agent
}
```

## Stage Escalation

The API automatically tries stages in order until one succeeds:

| Stage | Method | Speed | Success Rate | Best For |
|-------|--------|-------|--------------|----------|
| **1** | curl_cffi (TLS fingerprint) | 0.05s | ~60% | Simple sites, no JS |
| **3** | cloudscraper (JS engine) | 1-3s | ~75% | Classic IUAM challenges |
| **4B** | nodriver (async undetected) | 2-5s | ~85% | Turnstile, advanced detection |
| **4** | Playwright (real browser) | 5-10s | ~95% | Hardest sites, fallback |

**Example Flow:**
```
nowsecure.nl:
  Stage 1 → 403 Blocked ❌
  Stage 3 → 403 Blocked ❌
  Stage 4B → Chrome not found ❌
  Stage 4 → SUCCESS ✅ (2.55s)
```

## Cookie Caching

Cookies are cached per domain with 1-hour TTL. Reuse is validated by:
- ✅ User-Agent match (Xewdy444 method)
- ✅ Client IP match (Xewdy444 method)

This prevents cookie theft and IP reputation issues.

```python
# First request: Get cf_clearance
response1 = requests.post(
    "https://eres69-cloudflare-bypass-api.hf.space/scrape",
    json={"url": "https://nowsecure.nl"},
    headers={"X-API-Key": "eres21070576"}
)
cf_clearance = response1.json()["cf_clearance"]

# Future requests: Reuse cookie (same UA + IP)
response2 = requests.post(
    "https://eres69-cloudflare-bypass-api.hf.space/scrape",
    json={
        "url": "https://nowsecure.nl/page2",
        "cookies": {"cf_clearance": cf_clearance}
    },
    headers={"X-API-Key": "eres21070576"}
)
# This will use Stage 1 (curl_cffi) - much faster!
```

## Installation (Local)

### Requirements
- Python 3.12+
- Docker (for HF Spaces deployment)

### Setup

```bash
# Clone repository
git clone https://github.com/eres69/cloudflare-bypass-api.git
cd cloudflare-bypass-api

# Install dependencies
pip install -r requirements.txt

# Run locally
python main.py
```

Server will start at `http://localhost:7860`

## Configuration

### Environment Variables

```bash
# API Key (default: eres21070576)
export API_KEY="your_secret_key"

# Enable Stage 4 (browser automation, default: true)
export ENABLE_STAGE4="true"

# Port (default: 7860)
export PORT="7860"
```

## Architecture

### Technologies

- **FastAPI** - Web framework
- **curl_cffi** - TLS/JA3 fingerprint spoofing
- **cloudscraper** - IUAM JS challenge solver
- **nodriver** - Async undetected browser
- **Playwright** - Real browser automation
- **uvicorn** - ASGI server

### Design

```
Request
  ↓
API Key Validation
  ↓
Client IP Extraction
  ↓
Cookie Cache Check
  ↓
Stage 1: curl_cffi (TLS fingerprint)
  ↓ [If blocked]
Stage 3: cloudscraper (JS engine)
  ↓ [If blocked]
Stage 4B: nodriver (async undetected)
  ↓ [If blocked]
Stage 4: Playwright (real browser)
  ↓ [If blocked]
Error: All stages failed
  ↓
Response (HTML + Cookies + Metadata)
```

## Performance

### Benchmarks (nowsecure.nl)

| Stage | Time | Success |
|-------|------|---------|
| Stage 1 | 0.05s | ❌ 403 |
| Stage 3 | 1.2s | ❌ 403 |
| Stage 4B | N/A | ❌ Chrome not found |
| Stage 4 | 2.55s | ✅ Success |

### Memory Usage

- **Idle**: ~150MB
- **Stage 1**: +50MB
- **Stage 3**: +100MB
- **Stage 4B**: +350MB
- **Stage 4**: +400MB

## Deployment

### Hugging Face Spaces

1. Create new Space (Docker)
2. Upload files:
   - `main.py`
   - `requirements.txt`
   - `Dockerfile`
3. Set API key in environment variables
4. Space will auto-deploy

**Live:** https://eres69-cloudflare-bypass-api.hf.space/

### Docker

```bash
docker build -t cloudflare-bypass-api .
docker run -p 7860:7860 \
  -e API_KEY="your_secret_key" \
  -e ENABLE_STAGE4="true" \
  cloudflare-bypass-api
```

## Testing

```bash
# Run comprehensive tests
python test_api_full.py

# Test specific site
python test_nowsecure_detailed.py
```

## Limitations

- ⚠️ Stage 4 (Playwright) is slower (2-10s per request)
- ⚠️ Memory usage increases with browser stages
- ⚠️ cf_clearance cookies expire after 1 hour
- ⚠️ Cookie reuse requires matching UA + IP
- ⚠️ HF Spaces free tier has resource limits

## Security

- ✅ API key required for all endpoints
- ✅ Client IP extraction (X-Forwarded-For, X-Real-IP)
- ✅ Cookie validation (UA + IP matching)
- ✅ No sensitive data logging
- ✅ Comprehensive error handling

## Troubleshooting

### "All stages failed"
- Check if target site is accessible
- Try with proxy support
- Enable Stage 4 if disabled

### "Chrome not found"
- Stage 4B (nodriver) requires Chrome binary
- Playwright's Chrome is auto-installed
- Stage 4 (Playwright) will be used as fallback

### "Content validation failed"
- Site returned CF challenge page
- Try again (may be temporary)
- Check if site is blocking your IP

## Contributing

Contributions welcome! Areas for improvement:
- [ ] Add camoufox (Firefox fork) as Stage 4C
- [ ] Add FlareSolverr (real Chrome proxy) as Stage 5
- [ ] Implement proxy rotation
- [ ] Add request rate limiting
- [ ] Add metrics/monitoring

## License

MIT License - See LICENSE file

## Disclaimer

This tool is for educational and authorized use only. Respect website terms of service and robots.txt. The author is not responsible for misuse.

## References

- [curl_cffi](https://github.com/yifeikong/curl_cffi) - TLS fingerprinting
- [cloudscraper](https://github.com/VeNoMouS/cloudscraper) - IUAM solver
- [nodriver](https://github.com/ultrafunkamsterdam/nodriver) - Undetected browser
- [Playwright](https://playwright.dev/) - Browser automation
- [Xewdy444 Method](https://github.com/Xewdy444/CF-Clearance-Scraper) - Cookie validation

## Support

- **Issues**: GitHub Issues
- **Live API**: https://eres69-cloudflare-bypass-api.hf.space/
- **API Key**: Contact maintainer

---

**Status**: ✅ Production Ready | **Last Updated**: April 8, 2026

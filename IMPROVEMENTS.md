# Cloudflare Bypass API - Improvements Summary

## Implemented Features (Based on sarperavci & Xewdy444 Methods)

### 1. **Request Mirroring (sarperavci method)**
- Added `/cookies` endpoint - Extract cf_clearance cookies for any domain
- Added `/html` endpoint - Extract HTML content from any domain
- Both endpoints automatically try all 4 stages to get the best result
- Returns stage used, time taken, and extracted data

### 2. **User Agent + IP Matching Validation (Xewdy444 method)**
- Updated `get_cached_cookies()` to validate both user_agent AND client_ip
- Added `get_client_ip()` function to extract client IP from request headers
  - Checks X-Forwarded-For (proxy chains)
  - Checks X-Real-IP (nginx)
  - Falls back to direct connection IP
- Updated `cache_cookies()` to store user_agent + client_ip with each cached cookie
- Updated `/scrape` endpoint to pass client IP and user_agent to cache functions
- **Critical**: cf_clearance cookies are now only reused if BOTH user_agent AND IP match

### 3. **Improved Cookie Caching**
- Cookies are now cached with:
  - Domain name
  - Timestamp (1-hour TTL)
  - User agent (for validation)
  - Client IP (for validation)
- Prevents cookie reuse across different clients/user agents
- Prevents IP reputation issues from cookie misuse

### 4. **New API Endpoints**

#### GET `/cookies?url=<target_url>`
Extract cf_clearance cookie for a domain
```json
{
  "status": "success",
  "stage": 1,
  "url": "https://example.com",
  "cookies": {"cf_clearance": "...", ...},
  "cf_clearance": "...",
  "user_agent": "Mozilla/5.0...",
  "time_seconds": 0.45
}
```

#### GET `/html?url=<target_url>`
Extract HTML content from a domain
```json
{
  "status": "success",
  "stage": 1,
  "url": "https://example.com",
  "html": "<html>...",
  "cookies": {"cf_clearance": "...", ...},
  "user_agent": "Mozilla/5.0...",
  "time_seconds": 0.45
}
```

#### GET `/cache-stats`
View cached domains and cache statistics
```json
{
  "cached_domains": 5,
  "domains": ["example.com", "test.com", ...],
  "cache_ttl_seconds": 3600
}
```

### 5. **Stage Escalation Logic**
- All endpoints automatically escalate through stages if previous stage fails
- Stage 1 (curl_cffi) → Stage 2 (Scrapling) → Stage 3 (cloudscraper) → Stage 4 (Playwright)
- Each stage validates content before returning (checks for CF block pages)

## How to Use

### Extract cf_clearance Cookie
```bash
curl -H "X-API-Key: eres21070576" \
  "https://eres69-cloudflare-bypass-api.hf.space/cookies?url=https://nowsecure.nl"
```

### Extract HTML Content
```bash
curl -H "X-API-Key: eres21070576" \
  "https://eres69-cloudflare-bypass-api.hf.space/html?url=https://nowsecure.nl"
```

### Full Scrape with All Data
```bash
curl -X POST -H "X-API-Key: eres21070576" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://nowsecure.nl"}' \
  "https://eres69-cloudflare-bypass-api.hf.space/scrape"
```

### Reuse cf_clearance Cookie
```bash
curl -X POST -H "X-API-Key: eres21070576" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://nowsecure.nl",
    "cookies": {"cf_clearance": "<extracted_cookie>"}
  }' \
  "https://eres69-cloudflare-bypass-api.hf.space/scrape"
```

## Key Improvements Over Previous Version

| Feature | Before | After |
|---------|--------|-------|
| Cookie Caching | Basic domain-only | Domain + UA + IP validation |
| Request Mirroring | Not available | `/cookies` and `/html` endpoints |
| Client IP Extraction | Not implemented | Full proxy header support |
| Cookie Reuse Safety | No validation | Strict UA + IP matching |
| Separate Endpoints | Only `/scrape` | `/scrape`, `/cookies`, `/html`, `/cache-stats` |

## Security Notes

- cf_clearance cookies are now tied to specific user agents and IPs
- Prevents cookie theft/reuse across different clients
- Validates content before returning (prevents CF block page false positives)
- All endpoints require API key authentication

## Files Modified

- `main.py` - Added new endpoints, improved cookie caching, client IP extraction
- No changes to `Dockerfile` or `requirements.txt` needed

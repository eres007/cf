# Browser/Automation Tools Analysis for HF Spaces

## Evaluation Criteria
- **HF Spaces Compatible**: Can run in Docker with 2vCPU + 16GB RAM
- **Memory Efficient**: Won't crash on limited resources
- **Maintenance**: Active development, not abandoned
- **Effectiveness**: Beats Cloudflare/Turnstile detection

---

## Tools Analysis

### 🟢 RECOMMENDED FOR INTEGRATION

#### 1. **FlareSolverr** (13.4k stars)
- **What**: Docker proxy that spins real Chrome to solve CF challenges
- **HF Spaces**: ✅ YES - Can run as sidecar service
- **Memory**: ~500MB-1GB per request (manageable)
- **Effectiveness**: Gold standard, handles hardest sites
- **Integration**: HTTP proxy - just forward requests
- **Downside**: Slower (real browser), but most reliable
- **Recommendation**: Add as Stage 5 (fallback for Stage 4 failures)

#### 2. **camoufox** (6.8k stars) - Firefox fork
- **What**: Firefox with C++-level fingerprint spoofing (canvas, WebGL, audio, hardware)
- **HF Spaces**: ✅ YES - Lighter than Chromium
- **Memory**: ~300-400MB (better than Chrome)
- **Effectiveness**: Top recommendation for 2026 for toughest targets
- **Integration**: Drop-in Playwright replacement (just change browser)
- **Downside**: Newer, less tested than Chrome
- **Recommendation**: Add as Stage 4B (alternative to Chromium)

#### 3. **patchright** (2.8k stars) - Undetected Playwright
- **What**: Undetected Playwright fork with active development
- **HF Spaces**: ✅ YES - Same as Playwright
- **Memory**: Same as Playwright (~400MB)
- **Effectiveness**: Specifically designed to beat Turnstile/CF
- **Integration**: Drop-in Playwright replacement
- **Downside**: TypeScript-based, need to wrap for Python
- **Recommendation**: Consider for Stage 4 replacement

#### 4. **nodriver** (ultrafunkamsterdam) - Async undetected
- **What**: Successor to undetected-chromedriver, async native stealth
- **HF Spaces**: ✅ YES - Async, lightweight
- **Memory**: ~350MB
- **Effectiveness**: Native stealth against Turnstile/CF
- **Integration**: Python async library
- **Downside**: Smaller community than undetected-chromedriver
- **Recommendation**: Add as Stage 4 alternative

---

## 🔴 NOT RECOMMENDED FOR HF SPACES

### Why These Won't Work:

1. **undetected-chromedriver** (12.5k stars)
   - ❌ Synchronous only (blocks event loop)
   - ❌ Older, less maintained
   - ❌ Conflicts with async FastAPI
   - ✅ Use `nodriver` instead (async successor)

2. **CloakBrowser** (1.2k stars)
   - ❌ Source-patched Chromium (huge binary)
   - ❌ Won't fit in HF Spaces container
   - ❌ Overkill for most sites

3. **zendriver** (1.2k stars)
   - ❌ Docker-only (can't run inside Docker)
   - ❌ Designed as separate service

4. **puppeteer-real-browser** (1.6k stars)
   - ❌ Node.js only (not Python)
   - ❌ Would need Node runtime

---

## Recommended Implementation Strategy

### Current Setup
```
Stage 1: curl_cffi (TLS fingerprint) - 0.05s
Stage 3: cloudscraper (JS engine) - 1-3s
Stage 4: Playwright (browser) - 5-10s
```

### Proposed Additions (Priority Order)

#### Priority 1: Add nodriver (Stage 4B)
```python
# Stage 4B: nodriver (async undetected browser)
# - Async-native (no thread pool needed)
# - Lighter stealth than Playwright
# - Faster than FlareSolverr
# - Try if Stage 4 (Playwright) fails
```

#### Priority 2: Add camoufox (Stage 4C)
```python
# Stage 4C: camoufox (Firefox with C++ fingerprinting)
# - Better canvas/WebGL spoofing
# - Lighter memory than Chrome
# - Try if Stage 4B (nodriver) fails
```

#### Priority 3: Add FlareSolverr (Stage 5)
```python
# Stage 5: FlareSolverr (real Chrome proxy)
# - Slowest but most reliable
# - Use only for hardest sites
# - Requires separate Docker service
```

---

## Implementation Complexity vs Effectiveness

```
Effectiveness ↑
    │
    │  FlareSolverr (Stage 5)
    │      ▲
    │      │
    │  camoufox (Stage 4C)
    │      ▲
    │      │
    │  nodriver (Stage 4B)
    │      ▲
    │      │
    │  Playwright (Stage 4)
    │      ▲
    │      │
    │  cloudscraper (Stage 3)
    │      ▲
    │      │
    │  curl_cffi (Stage 1)
    │
    └─────────────────────────→ Implementation Complexity
```

---

## Quick Start: Add nodriver (Easiest Win)

### Installation
```bash
pip install nodriver
```

### Code
```python
import nodriver

async def _stage4b_nodriver(url, proxy):
    """Stage 4B - nodriver (async undetected browser)"""
    try:
        print(f"[Stage 4B] Starting nodriver for {url}")
        
        browser = await nodriver.start(
            headless=True,
            proxy=proxy,
            disable_blink_features="AutomationControlled"
        )
        
        page = await browser.get(url)
        html = await page.get_content()
        cookies = await page.evaluate("document.cookie")
        
        await browser.stop()
        
        if has_valid_content(html):
            return {"html": html, "cookies": cookies, "user_agent": ""}
    except Exception as e:
        print(f"[Stage 4B] Error: {e}")
    
    return None
```

---

## Recommendation Summary

| Tool | Stars | Effort | Effectiveness | HF Spaces | Recommendation |
|------|-------|--------|----------------|-----------|-----------------|
| nodriver | N/A | ⭐ Low | ⭐⭐⭐⭐ | ✅ | **ADD FIRST** |
| camoufox | 6.8k | ⭐⭐ Medium | ⭐⭐⭐⭐⭐ | ✅ | Add second |
| FlareSolverr | 13.4k | ⭐⭐⭐ High | ⭐⭐⭐⭐⭐ | ✅ | Add as fallback |
| patchright | 2.8k | ⭐⭐⭐ High | ⭐⭐⭐⭐ | ⚠️ | TypeScript wrapper needed |
| undetected-chromedriver | 12.5k | ⭐⭐ Medium | ⭐⭐⭐ | ❌ | Use nodriver instead |
| CloakBrowser | 1.2k | ⭐⭐⭐⭐ Very High | ⭐⭐⭐⭐⭐ | ❌ | Too heavy |

---

## Next Steps

1. **Test nodriver** - Add as Stage 4B, test against nowsecure.nl
2. **If nodriver works** - Add camoufox as Stage 4C
3. **If both fail** - Consider FlareSolverr as Stage 5 (separate service)
4. **Monitor performance** - Track memory usage on HF Spaces

Want me to implement nodriver first?

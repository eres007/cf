import time
import asyncio
import os
from fastapi import FastAPI, HTTPException, Security, Request
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from curl_cffi import requests as curl_requests
import cloudscraper
from typing import Optional
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

app = FastAPI(title="3-Stage Cloudflare Bypass API")

API_KEY_SECRET = os.getenv("API_KEY", "eres21070576")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=True)
ENABLE_STAGE4 = os.getenv("ENABLE_STAGE4", "true").lower() == "true"

# Cookie cache by domain - stores cookies + user_agent + IP (like Xewdy444)
# Format: {domain: (timestamp, cookies, user_agent, client_ip)}
COOKIE_CACHE = {}
CACHE_TTL = 3600  # 1 hour

def get_domain(url: str) -> str:
    """Extract domain from URL"""
    return urlparse(url).netloc

def get_client_ip(request: Request) -> str:
    """Extract client IP from request headers (handles proxies)"""
    # Check X-Forwarded-For first (for proxies)
    if "x-forwarded-for" in request.headers:
        return request.headers["x-forwarded-for"].split(",")[0].strip()
    # Check X-Real-IP (nginx proxy)
    if "x-real-ip" in request.headers:
        return request.headers["x-real-ip"]
    # Fallback to direct connection
    return request.client.host if request.client else "unknown"

def get_cached_cookies(url: str, user_agent: str = None, client_ip: str = None) -> dict:
    """Get cached cookies for domain if user_agent and IP match (Xewdy444 method)"""
    domain = get_domain(url)
    if domain in COOKIE_CACHE:
        cached_time, cookies, cached_ua, cached_ip = COOKIE_CACHE[domain]
        
        # Check TTL
        if time.time() - cached_time > CACHE_TTL:
            del COOKIE_CACHE[domain]
            return {}
        
        # Check user agent match (critical for cf_clearance reuse)
        # Only validate if both are provided
        if user_agent and cached_ua and user_agent != cached_ua:
            print(f"[Cache] User agent mismatch for {domain}: {user_agent} != {cached_ua}")
            return {}
        
        # Check IP match (critical for cf_clearance reuse)
        # Only validate if both are provided
        if client_ip and cached_ip and client_ip != cached_ip:
            print(f"[Cache] IP mismatch for {domain}: {client_ip} != {cached_ip}")
            return {}
        
        print(f"[Cache] Using cached cookies for {domain}")
        return cookies
    
    return {}

def cache_cookies(url: str, cookies: dict, user_agent: str = None, client_ip: str = None):
    """Cache cookies with user_agent and IP (Xewdy444 method)"""
    domain = get_domain(url)
    COOKIE_CACHE[domain] = (time.time(), cookies, user_agent, client_ip)
    print(f"[Cache] Cached cookies for {domain} (UA: {user_agent}, IP: {client_ip})")

def verify_api_key(api_key: str = Security(api_key_header)):
    if api_key != API_KEY_SECRET:
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return api_key

# Thread pool so browser stages don't block the server event loop
# Reduced to 1 worker for HF Spaces memory constraints
executor = ThreadPoolExecutor(max_workers=1)

class ScrapeRequest(BaseModel):
    url: str
    proxy: Optional[str] = None
    cookies: Optional[dict] = None
    user_agent: Optional[str] = None

def is_blocked(text: str, status_code: int) -> bool:
    """Check if response is blocked by Cloudflare or WAF"""
    if status_code in [403, 503, 429, 502]:
        print(f"[Debug] Blocked by status code: {status_code}")
        return True
    
    blocked_indicators = [
        "Just a moment...",
        "cf-turnstile",
        "Enable JavaScript and cookies to continue",
        "Checking your browser",
        "cf_chl_opt",
        "Attention Required",
        "Challenge",
        "Access Denied",
        "403 Forbidden",
        "503 Service Unavailable",
        "Cloudflare",
        "Ray ID",
        "Sorry, you have been blocked"
    ]
    
    for indicator in blocked_indicators:
        if indicator in text:
            print(f"[Debug] Blocked by indicator: {indicator}")
            return True
    
    return False

def has_valid_content(text: str) -> bool:
    """Check if response has actual page content (not just CF block page)"""
    if not text or len(text) < 100:
        print(f"[Debug] Content too short: {len(text) if text else 0} bytes")
        return False
    
    # Check for common HTML elements that indicate real content
    has_title = "<title>" in text.lower()
    has_length = len(text) > 500
    
    # STRICT: Only reject if it's CLEARLY a CF challenge page
    # Don't reject just because it mentions "Cloudflare" or has cf-turnstile
    # (real pages can mention these)
    is_obvious_cf_challenge = (
        "Just a moment" in text and "Checking your browser" in text
    ) or (
        "cf-turnstile" in text and "Enable JavaScript and cookies" in text
    )
    
    print(f"[Debug] Content validation: has_title={has_title}, has_length={has_length}, is_obvious_cf_challenge={is_obvious_cf_challenge}, len={len(text)}")
    
    # Accept if it has title + length, UNLESS it's obviously a CF challenge
    return has_title and has_length and not is_obvious_cf_challenge

# ─────────────────────────────────────────────────────────
# STAGE 1 — curl_cffi  |  ~0.3-0.7s  |  ~5MB  |  ~60% win
# TLS/JA3/HTTP2 Chrome fingerprint spoof. Pure network layer.
# Wins on: most WAF-only CF sites, DDoS protection only sites
# ─────────────────────────────────────────────────────────
def _stage1(url, proxies, cookies, ua):
    try:
        print(f"[Stage 1] Starting for {url}")
        session = curl_requests.Session(impersonate="chrome120", proxies=proxies)
        if ua:
            session.headers.update({"User-Agent": ua})
            print(f"[Stage 1] Using User-Agent: {ua}")
        for k, v in (cookies or {}).items():
            session.cookies.set(k, v)
        
        print(f"[Stage 1] Sending GET request (timeout: 12s)...")
        r = session.get(url, timeout=12)
        print(f"[Stage 1] Got response: status={r.status_code}, content_length={len(r.text)}")
        
        # Check if blocked OR if content is invalid
        if is_blocked(r.text, r.status_code):
            print(f"[Stage 1] Response is blocked")
            return None
        
        if not has_valid_content(r.text):
            print(f"[Stage 1] Response content is invalid")
            return None
        
        print(f"[Stage 1] Success!")
        return {"html": r.text, "cookies": dict(r.cookies), "user_agent": ua or "chrome120"}
    except Exception as e:
        print(f"[Stage 1] Error for {url}: {type(e).__name__}: {str(e)[:150]}")
        import traceback
        print(f"[Stage 1] Traceback: {traceback.format_exc()[:200]}")
    return None

# ─────────────────────────────────────────────────────────
# STAGE 2 — Removed (Scrapling not available on HF)
# Use Stage 3 (cloudscraper) or Stage 4 (Playwright) instead
# ─────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────
# STAGE 3 — cloudscraper  |  ~1-3s  |  ~30MB  |  ~80% win
# Built-in JS engine solves IUAM v1/v2/v3 classic challenges
# Wins on: older CF protection, IUAM pages without Turnstile
# ─────────────────────────────────────────────────────────
def _stage3(url, proxies):
    try:
        print(f"[Stage 3] Starting for {url}")
        scraper = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "mobile": False}
        )
        print(f"[Stage 3] Scraper created")
        
        if proxies:
            scraper.proxies = proxies
            print(f"[Stage 3] Using proxies: {proxies}")
        
        print(f"[Stage 3] Sending GET request (timeout: 15s)...")
        r = scraper.get(url, timeout=15)
        print(f"[Stage 3] Got response: status={r.status_code}, content_length={len(r.text)}")
        
        # Check if blocked OR if content is invalid
        if is_blocked(r.text, r.status_code):
            print(f"[Stage 3] Response is blocked")
            return None
        
        if not has_valid_content(r.text):
            print(f"[Stage 3] Response content is invalid")
            return None
        
        print(f"[Stage 3] Success!")
        return {
            "html": r.text,
            "cookies": dict(r.cookies),
            "user_agent": scraper.headers.get("User-Agent", "")
        }
    except Exception as e:
        print(f"[Stage 3] Error for {url}: {type(e).__name__}: {str(e)[:150]}")
        import traceback
        print(f"[Stage 3] Traceback: {traceback.format_exc()[:200]}")
    return None

def _stage4(url, proxy):
    """Stage 4 - Playwright browser with stealth fingerprinting & sandbox disabled"""
    try:
        from playwright.sync_api import sync_playwright
        
        print(f"[Stage 4] Starting Playwright for {url}")
        
        with sync_playwright() as p:
            print("[Stage 4] Launching browser with --no-sandbox...")
            
            # Browser launch args with sandbox disabled (CRITICAL for HF)
            launch_args = [
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-gpu"
            ]
            
            browser = p.chromium.launch(
                headless=True,
                args=launch_args
            )
            print("[Stage 4] Browser launched successfully")
            
            print("[Stage 4] Creating context with stealth settings...")
            
            # Context options with proxy support
            context_opts = {
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "viewport": {"width": 1920, "height": 1080},
                "locale": "en-US",
                "timezone_id": "America/New_York"
            }
            
            # Add proxy if provided
            if proxy:
                context_opts["proxy"] = {"server": proxy}
                print(f"[Stage 4] Using proxy: {proxy}")
            
            context = browser.new_context(**context_opts)
            page = context.new_page()
            print("[Stage 4] Context and page created")
            
            # Inject stealth scripts
            stealth_js = """
            Object.defineProperty(navigator, 'webdriver', {
                get: () => false,
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5],
            });
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en'],
            });
            window.chrome = { runtime: {} };
            """
            
            page.add_init_script(stealth_js)
            print("[Stage 4] Stealth scripts injected")
            
            print(f"[Stage 4] Navigating to {url} (timeout: 20s, wait_until: load)...")
            # Use "load" instead of "networkidle" to avoid timeout on slow sites
            page.goto(url, wait_until="load", timeout=20000)
            print("[Stage 4] Page navigation completed")
            
            print("[Stage 4] Waiting for page to load...")
            page.wait_for_load_state("load")
            print("[Stage 4] Page load state confirmed")
            
            html = page.content()
            print(f"[Stage 4] Got HTML: {len(html)} bytes")
            cookies_list = context.cookies()
            cookies = {c["name"]: c["value"] for c in cookies_list}
            print(f"[Stage 4] Got {len(cookies)} cookies")
            user_agent = page.evaluate("navigator.userAgent")
            print(f"[Stage 4] User-Agent: {user_agent}")
            
            print(f"[Stage 4] Success! Got {len(html)} bytes, {len(cookies)} cookies")
            
            context.close()
            browser.close()
            print("[Stage 4] Browser closed")
            
            if has_valid_content(html):
                print("[Stage 4] Content validation passed")
                return {
                    "html": html,
                    "cookies": cookies,
                    "user_agent": user_agent,
                    "token": None
                }
            else:
                print("[Stage 4] Content validation failed")
                
    except Exception as e:
        print(f"[Stage 4] Error: {type(e).__name__}: {str(e)[:200]}")
        import traceback
        print(f"[Stage 4] Traceback: {traceback.format_exc()[:300]}")
    
    return None


# ─────────────────────────────────────────────────────────
# STAGE 4B — nodriver  |  ~2-5s  |  ~350MB  |  ~85% win
# Async undetected browser, native stealth against Turnstile/CF
# Wins on: Turnstile, advanced CF detection, bot detection
# ─────────────────────────────────────────────────────────
async def _stage4b_nodriver(url, proxy):
    """Stage 4B - nodriver (async undetected browser)"""
    try:
        import nodriver
        import os
        
        print(f"[Stage 4B] Starting nodriver for {url}")
        
        # Try to find Playwright's Chrome binary
        chrome_paths = [
            "/home/user/.cache/ms-playwright/chromium_headless_shell-1208/chrome",
            "/home/user/.cache/ms-playwright/chromium-1208/chrome",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            "/usr/bin/google-chrome",
        ]
        
        chrome_path = None
        for path in chrome_paths:
            if os.path.exists(path):
                chrome_path = path
                print(f"[Stage 4B] Found Chrome at: {chrome_path}")
                break
        
        if not chrome_path:
            print(f"[Stage 4B] Chrome not found in any expected location")
            print(f"[Stage 4B] Checked: {chrome_paths}")
            return None
        
        # Launch browser with stealth settings
        browser = await nodriver.start(
            headless=True,
            browser_executable_path=chrome_path,
            disable_blink_features="AutomationControlled",
            proxy=proxy if proxy else None
        )
        print("[Stage 4B] Browser launched successfully")
        
        # Navigate to URL
        print(f"[Stage 4B] Navigating to {url}...")
        tab = await browser.get(url, timeout=20)
        print("[Stage 4B] Page navigation completed")
        
        # Wait for page to load
        print("[Stage 4B] Waiting for page to load...")
        await tab.wait.load_event_fired()
        print("[Stage 4B] Page load state confirmed")
        
        # Get HTML content
        html = await tab.get_content()
        print(f"[Stage 4B] Got HTML: {len(html)} bytes")
        
        # Get cookies
        cookies_str = await tab.evaluate("document.cookie")
        cookies = {}
        if cookies_str:
            for cookie in cookies_str.split("; "):
                if "=" in cookie:
                    k, v = cookie.split("=", 1)
                    cookies[k.strip()] = v.strip()
        print(f"[Stage 4B] Got {len(cookies)} cookies")
        
        # Get user agent
        user_agent = await tab.evaluate("navigator.userAgent")
        print(f"[Stage 4B] User-Agent: {user_agent}")
        
        print(f"[Stage 4B] Success! Got {len(html)} bytes, {len(cookies)} cookies")
        
        await browser.stop()
        print("[Stage 4B] Browser stopped")
        
        if has_valid_content(html):
            print("[Stage 4B] Content validation passed")
            return {
                "html": html,
                "cookies": cookies,
                "user_agent": user_agent,
                "token": None
            }
        else:
            print("[Stage 4B] Content validation failed")
            
    except Exception as e:
        print(f"[Stage 4B] Error: {type(e).__name__}: {str(e)[:200]}")
        import traceback
        print(f"[Stage 4B] Traceback: {traceback.format_exc()[:300]}")
    
    return None


@app.get("/")
async def health_check():
    """Health check endpoint for Hugging Face Spaces"""
    return {"status": "ok", "service": "Cloudflare Bypass API"}

@app.get("/cache-stats")
async def cache_stats():
    """Get cookie cache statistics"""
    return {
        "cached_domains": len(COOKIE_CACHE),
        "domains": list(COOKIE_CACHE.keys()),
        "cache_ttl_seconds": CACHE_TTL
    }

@app.get("/cookies")
async def get_cookies(url: str, api_key: str = Security(verify_api_key)):
    """Extract cf_clearance cookie for a domain (sarperavci method)"""
    start = time.time()
    proxies = None
    loop = asyncio.get_running_loop()
    
    # Try all stages to get cf_clearance cookie
    result = await loop.run_in_executor(executor, _stage1, url, proxies, {}, None)
    if result:
        return {
            "status": "success",
            "stage": 1,
            "url": url,
            "cookies": result["cookies"],
            "cf_clearance": result["cookies"].get("cf_clearance"),
            "user_agent": result["user_agent"],
            "time_seconds": round(time.time() - start, 2)
        }
    
    result = await loop.run_in_executor(executor, _stage2, url, None)
    if result:
        return {
            "status": "success",
            "stage": 2,
            "url": url,
            "cookies": result["cookies"],
            "cf_clearance": result["cookies"].get("cf_clearance"),
            "user_agent": result["user_agent"],
            "time_seconds": round(time.time() - start, 2)
        }
    
    result = await loop.run_in_executor(executor, _stage3, url, proxies)
    if result:
        return {
            "status": "success",
            "stage": 3,
            "url": url,
            "cookies": result["cookies"],
            "cf_clearance": result["cookies"].get("cf_clearance"),
            "user_agent": result["user_agent"],
            "time_seconds": round(time.time() - start, 2)
        }
    
    if ENABLE_STAGE4:
        result = await loop.run_in_executor(executor, _stage4, url, None)
        if result:
            return {
                "status": "success",
                "stage": 4,
                "url": url,
                "cookies": result["cookies"],
                "cf_clearance": result["cookies"].get("cf_clearance"),
                "user_agent": result["user_agent"],
                "time_seconds": round(time.time() - start, 2)
            }
    
    raise HTTPException(status_code=503, detail="Failed to extract cookies from any stage")

@app.get("/html")
async def get_html(url: str, api_key: str = Security(verify_api_key)):
    """Extract HTML content from a URL (sarperavci method)"""
    start = time.time()
    proxies = None
    loop = asyncio.get_running_loop()
    
    # Try all stages to get HTML
    result = await loop.run_in_executor(executor, _stage1, url, proxies, {}, None)
    if result:
        return {
            "status": "success",
            "stage": 1,
            "url": url,
            "html": result["html"],
            "cookies": result["cookies"],
            "user_agent": result["user_agent"],
            "time_seconds": round(time.time() - start, 2)
        }
    
    result = await loop.run_in_executor(executor, _stage2, url, None)
    if result:
        return {
            "status": "success",
            "stage": 2,
            "url": url,
            "html": result["html"],
            "cookies": result["cookies"],
            "user_agent": result["user_agent"],
            "time_seconds": round(time.time() - start, 2)
        }
    
    result = await loop.run_in_executor(executor, _stage3, url, proxies)
    if result:
        return {
            "status": "success",
            "stage": 3,
            "url": url,
            "html": result["html"],
            "cookies": result["cookies"],
            "user_agent": result["user_agent"],
            "time_seconds": round(time.time() - start, 2)
        }
    
    if ENABLE_STAGE4:
        result = await loop.run_in_executor(executor, _stage4, url, None)
        if result:
            return {
                "status": "success",
                "stage": 4,
                "url": url,
                "html": result["html"][:50000],
                "cookies": result["cookies"],
                "user_agent": result["user_agent"],
                "time_seconds": round(time.time() - start, 2)
            }
    
    raise HTTPException(status_code=503, detail="Failed to fetch HTML from any stage")

@app.post("/scrape")
async def scrape(request_data: ScrapeRequest, request: Request, api_key: str = Security(verify_api_key)):
    start = time.time()
    print(f"\n[Scrape] Starting for {request_data.url}")
    proxies = {"http": request_data.proxy, "https": request_data.proxy} if request_data.proxy else None
    loop = asyncio.get_running_loop()
    
    # Extract client IP for cookie validation (Xewdy444 method)
    client_ip = get_client_ip(request)
    user_agent = request_data.user_agent or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    print(f"[Scrape] Client IP: {client_ip}, User-Agent: {user_agent[:50]}...")

    # Check for cached cookies first (with IP + UA validation)
    cached_cookies = get_cached_cookies(request_data.url, user_agent, client_ip)
    if cached_cookies and not request_data.cookies:
        request_data.cookies = cached_cookies
        print(f"[Cache] Using cached cookies for {get_domain(request_data.url)}")

    # Run all blocking IO in thread pool so server never freezes

    # Stage 1 — instant
    print(f"[Scrape] Trying Stage 1 (curl_cffi)...")
    result = await loop.run_in_executor(executor, _stage1, request_data.url, proxies, request_data.cookies, user_agent)
    if result:
        # Cache the cookies with IP + UA
        cache_cookies(request_data.url, result["cookies"], user_agent, client_ip)
        print(f"[Scrape] Stage 1 succeeded!")
        
        return {
            "status": "success", 
            "stage": 1, 
            "method": "curl_cffi",
            "time_seconds": round(time.time() - start, 2), 
            **result, 
            "token": None,
            "cf_clearance": result["cookies"].get("cf_clearance"),
            "cached": False
        }
    print(f"[Scrape] Stage 1 failed, trying Stage 3...")

    # Stage 3 — cloudscraper (Stage 2 removed - Scrapling not available on HF)
    print(f"[Scrape] Trying Stage 3 (cloudscraper)...")
    result = await loop.run_in_executor(executor, _stage3, request_data.url, proxies)
    if result:
        # Cache the cookies with IP + UA
        cache_cookies(request_data.url, result["cookies"], user_agent, client_ip)
        print(f"[Scrape] Stage 3 succeeded!")
        
        return {
            "status": "success", 
            "stage": 3, 
            "method": "cloudscraper",
            "time_seconds": round(time.time() - start, 2), 
            **result, 
            "token": None,
            "cf_clearance": result["cookies"].get("cf_clearance"),
            "cached": False
        }
    print(f"[Scrape] Stage 3 failed, trying Stage 4...")

    # Stage 4B — nodriver (async undetected browser) - TRY FIRST
    if ENABLE_STAGE4:
        print(f"[Scrape] Stage 4 is enabled, trying Stage 4B (nodriver) first...")
        try:
            result = await _stage4b_nodriver(request_data.url, request_data.proxy)
            if result:
                # Cache the cookies with IP + UA
                cache_cookies(request_data.url, result["cookies"], user_agent, client_ip)
                print(f"[Scrape] Stage 4B succeeded!")
                
                # Extract cf_clearance cookie for future use
                cf_clearance = result["cookies"].get("cf_clearance")
                
                return {
                    "status": "success", 
                    "stage": "4B", 
                    "method": "nodriver (Undetected)",
                    "time_seconds": round(time.time() - start, 2),
                    "html": result["html"][:10000],
                    "cookies": result["cookies"],
                    "user_agent": result["user_agent"],
                    "token": result["token"],
                    "cf_clearance": cf_clearance,
                    "cached": False,
                    "note": "Use cf_clearance cookie in future Stage 1 requests for this domain"
                }
            print(f"[Scrape] Stage 4B returned None, trying Stage 4 (Playwright)...")
        except Exception as e:
            print(f"[Scrape] Stage 4B exception: {type(e).__name__}: {str(e)[:150]}")
            print(f"[Scrape] Trying Stage 4 (Playwright) as fallback...")
        
        # Stage 4 — Playwright browser with stealth fingerprinting (FALLBACK)
        print(f"[Scrape] Trying Stage 4 (Playwright)...")
        try:
            result = await loop.run_in_executor(executor, _stage4, request_data.url, request_data.proxy)
            if result:
                # Cache the cookies with IP + UA
                cache_cookies(request_data.url, result["cookies"], user_agent, client_ip)
                print(f"[Scrape] Stage 4 succeeded!")
                
                # Extract cf_clearance cookie for future use
                cf_clearance = result["cookies"].get("cf_clearance")
                
                return {
                    "status": "success", 
                    "stage": 4, 
                    "method": "Playwright (Stealth)",
                    "time_seconds": round(time.time() - start, 2),
                    "html": result["html"][:10000],
                    "cookies": result["cookies"],
                    "user_agent": result["user_agent"],
                    "token": result["token"],
                    "cf_clearance": cf_clearance,
                    "cached": False,
                    "note": "Use cf_clearance cookie in future Stage 1 requests for this domain"
                }
            print(f"[Scrape] Stage 4 returned None")
        except Exception as e:
            print(f"[Scrape] Stage 4 exception: {type(e).__name__}: {str(e)[:150]}")
            import traceback
            print(f"[Scrape] Traceback: {traceback.format_exc()[:200]}")
    else:
        print(f"[Scrape] Stage 4 is disabled")
    
    print(f"[Scrape] All stages failed!")
    raise HTTPException(status_code=503, detail="All stages failed. Try enabling Stage 4 or check if the site is accessible.")


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "7860"))
    uvicorn.run(app, host="0.0.0.0", port=port)

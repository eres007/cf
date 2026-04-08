import sys, inspect
sys.stdout.reconfigure(encoding='utf-8')

# 1. Get the full fetch docstring / body
from scrapling.fetchers import StealthyFetcher
src = inspect.getsource(StealthyFetcher)
fetch_start = src.find("def fetch")
fetch_end   = src.find("\n    def ", fetch_start + 1)
print("=== fetch source ===")
print(src[fetch_start : fetch_end if fetch_end != -1 else fetch_start + 4000])

# 2. Response - check html_content, text, content, body
from scrapling.engines.toolbelt.custom import Response
r_src = inspect.getsource(Response)
print("\n=== Response - all def/self occurrences ===")
for line in r_src.splitlines():
    s = line.strip()
    if s.startswith("def ") or "self.text" in s or "self.content" in s \
       or "self.html" in s or "self.cookies" in s or "self.status" in s \
       or "self.body" in s or "@property" in s:
        print(" ", line.rstrip())

# 3. Selector - html_content property
from scrapling.selector import Selector
s_src = inspect.getsource(Selector)
print("\n=== Selector - html_content, text, body properties ===")
for keyword in ["def html_content", "def text", "def body", "def content"]:
    idx = s_src.find(keyword)
    if idx != -1:
        end = s_src.find("\n    def ", idx + 1)
        snippet = s_src[idx : end if end != -1 else idx + 300]
        print(f"\n[{keyword}]")
        print(snippet[:300])

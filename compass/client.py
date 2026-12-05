"""Coingecko HTTP client: disk cache, polite pacing, retry with backoff, call accounting."""
import hashlib, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path


class ApiError(RuntimeError):
    pass


class Client:
    def __init__(self, settings, cache_dir: Path, opener=urllib.request.urlopen, sleep=time.sleep):
        self.s = settings
        self.cache_dir = Path(cache_dir)
        self._open = opener
        self._sleep = sleep
        self.calls = 0          # network calls made
        self.cache_hits = 0
        self.retries = 0
        budget = getattr(settings, "budget", 0) or 0
        self.deadline = time.monotonic() + budget if budget else None   # hard stop for CI runners

    def _check_budget(self, path):
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise ApiError(f"time budget exhausted before {path}")

    def url(self, path, params=None):
        q = "?" + urllib.parse.urlencode(params) if params else ""
        return self.s.base_url + path + q

    def get(self, path, params=None, tries=6):
        url = self.url(path, params)
        cf = self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".json")
        if self.s.cache_ttl and cf.exists() and time.time() - cf.stat().st_mtime < self.s.cache_ttl:
            self.cache_hits += 1
            return json.loads(cf.read_text())
        wait, last = 20, None
        for _ in range(tries):
            self._check_budget(path)
            req = urllib.request.Request(url, headers={"accept": "application/json",
                                                       "user-agent": "sector-compass/1.0", **self.s.headers})
            try:
                with self._open(req, timeout=60) as r:
                    body = json.load(r)
                self.calls += 1
                if self.s.cache_ttl:
                    self.cache_dir.mkdir(parents=True, exist_ok=True)
                    cf.write_text(json.dumps(body))
                self._sleep(self.s.pause)
                return body
            except urllib.error.HTTPError as e:
                last = f"HTTP {e.code}"
                if e.code in (429, 500, 502, 503, 504):
                    ra = (e.headers or {}).get("Retry-After") if hasattr(e, "headers") else None
                    pause = int(ra) if ra and str(ra).isdigit() else wait
                    print(f"  {last} on {path}; retry in {pause}s", file=sys.stderr)
                    self.retries += 1
                    self._sleep(pause); wait = min(wait * 2, 120); continue
                raise ApiError(f"{last} on {path}") from e
            except (urllib.error.URLError, TimeoutError) as e:
                last = str(e); self._sleep(wait)
        raise ApiError(f"giving up on {path}: {last}")

    def markets(self, category):
        """All /coins/markets rows for a category (paged, 250 per page)."""
        out = []
        for page in range(1, self.s.max_pages + 1):
            rows = self.get("/coins/markets", {"vs_currency": "usd", "category": category, "order": "market_cap_desc",
                                               "per_page": 250, "page": page,
                                               "price_change_percentage": "24h,7d,30d"})
            out += rows
            if len(rows) < 250:
                break
        return out

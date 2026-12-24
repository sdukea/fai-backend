import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests

USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/sdukea/fai-backend)"
TIMEOUT_SECONDS = 10
DELAY_SECONDS = 0.5
RETRY_WAIT_SECONDS = 2
ALLOWED_PREFIX = "https://books.toscrape.com/"


class FetchError(Exception):
    pass


@dataclass
class Page:
    html: bytes
    fetched_at: str


def saved_at(path: Path) -> str:
    saved = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    return saved.strftime("%Y-%m-%dT%H:%M:%SZ")


class Fetcher:
    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.last_request = None
        self.pages_fetched = 0
        self.cache_hits = 0

    def request(self, url: str) -> requests.Response:
        if self.last_request is not None:
            time.sleep(max(0, self.last_request + DELAY_SECONDS - time.monotonic()))
        try:
            return self.session.get(url, timeout=TIMEOUT_SECONDS, allow_redirects=False)
        finally:
            self.last_request = time.monotonic()

    def download(self, url: str) -> bytes:
        for attempt in (1, 2):
            try:
                response = self.request(url)
            except (requests.Timeout, requests.ConnectionError) as exc:
                reason = type(exc).__name__
            else:
                if response.status_code == 200:
                    return response.content
                reason = f"HTTP {response.status_code}"
                if response.status_code < 500:
                    break
            if attempt == 1:
                print(f"RETRY {url} {reason}")
                time.sleep(RETRY_WAIT_SECONDS)
        raise FetchError(reason)

    def get(self, url: str, cache_name: str) -> Page:
        path = self.cache_dir / cache_name
        if path.exists():
            html = path.read_bytes()
            self.cache_hits += 1
            print(f"CACHE HIT {url} {len(html)} bytes")
            return Page(html, saved_at(path))
        if not url.startswith(ALLOWED_PREFIX):
            raise FetchError("outside the allowed site")
        html = self.download(url)
        self.pages_fetched += 1
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        partial.write_bytes(html)
        partial.replace(path)
        print(f"FETCH {url} {len(html)} bytes")
        return Page(html, saved_at(path))

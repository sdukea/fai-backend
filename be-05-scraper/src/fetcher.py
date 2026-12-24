import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests

USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/sdukea/fai-backend)"
TIMEOUT_SECONDS = 10
DELAY_SECONDS = 0.5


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

    def request(self, url: str) -> requests.Response:
        if self.last_request is not None:
            time.sleep(max(0, self.last_request + DELAY_SECONDS - time.monotonic()))
        try:
            return self.session.get(url, timeout=TIMEOUT_SECONDS, allow_redirects=False)
        finally:
            self.last_request = time.monotonic()

    def get(self, url: str, cache_name: str) -> Page:
        path = self.cache_dir / cache_name
        if path.exists():
            html = path.read_bytes()
            print(f"CACHE HIT {url} {len(html)} bytes")
            return Page(html, saved_at(path))
        response = self.request(url)
        if response.status_code != 200:
            raise FetchError(f"HTTP {response.status_code}")
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        partial.write_bytes(response.content)
        partial.replace(path)
        print(f"FETCH {url} {len(response.content)} bytes")
        return Page(response.content, saved_at(path))

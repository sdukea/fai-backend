from pathlib import Path

import requests

USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/sdukea/fai-backend)"
TIMEOUT_SECONDS = 10


class FetchError(Exception):
    pass


class Fetcher:
    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT

    def get(self, url: str, cache_name: str) -> bytes:
        path = self.cache_dir / cache_name
        if path.exists():
            html = path.read_bytes()
            print(f"CACHE HIT {url} {len(html)} bytes")
            return html
        response = self.session.get(url, timeout=TIMEOUT_SECONDS, allow_redirects=False)
        if response.status_code != 200:
            raise FetchError(f"HTTP {response.status_code}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
        print(f"FETCH {url} {len(response.content)} bytes")
        return response.content

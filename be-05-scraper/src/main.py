import json
from pathlib import Path
from urllib.parse import urlsplit

from fetcher import Fetcher
from parser import parse_book, parse_catalogue

ROOT = Path(__file__).resolve().parent.parent
START_URL = "https://books.toscrape.com/catalogue/page-1.html"
MAX_PAGES = 3


def discover(fetcher: Fetcher) -> list[tuple[str, str]]:
    found = []
    page_url = START_URL
    pages = 0
    while page_url and pages < MAX_PAGES:
        page = fetcher.get(page_url, f"catalogue-page-{pages + 1}.html")
        pages += 1
        books, next_url = parse_catalogue(page.html, page_url)
        found += [(book_url, page_url) for book_url in books]
        page_url = next_url
    sources = {}
    for book_url, source_page in found:
        sources.setdefault(book_url, source_page)
    print(f"catalogue_pages={pages} discovered={len(found)} unique_urls={len(sources)}")
    return list(sources.items())


def cache_name(book_url: str) -> str:
    return f"books/{urlsplit(book_url).path.split('/')[-2]}.html"


def collect(fetcher: Fetcher, book_url: str, source_page: str) -> dict:
    page = fetcher.get(book_url, cache_name(book_url))
    fields = parse_book(page.html)
    return {
        "title": fields["title"],
        "product_url": book_url,
        "price_text": fields["price_text"],
        "availability_text": fields["availability_text"],
        "rating_text": fields["rating_text"],
        "description": fields["description"],
        "source_page": source_page,
        "fetched_at": page.fetched_at,
    }


def main():
    fetcher = Fetcher(ROOT / "cache")
    records = [collect(fetcher, url, source) for url, source in discover(fetcher)]
    print(json.dumps(records[0], indent=2, ensure_ascii=False))
    print(f"detail_pages={len(records)}")


if __name__ == "__main__":
    main()

from pathlib import Path

from fetcher import Fetcher
from parser import parse_catalogue

ROOT = Path(__file__).resolve().parent.parent
START_URL = "https://books.toscrape.com/catalogue/page-1.html"
MAX_PAGES = 3


def discover(fetcher: Fetcher) -> list[tuple[str, str]]:
    found = []
    page_url = START_URL
    pages = 0
    while page_url and pages < MAX_PAGES:
        html = fetcher.get(page_url, f"catalogue-page-{pages + 1}.html")
        pages += 1
        books, next_url = parse_catalogue(html, page_url)
        found += [(book_url, page_url) for book_url in books]
        page_url = next_url
    sources = {}
    for book_url, source_page in found:
        sources.setdefault(book_url, source_page)
    print(f"catalogue_pages={pages} discovered={len(found)} unique_urls={len(sources)}")
    return list(sources.items())


def main():
    fetcher = Fetcher(ROOT / "cache")
    discover(fetcher)


if __name__ == "__main__":
    main()

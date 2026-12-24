import json
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import ValidationError

from fetcher import Fetcher
from parser import parse_book, parse_catalogue
from schema import Book, parse_price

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
        "price_gbp": parse_price(fields["price_text"]),
        "availability_text": fields["availability_text"],
        "rating_text": fields["rating_text"],
        "description": fields["description"],
        "source_page": source_page,
        "fetched_at": page.fetched_at,
    }


def validate(records: list[dict]) -> tuple[list[dict], list[dict]]:
    valid = {}
    invalid = []
    for record in records:
        try:
            book = Book.model_validate(record)
        except ValidationError as exc:
            reasons = [f"{'.'.join(map(str, error['loc']))}: {error['msg']}" for error in exc.errors()]
            invalid.append({"product_url": record["product_url"], "reasons": reasons, "record": record})
        else:
            valid[book.product_url] = book.model_dump(mode="json")
    return list(valid.values()), invalid


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    partial.replace(path)


def main():
    fetcher = Fetcher(ROOT / "cache")
    records = [collect(fetcher, url, source) for url, source in discover(fetcher)]
    valid, invalid = validate(records)
    write_json(ROOT / "output" / "books.json", valid)
    write_json(ROOT / "output" / "errors.json", invalid)
    print(f"detail_pages={len(records)} valid={len(valid)} invalid={len(invalid)}")


if __name__ == "__main__":
    main()

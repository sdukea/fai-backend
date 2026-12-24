import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import ValidationError

from fetcher import Fetcher
from parser import parse_book, parse_catalogue
from schema import Book, parse_price

ROOT = Path(__file__).resolve().parent.parent
START_URL = "https://books.toscrape.com/catalogue/page-1.html"
MAX_PAGES = 3


def log_failure(failures: list[dict], url: str, exc: Exception) -> None:
    reason = f"{type(exc).__name__}: {exc}"
    print(f"FAILED {url} {reason}")
    failures.append({"url": url, "reason": reason})


def discover(fetcher: Fetcher, failures: list[dict]) -> list[tuple[str, str]]:
    found = []
    page_url = START_URL
    pages = 0
    while page_url and pages < MAX_PAGES:
        try:
            page = fetcher.get(page_url, f"catalogue-page-{pages + 1}.html")
            books, next_url = parse_catalogue(page.html, page_url)
        except Exception as exc:
            log_failure(failures, page_url, exc)
            break
        pages += 1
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


def run(extra_urls: list[str], cache_dir: Path, output_dir: Path) -> dict:
    started_at = datetime.now(timezone.utc)
    clock = time.monotonic()
    fetcher = Fetcher(cache_dir)
    failures = []
    books = discover(fetcher, failures) + [(url, START_URL) for url in extra_urls]
    records = []
    for book_url, source_page in books:
        try:
            records.append(collect(fetcher, book_url, source_page))
        except Exception as exc:
            log_failure(failures, book_url, exc)
    valid, invalid = validate(records)
    report = {
        "started_at": started_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_seconds": round(time.monotonic() - clock, 2),
        "pages_fetched": fetcher.pages_fetched,
        "cache_hits": fetcher.cache_hits,
        "valid_records": len(valid),
        "invalid_records": len(invalid),
        "failed_pages": len(failures),
        "failures": failures,
    }
    if valid:
        write_json(output_dir / "books.json", valid)
    write_json(output_dir / "errors.json", invalid)
    write_json(output_dir / "run-report.json", report)
    return report


def main():
    options = argparse.ArgumentParser(description="Collect 60 books from books.toscrape.com")
    options.add_argument("--extra-url", action="append", default=[], help="add a book URL, for testing failures")
    args = options.parse_args()
    report = run(args.extra_url, ROOT / "cache", ROOT / "output")
    print(json.dumps(report, indent=2))
    if not report["valid_records"]:
        sys.exit("No valid records, books.json was not updated")


if __name__ == "__main__":
    main()

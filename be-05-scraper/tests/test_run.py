import json
import sys
from pathlib import Path
from types import SimpleNamespace

import fetcher
import main
import pytest
import requests

FIXTURES = Path(__file__).parent / "fixtures"
SITE = "https://books.toscrape.com/catalogue/"
FIRST = SITE + "first-book_1/index.html"
SECOND = SITE + "second-book_2/index.html"


def ok(name):
    return SimpleNamespace(status_code=200, content=(FIXTURES / name).read_bytes())


def status(code):
    return SimpleNamespace(status_code=code, content=b"")


@pytest.fixture
def site(monkeypatch):
    pages = {
        SITE + "page-1.html": [ok("catalogue.html")],
        SITE + "page-2.html": [SimpleNamespace(status_code=200, content=b"<html></html>")],
        FIRST: [ok("book.html")],
        SECOND: [ok("book-no-description.html")],
    }
    clock = SimpleNamespace(now=0.0, calls=[])

    def get(self, url, timeout, allow_redirects):
        clock.calls.append((url, clock.now, self.headers["User-Agent"], timeout))
        answers = pages[url]
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(requests.Session, "get", get)
    monkeypatch.setattr(fetcher.time, "monotonic", lambda: clock.now)
    monkeypatch.setattr(fetcher.time, "sleep", lambda seconds: setattr(clock, "now", clock.now + seconds))
    return SimpleNamespace(pages=pages, calls=clock.calls)


@pytest.fixture
def scrape(tmp_path):
    def go(*extra_urls):
        report = main.run(list(extra_urls), tmp_path / "cache", tmp_path / "output")
        books = tmp_path / "output" / "books.json"
        errors = json.loads((tmp_path / "output" / "errors.json").read_text(encoding="utf-8"))
        return report, json.loads(books.read_text(encoding="utf-8")) if books.exists() else None, errors

    return go


def urls(site):
    return [call[0] for call in site.calls]


def test_duplicate_links_are_stored_once(site, scrape):
    report, books, errors = scrape()
    assert [book["product_url"] for book in books] == [FIRST, SECOND]
    assert books[0]["price_gbp"] == 51.77
    assert books[1]["description"] is None
    assert errors == []
    assert report["pages_fetched"] == 4


def test_second_run_uses_only_the_cache_and_changes_nothing(site, scrape):
    _, first, _ = scrape()
    requests_made = len(site.calls)
    report, second, _ = scrape()
    assert second == first
    assert len(site.calls) == requests_made
    assert (report["pages_fetched"], report["cache_hits"]) == (0, 4)


def test_requests_are_polite(site, scrape):
    scrape()
    times = [call[1] for call in site.calls]
    assert all(later - earlier >= 0.5 for earlier, later in zip(times, times[1:]))
    assert all("github.com/sdukea/fai-backend" in call[2] and call[3] == 10 for call in site.calls)


@pytest.mark.parametrize("code", [403, 404])
def test_refused_or_missing_page_is_skipped_without_a_retry(site, scrape, code):
    site.pages[FIRST] = [status(code)]
    report, books, _ = scrape()
    assert urls(site).count(FIRST) == 1
    assert [book["product_url"] for book in books] == [SECOND]
    assert report["failures"] == [{"url": FIRST, "reason": f"FetchError: HTTP {code}"}]


@pytest.mark.parametrize("failure", [status(503), requests.Timeout(), requests.ConnectionError()])
def test_temporary_failure_is_retried_once(site, scrape, failure):
    site.pages[FIRST] = [failure, ok("book.html")]
    report, books, _ = scrape()
    assert urls(site).count(FIRST) == 2
    assert (len(books), report["failed_pages"]) == (2, 0)


def test_gives_up_after_one_retry(site, scrape):
    site.pages[FIRST] = [status(500)]
    report, _, _ = scrape()
    assert urls(site).count(FIRST) == 2
    assert report["failed_pages"] == 1


def test_invalid_record_goes_to_errors_with_reasons(site, scrape):
    site.pages[FIRST] = [ok("malformed.html")]
    report, books, errors = scrape()
    assert [book["product_url"] for book in books] == [SECOND]
    assert errors[0]["product_url"] == FIRST
    assert any(reason.startswith("price_gbp") for reason in errors[0]["reasons"])
    assert (report["valid_records"], report["invalid_records"], report["failed_pages"]) == (1, 1, 0)


def test_other_sites_are_never_requested(site, scrape):
    report, books, _ = scrape("https://example.com/catalogue/book_1/index.html")
    assert all(url.startswith(SITE) for url in urls(site))
    assert (len(books), report["failed_pages"]) == (2, 1)


def test_failed_run_keeps_the_previous_books(site, scrape, tmp_path):
    _, before, _ = scrape()
    for page in (tmp_path / "cache").rglob("*.html"):
        page.unlink()
    site.pages[SITE + "page-1.html"] = [status(500)]
    report, after, _ = scrape()
    assert report["valid_records"] == 0
    assert after == before


@pytest.mark.parametrize("valid, exits", [(60, False), (0, True)])
def test_command_exits_with_an_error_when_nothing_was_collected(monkeypatch, valid, exits):
    monkeypatch.setattr(sys, "argv", ["main.py", "--extra-url", FIRST])
    monkeypatch.setattr(main, "run", lambda extra_urls, *paths: {"valid_records": valid, "extra": extra_urls})
    if exits:
        with pytest.raises(SystemExit):
            main.main()
    else:
        main.main()

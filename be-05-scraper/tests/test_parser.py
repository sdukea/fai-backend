from pathlib import Path

import pytest
from parser import parse_book, parse_catalogue
from schema import parse_price

FIXTURES = Path(__file__).parent / "fixtures"
PAGE_URL = "https://books.toscrape.com/catalogue/page-1.html"


def fixture(name):
    return (FIXTURES / name).read_bytes()


def test_links_become_absolute():
    books, next_url = parse_catalogue(fixture("catalogue.html"), PAGE_URL)
    assert books[0] == "https://books.toscrape.com/catalogue/first-book_1/index.html"
    assert books[1] == "https://books.toscrape.com/catalogue/second-book_2/index.html"
    assert next_url == "https://books.toscrape.com/catalogue/page-2.html"


def test_last_page_has_no_next_link():
    assert parse_catalogue(b"<html></html>", PAGE_URL) == ([], None)


def test_book_fields_come_from_the_product_area_without_extra_whitespace():
    assert parse_book(fixture("book.html")) == {
        "title": "A Spaced Title",
        "price_text": "£51.77",
        "availability_text": "In stock (22 available)",
        "rating_text": "Three",
        "description": "A café story.",
    }


def test_missing_description_is_none():
    assert parse_book(fixture("book-no-description.html"))["description"] is None


def test_malformed_page_gives_empty_fields():
    assert set(parse_book(fixture("malformed.html")).values()) == {None}


@pytest.mark.parametrize(
    "text, price",
    [("£51.77", 51.77), ("£10", 10.0), ("$51.77", None), ("51.77", None), ("free", None), ("", None), (None, None)],
)
def test_price(text, price):
    assert parse_price(text) == price

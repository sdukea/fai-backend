from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag


def parse_catalogue(html: bytes, page_url: str) -> tuple[list[str], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    books = [urljoin(page_url, a["href"]) for a in soup.select("article.product_pod h3 a[href]")]
    next_link = soup.select_one("li.next a[href]")
    return books, urljoin(page_url, next_link["href"]) if next_link else None


def text_of(element: Tag | None) -> str | None:
    if element is None:
        return None
    return " ".join(element.get_text().split()) or None


def parse_book(html: bytes) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    rating = soup.select_one("article.product_page .product_main p.star-rating")
    rating_words = [name for name in rating["class"] if name != "star-rating"] if rating else []
    return {
        "title": text_of(soup.select_one("article.product_page .product_main h1")),
        "price_text": text_of(soup.select_one("article.product_page .product_main p.price_color")),
        "availability_text": text_of(soup.select_one("article.product_page .product_main p.availability")),
        "rating_text": rating_words[0] if rating_words else None,
        "description": text_of(soup.select_one("article.product_page #product_description + p")),
    }

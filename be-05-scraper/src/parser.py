from urllib.parse import urljoin

from bs4 import BeautifulSoup


def parse_catalogue(html: bytes, page_url: str) -> tuple[list[str], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    books = [urljoin(page_url, a["href"]) for a in soup.select("article.product_pod h3 a[href]")]
    next_link = soup.select_one("li.next a[href]")
    return books, urljoin(page_url, next_link["href"]) if next_link else None

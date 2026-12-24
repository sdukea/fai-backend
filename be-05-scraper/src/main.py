from pathlib import Path

from fetcher import Fetcher

ROOT = Path(__file__).resolve().parent.parent
START_URL = "https://books.toscrape.com/catalogue/page-1.html"


def main():
    fetcher = Fetcher(ROOT / "cache")
    fetcher.get(START_URL, "catalogue-page-1.html")


if __name__ == "__main__":
    main()

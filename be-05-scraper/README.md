# BE-05: The polite scraper

A small Python scraper that downloads three catalogue pages from a practice bookstore, visits all 60 book pages, and turns the HTML into clean, checked JSON. It goes slowly, says who it is, skips a broken page instead of crashing, and ends every run with a report. Week 5 of the FlyRank Backend AI Engineering track.

## Run it

You need Python 3.10+. No accounts or keys.

```bash
cd be-05-scraper
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/main.py
```

The first run takes about a minute because it waits between requests. After that, pages come from `cache/` and a run takes under a second. Delete `cache/` to collect everything again.

It writes three files, and this repo includes a sample of each:

| File | What's in it |
|------|--------------|
| [`output/books.json`](output/books.json) | The 60 valid records |
| [`output/errors.json`](output/errors.json) | Records that failed the schema check, with the reasons |
| [`output/run-report.json`](output/run-report.json) | What happened during the run |

**Lane:** Python, with Requests (fetching), Beautiful Soup (reading HTML) and Pydantic (checking records).

## Target classification

- **Site:** [Books to Scrape](https://books.toscrape.com), a sandbox built for practising scraping. Its owner describes it on [toscrape.com](https://toscrape.com) as "a fictional bookstore that desperately wants to be scraped".
- **How much:** the first 3 catalogue pages only, and the 60 book pages they link to.
- **What I collect:** title, price, availability, rating and description of each book, plus where and when each record was collected.
- **Robots check:** I requested `https://books.toscrape.com/robots.txt` and got a `404`: no robots file found. A missing file is not permission. The permission comes from the site's own description.
- **Why it's appropriate:** the site exists for this, the books and prices are made up, and there is no personal data.

I will not reuse this code on another site without checking its rules and terms first.

## How it works

```text
fetch → extract → normalize → validate → store → report
```

| File | What it does |
|------|--------------|
| `src/fetcher.py` | Requests, delay, timeout, retry and cache |
| `src/parser.py` | Finds the book links, the "next" link and the fields on a book page |
| `src/schema.py` | The record schema, and turning "£51.77" into `51.77` |
| `src/main.py` | Runs the steps and writes the files |

## Record schema

| Field | Type | Notes |
|-------|------|-------|
| `title` | text | |
| `product_url` | `https://` URL | The record's identity: the same URL is stored once |
| `price_text` | text | Exactly as on the page, like `£51.77` |
| `price_gbp` | number above 0 | Made from `price_text` |
| `availability_text` | text | Like `In stock (22 available)` |
| `rating_text` | `One` to `Five` | |
| `description` | text or `null` | `null` when the page has none |
| `source_page` | `https://` URL | The catalogue page that linked to the book |
| `fetched_at` | UTC time | When the page was downloaded, not when it was read from the cache |

## Politeness rules

- **Says who it is.** Every request sends `FlyRankInternship-A9/1.0 (+https://github.com/sdukea/fai-backend)`.
- **Goes slowly.** One request at a time, at least 0.5 seconds apart.
- **Gives up.** Each request has a 10 second timeout.
- **Asks once.** Pages are cached, so developing and re-running don't touch the site.
- **Takes no for an answer.** A timeout, connection error or `5xx` is retried once after 2 seconds. A `403` or `404` is never retried.
- **Stays in scope.** It refuses to request anything outside `https://books.toscrape.com/`.

## Proof

A real run with an empty cache:

```json
{
  "started_at": "2026-12-24T05:47:56Z",
  "duration_seconds": 63.08,
  "pages_fetched": 63,
  "cache_hits": 0,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 0,
  "failures": []
}
```

`pages_fetched` is 63: 3 catalogue pages and 60 books. A second run reports 0 fetched and 63 cache hits, and `books.json` is identical.

A run with one made-up book URL still finishes and keeps the 60 good records:

```text
$ python src/main.py --extra-url https://books.toscrape.com/catalogue/this-book-does-not-exist_0/index.html
FAILED https://books.toscrape.com/catalogue/this-book-does-not-exist_0/index.html FetchError: HTTP 404
  "valid_records": 60,
  "failed_pages": 1,
```

**Why no browser:** the data is already in the HTML the server sends, so a browser would only add time and memory.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

26 tests using small saved pages and a fake network, so they never contact the site. They cover messy whitespace, a missing description, a malformed page, duplicate links, retries, the delay between requests, and a failed run leaving the previous `books.json` alone.

## A bug worth knowing about

The server doesn't say which text encoding its pages use. In that case Requests' `response.text` guesses wrong and `£51.77` becomes `Â£51.77`. I pass the raw bytes to Beautiful Soup instead, which reads the encoding from the page itself.

## Limitation

The selectors match this site's HTML as it is today. If the layout changes, records will fail the schema check and land in `errors.json` instead of being stored wrong, but the selectors would need updating by hand.

## Ethics

If a site has an official API, use that instead of scraping. Never get around a login, a paywall or a block: that is the site saying no. Collect only the fields you need, and avoid personal data.

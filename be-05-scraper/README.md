# BE-05: The polite scraper

Week 5 of the FlyRank Backend AI Engineering track.

## Target classification

- **Site:** [Books to Scrape](https://books.toscrape.com), a sandbox built for practising scraping. Its owner describes it on [toscrape.com](https://toscrape.com) as "a fictional bookstore that desperately wants to be scraped".
- **How much:** the first 3 catalogue pages only, and the 60 book pages they link to.
- **What I collect:** title, price, availability, rating and description of each book, plus where and when each record was collected.
- **Robots check:** I requested `https://books.toscrape.com/robots.txt` once and got a `404`: no robots file found. A missing file is not permission. The permission comes from the site's own description.
- **Why it's appropriate:** the site exists for this, the books and prices are made up, and there is no personal data.

I will not reuse this code on another site without checking its rules and terms first.

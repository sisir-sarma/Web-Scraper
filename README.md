# Books Scraper — Desktop Portfolio Project

A Python desktop application that scrapes the public practice catalogue at
[Books to Scrape](https://books.toscrape.com/).

## Features

- Desktop GUI built with CustomTkinter
- Light and dark appearance modes
- Requests + BeautifulSoup HTML extraction
- Automatic pagination using the site's Next link
- Book title, price, star rating, availability, book URL and image URL
- Live page/book counters and activity log
- Background scraping thread so the interface remains responsive
- Stop button (stops between page requests)
- Search/filter the displayed results by title
- Scrollable results table
- Export all collected results to CSV
- Select INR, USD, EUR, GBP, AED, AUD, CAD, JPY or SGD for displayed prices
- Fetch latest available GBP exchange rates from the Frankfurter API
- CSV export includes original GBP price, converted price and exchange rate
- Double-click a result to open its book page
- Basic URL validation, request timeout and HTTP error handling

## Requirements

- Python 3.10 or newer
- Internet connection

## Setup

Create and activate a virtual environment (recommended).

### Windows

```bash
py -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the application:

```bash
python gui.py
```

The default URL is `https://books.toscrape.com/`.

## Project files

```text
books-web-scraper/
├── gui.py
├── scraper.py
├── requirements.txt
└── README.md
```

The CSV is created when you use **Export CSV** in the application. It is not
committed automatically, so you can choose where to save it.

## Data fields

| Field | Description |
|---|---|
| Title | Book title |
| Price | Displayed price |
| Rating | Star rating as a number from 1 to 5 |
| Availability | Availability text shown on the listing |
| Book URL | Absolute URL to the book detail page |
| Image URL | Absolute URL to the book cover image |

## Responsible use

This project is intended for learning with the Books to Scrape practice site.
It makes ordinary public-page requests, waits one second between pages, and
does not attempt to bypass logins, CAPTCHAs, rate limits or access controls.
Always check a website's terms and permissions before scraping it. Use this
project only with websites where you have permission to collect the data.

## Limitations

- The parser targets the catalogue HTML structure used by Books to Scrape.
- The progress indicator is indeterminate because the scraper does not assume
  a fixed number of pages.
- Stop takes effect after the current HTTP request/page has completed.
- If a network error occurs, the application reports it; data from completed
  pages may still be available in the session.

## Author

Sisir Sarma Turlapati

import csv
import threading
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

DEFAULT_URL = "https://books.toscrape.com/"
RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
FIELDS = ["Title", "Price", "Rating", "Availability", "Book URL", "Image URL"]


def validate_start_url(url: str) -> str:
    """Accept only HTTP(S) URLs; the GUI defaults to Books to Scrape."""
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Enter a valid URL beginning with http:// or https://")
    return url


def fetch_html(session: requests.Session, url: str, timeout: int = 20) -> str:
    response = session.get(url, timeout=timeout)
    response.raise_for_status()
    if not response.encoding:
        response.encoding = response.apparent_encoding
    return response.text


def parse_books(html: str, page_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    results = []

    for item in soup.select("article.product_pod"):
        title_link = item.select_one("h3 a")
        price_tag = item.select_one(".price_color")
        availability_tag = item.select_one(".availability")
        rating_tag = item.select_one(".star-rating")
        image_tag = item.select_one(".image_container img")

        if not all((title_link, price_tag, availability_tag, rating_tag, image_tag)):
            continue

        rating_classes = rating_tag.get("class", [])
        rating_word = next((value for value in rating_classes if value in RATING_MAP), "")

        results.append({
            "Title": title_link.get("title", title_link.get_text(strip=True)).strip(),
            "Price": price_tag.get_text(strip=True),
            "Rating": RATING_MAP.get(rating_word, ""),
            "Availability": " ".join(availability_tag.stripped_strings),
            "Book URL": urljoin(page_url, title_link.get("href", "")),
            "Image URL": urljoin(page_url, image_tag.get("src", "")),
        })

    return results


def scrape_all(
    start_url: str = DEFAULT_URL,
    on_page=None,
    on_log=None,
    stop_event: threading.Event | None = None,
    delay: float = 1.0,
) -> list[dict]:
    """
    Scrape paginated catalogue pages.

    on_page(page_number, page_count, total_count, page_url) is called after
    each successful page. on_log(message) receives progress messages.
    stop_event allows a GUI to request a graceful stop between pages.
    """
    start_url = validate_start_url(start_url)
    stop_event = stop_event or threading.Event()
    all_books = []
    current_url = start_url
    page_number = 0

    with requests.Session() as session:
        session.headers.update({
            "User-Agent": "BooksPracticeScraper/1.0 (educational project)"
        })

        while current_url and not stop_event.is_set():
            page_number += 1
            if on_log:
                on_log(f"Fetching page {page_number}: {current_url}")

            html = fetch_html(session, current_url)
            page_books = parse_books(html, current_url)

            if not page_books:
                if on_log:
                    on_log(f"No book cards found on page {page_number}; stopping.")
                break

            all_books.extend(page_books)
            if on_page:
                on_page(page_number, len(page_books), len(all_books), current_url)

            soup = BeautifulSoup(html, "html.parser")
            next_link = soup.select_one("li.next a")
            if not next_link:
                current_url = None
            else:
                next_url = urljoin(current_url, next_link.get("href", ""))
                if next_url == current_url:
                    if on_log:
                        on_log("Pagination link did not change; stopping to avoid a loop.")
                    break
                current_url = next_url
                if delay > 0 and not stop_event.is_set():
                    # Wait in small increments so Stop remains responsive.
                    remaining = delay
                    while remaining > 0 and not stop_event.is_set():
                        interval = min(0.1, remaining)
                        time.sleep(interval)
                        remaining -= interval

    return all_books


def save_csv(rows: list[dict], destination: str) -> None:
    """Write scraped rows using UTF-8 with BOM for spreadsheet compatibility."""
    with open(destination, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

if __name__ == "__main__":
    try:
        books = scrape_all()

        if books:
            save_csv(books, "books.csv")
            print(f"Successfully scraped {len(books)} books.")
            print("Data saved to books.csv")
        else:
            print("No books were scraped.")

    except requests.RequestException as error:
        print(f"Network error: {error}")

    except ValueError as error:
        print(f"Input error: {error}")


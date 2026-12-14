import csv
import requests
from decimal import Decimal, InvalidOperation
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

import customtkinter as ctk

from scraper import DEFAULT_URL, FIELDS, scrape_all


class BooksScraperApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Books Scraper | Portfolio Project")
        self.geometry("1180x760")
        self.minsize(940, 640)

        self.ui_queue = queue.Queue()
        self.worker = None
        self.stop_event = threading.Event()
        self.books = []
        self.filtered_books = []
        self.is_running = False
        self.theme_mode = "Light"
        self.currency_codes = {
            "INR - Indian Rupee": ("INR", "₹"),
            "USD - US Dollar": ("USD", "$"),
            "EUR - Euro": ("EUR", "€"),
            "GBP - British Pound": ("GBP", "£"),
            "AED - UAE Dirham": ("AED", "د.إ"),
            "AUD - Australian Dollar": ("AUD", "A$"),
            "CAD - Canadian Dollar": ("CAD", "C$"),
            "JPY - Japanese Yen": ("JPY", "¥"),
            "SGD - Singapore Dollar": ("SGD", "S$"),
        }
        self.selected_currency = "INR - Indian Rupee"
        self.exchange_rates = {"GBP": 1.0}
        self.rate_loading = False

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self._configure_styles()
        self._build_ui()
        self.after(100, self._process_queue)

    def _configure_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Books.Treeview",
            rowheight=30,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Books.Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            padding=(8, 9),
        )
        style.map("Books.Treeview", background=[("selected", "#2563eb")],
                  foreground=[("selected", "#ffffff")])

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header
        header = ctk.CTkFrame(self, corner_radius=0, height=78)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.grid(row=0, column=0, padx=24, pady=14, sticky="w")
        ctk.CTkLabel(
            title_box, text="Books Scraper",
            font=ctk.CTkFont(family="Segoe UI", size=25, weight="bold")
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_box, text="A paginated web-scraping desktop application",
            font=ctk.CTkFont(family="Segoe UI", size=12)
        ).pack(anchor="w", pady=(2, 0))

        self.theme_button = ctk.CTkButton(
            header, text="Dark Mode", width=112,
            command=self.toggle_theme
        )
        self.theme_button.grid(row=0, column=1, padx=24, pady=20, sticky="e")

        # Controls
        controls = ctk.CTkFrame(self, corner_radius=12)
        controls.grid(row=1, column=0, padx=20, pady=(16, 10), sticky="ew")
        controls.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(controls, text="Website URL", font=("", 12, "bold")).grid(
            row=0, column=0, padx=(16, 10), pady=14, sticky="w"
        )
        self.url_entry = ctk.CTkEntry(
            controls, placeholder_text="https://books.toscrape.com/"
        )
        self.url_entry.insert(0, DEFAULT_URL)
        self.url_entry.grid(row=0, column=1, padx=4, pady=14, sticky="ew")

        self.start_button = ctk.CTkButton(
            controls, text="▶  Start Scraping", width=145,
            command=self.start_scraping
        )
        self.start_button.grid(row=0, column=2, padx=(10, 6), pady=14)

        self.stop_button = ctk.CTkButton(
            controls, text="Stop", width=75, state="disabled",
            fg_color="#b45309", hover_color="#92400e",
            command=self.stop_scraping
        )
        self.stop_button.grid(row=0, column=3, padx=(4, 16), pady=14)

        # Summary cards
        stats = ctk.CTkFrame(self, fg_color="transparent")
        stats.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="new")
        for col in range(3):
            stats.grid_columnconfigure(col, weight=1)

        self.total_value = self._stat_card(stats, 0, "BOOKS COLLECTED", "0")
        self.pages_value = self._stat_card(stats, 1, "PAGES SCRAPED", "0")
        self.status_value = self._stat_card(stats, 2, "STATUS", "Ready")

        # Results panel
        results = ctk.CTkFrame(self, corner_radius=12)
        results.grid(row=3, column=0, padx=20, pady=(0, 10), sticky="nsew")
        self.grid_rowconfigure(3, weight=1)
        results.grid_columnconfigure(0, weight=1)
        results.grid_rowconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(results, fg_color="transparent")
        toolbar.grid(row=0, column=0, padx=14, pady=(12, 8), sticky="ew")
        toolbar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            toolbar, text="Scraped Results",
            font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(toolbar, text="Currency").grid(
            row=0, column=1, padx=(12, 5)
        )
        self.currency_menu = ctk.CTkOptionMenu(
            toolbar,
            values=list(self.currency_codes.keys()),
            width=185,
            command=self.change_currency,
        )
        self.currency_menu.set(self.selected_currency)
        self.currency_menu.grid(row=0, column=2, padx=(0, 10))

        self.search_entry = ctk.CTkEntry(
            toolbar, width=190, placeholder_text="Search book titles..."
        )
        self.search_entry.grid(row=0, column=3, padx=(4, 8))
        self.search_entry.bind("<KeyRelease>", self.filter_results)

        self.export_button = ctk.CTkButton(
            toolbar, text="Export CSV", width=110,
            command=self.export_csv, state="disabled"
        )
        self.export_button.grid(row=0, column=4, padx=(0, 8))

        self.open_site_button = ctk.CTkButton(
            toolbar, text="Open Website", width=110,
            fg_color="transparent", border_width=1,
            command=lambda: webbrowser.open(DEFAULT_URL)
        )
        self.open_site_button.grid(row=0, column=5)

        table_frame = tk.Frame(results, bd=0, highlightthickness=0)
        table_frame.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="nsew")
        table_frame.grid_columnconfigure(0, weight=1)
        table_frame.grid_rowconfigure(0, weight=1)

        columns = ("title", "price", "rating", "availability")
        self.tree = ttk.Treeview(
            table_frame, columns=columns, show="headings",
            style="Books.Treeview", height=12
        )
        self.tree.heading("title", text="BOOK TITLE")
        self.tree.heading("price", text="PRICE")
        self.tree.heading("rating", text="RATING")
        self.tree.heading("availability", text="AVAILABILITY")
        self.tree.column("title", width=550, minwidth=220, anchor="w")
        self.tree.column("price", width=110, minwidth=90, anchor="center")
        self.tree.column("rating", width=100, minwidth=80, anchor="center")
        self.tree.column("availability", width=160, minwidth=120, anchor="center")

        y_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<Double-1>", self.open_selected_book)

        # Footer: progress and activity log
        footer = ctk.CTkFrame(self, corner_radius=12)
        footer.grid(row=4, column=0, padx=20, pady=(0, 16), sticky="ew")
        footer.grid_columnconfigure(0, weight=1)

        progress_row = ctk.CTkFrame(footer, fg_color="transparent")
        progress_row.grid(row=0, column=0, padx=14, pady=(10, 4), sticky="ew")
        progress_row.grid_columnconfigure(0, weight=1)
        self.progress = ctk.CTkProgressBar(progress_row, mode="indeterminate")
        self.progress.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.progress.set(0)
        self.progress_label = ctk.CTkLabel(progress_row, text="Waiting to start")
        self.progress_label.grid(row=0, column=1)

        self.log_box = ctk.CTkTextbox(footer, height=78, wrap="word")
        self.log_box.grid(row=1, column=0, padx=14, pady=(4, 12), sticky="ew")
        self.log_box.insert("end", "Ready. Press Start Scraping to begin.\n")
        self.log_box.configure(state="disabled")

    def _stat_card(self, parent, column, label, value):
        card = ctk.CTkFrame(parent, corner_radius=10)
        card.grid(row=0, column=column, padx=(0 if column == 0 else 8, 0),
                  pady=4, sticky="ew")
        ctk.CTkLabel(card, text=label, font=ctk.CTkFont(size=10, weight="bold")).pack(
            anchor="w", padx=14, pady=(10, 2)
        )
        value_label = ctk.CTkLabel(
            card, text=value, font=ctk.CTkFont(size=21, weight="bold")
        )
        value_label.pack(anchor="w", padx=14, pady=(0, 10))
        return value_label

    def toggle_theme(self):
        if self.theme_mode == "Light":
            self.theme_mode = "Dark"
            ctk.set_appearance_mode("dark")
            self.theme_button.configure(text="Light Mode")
            self._set_tree_theme(dark=True)
        else:
            self.theme_mode = "Light"
            ctk.set_appearance_mode("light")
            self.theme_button.configure(text="Dark Mode")
            self._set_tree_theme(dark=False)

    def _set_tree_theme(self, dark):
        if dark:
            bg, fg, heading = "#242424", "#f3f4f6", "#333333"
        else:
            bg, fg, heading = "#ffffff", "#202020", "#e8eef7"
        style = ttk.Style()
        style.configure("Books.Treeview", background=bg, foreground=fg,
                        fieldbackground=bg, rowheight=30)
        style.configure("Books.Treeview.Heading", background=heading, foreground=fg)
        self.tree.tag_configure("odd", background=bg, foreground=fg)
        self.tree.tag_configure("even", background=heading, foreground=fg)

    def _log(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def start_scraping(self):
        if self.is_running:
            return

        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Enter a website URL first.")
            return

        self.books = []
        self.filtered_books = []
        self._refresh_table([])
        self.total_value.configure(text="0")
        self.pages_value.configure(text="0")
        self.status_value.configure(text="Starting")
        self.export_button.configure(state="disabled")
        self.stop_event.clear()
        self.is_running = True

        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.url_entry.configure(state="disabled")
        self.progress.start()
        self.progress_label.configure(text="Scraping pages...")
        self._log("Starting scraping session...")

        self.worker = threading.Thread(
            target=self._scrape_worker, args=(url,), daemon=True
        )
        self.worker.start()

    def _scrape_worker(self, url):
        def on_page(page_number, page_count, total_count, page_url):
            self.ui_queue.put(("page", page_number, page_count, total_count, page_url))

        def on_log(message):
            self.ui_queue.put(("log", message))

        try:
            rows = scrape_all(
                start_url=url,
                on_page=on_page,
                on_log=on_log,
                stop_event=self.stop_event,
                delay=1.0,
            )
            self.ui_queue.put(("finished", rows, self.stop_event.is_set(), None))
        except Exception as error:
            self.ui_queue.put(("finished", [], self.stop_event.is_set(), str(error)))

    def stop_scraping(self):
        if self.is_running:
            self.stop_event.set()
            self.stop_button.configure(state="disabled")
            self.status_value.configure(text="Stopping")
            self.progress_label.configure(text="Stopping after current request...")
            self._log("Stop requested. Waiting for the current page to finish.")

    def _process_queue(self):
        try:
            while True:
                item = self.ui_queue.get_nowait()
                kind = item[0]

                if kind == "log":
                    self._log(item[1])

                elif kind == "page":
                    _, page_number, page_count, total_count, page_url = item
                    self.pages_value.configure(text=str(page_number))
                    self.total_value.configure(text=str(total_count))
                    self.status_value.configure(text="Scraping")
                    self.progress_label.configure(
                        text=f"Page {page_number}: +{page_count} books"
                    )
                    self._log(f"Page {page_number} complete — {page_count} books collected.")

                elif kind == "finished":
                    _, rows, was_stopped, error = item
                    self._finish_scraping(rows, was_stopped, error)

                elif kind == "rates":
                    _, rates, error = item
                    self.rate_loading = False
                    if rates:
                        self.exchange_rates.update(rates)
                        self._log("Exchange rates loaded. Prices are converted from GBP.")
                        self._refresh_table(self.filtered_books)
                    elif error:
                        self._log(f"Currency conversion unavailable: {error}")
                        self._log("Showing original GBP prices until exchange rates can be loaded.")

        except queue.Empty:
            pass

        self.after(100, self._process_queue)

    def _finish_scraping(self, rows, was_stopped, error):
        self.progress.stop()
        self.progress.set(0)
        self.is_running = False
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.url_entry.configure(state="normal")

        if error:
            self.status_value.configure(text="Error")
            self.progress_label.configure(text="Scraping failed")
            self._log(f"ERROR: {error}")
            if rows:
                self.books = rows
            messagebox.showerror(
                "Scraping error",
                f"The scraper encountered an error:\n\n{error}\n\n"
                "Check the URL and your internet connection."
            )
        else:
            self.books = rows
            self.status_value.configure(text="Stopped" if was_stopped else "Completed")
            self.progress_label.configure(
                text="Stopped by user" if was_stopped else "All available pages processed"
            )
            self._log(
                f"Session {'stopped' if was_stopped else 'completed'} — "
                f"{len(rows)} books collected."
            )

        self.total_value.configure(text=str(len(self.books)))
        self.filtered_books = list(self.books)
        self._refresh_table(self.filtered_books)
        self.export_button.configure(state="normal" if self.books else "disabled")

    def _price_in_selected_currency(self, source_price):
        code, symbol = self.currency_codes[self.selected_currency]
        if code == "GBP":
            return f"£{self._parse_gbp(source_price):,.2f}"
        rate = self.exchange_rates.get(code)
        if rate is None:
            return f"{source_price} (GBP)"
        converted = self._parse_gbp(source_price) * Decimal(str(rate))
        return f"{symbol}{converted:,.2f}"

    @staticmethod
    def _parse_gbp(source_price):
        cleaned = re.sub(r"[^0-9.]", "", str(source_price))
        try:
            return Decimal(cleaned)
        except InvalidOperation:
            return Decimal("0")

    def _refresh_table(self, rows):
        for child in self.tree.get_children():
            self.tree.delete(child)

        code, _symbol = self.currency_codes[self.selected_currency]
        self.tree.heading("price", text=f"PRICE ({code})")

        for index, book in enumerate(rows):
            rating = book.get("Rating", "")
            rating_text = f"{rating}/5" if rating != "" else "N/A"
            tag = "even" if index % 2 == 0 else "odd"
            self.tree.insert(
                "", "end",
                values=(
                    book.get("Title", ""),
                    self._price_in_selected_currency(book.get("Price", "")),
                    rating_text,
                    book.get("Availability", ""),
                ),
                tags=(tag,)
            )

    def change_currency(self, selected_label):
        self.selected_currency = selected_label
        code, _symbol = self.currency_codes[selected_label]
        if code != "GBP" and code not in self.exchange_rates:
            self._load_exchange_rates()
        self._refresh_table(self.filtered_books)
        self._log(f"Display currency changed to {code}.")

    def _load_exchange_rates(self):
        if self.rate_loading:
            return
        self.rate_loading = True

        def worker():
            try:
                response = requests.get(
                    "https://api.frankfurter.app/latest?from=GBP",
                    timeout=12,
                )
                response.raise_for_status()
                payload = response.json()
                rates = payload.get("rates", {})
                if not rates:
                    raise ValueError("The exchange-rate service returned no rates.")
                self.ui_queue.put(("rates", rates, None))
            except (requests.RequestException, ValueError) as error:
                self.ui_queue.put(("rates", None, str(error)))

        threading.Thread(target=worker, daemon=True).start()

    def filter_results(self, _event=None):
        query = self.search_entry.get().strip().lower()
        self.filtered_books = [
            book for book in self.books
            if query in book.get("Title", "").lower()
        ]
        self._refresh_table(self.filtered_books)

    def export_csv(self):
        if not self.books:
            messagebox.showinfo("No data", "Scrape some books before exporting.")
            return

        destination = filedialog.asksaveasfilename(
            title="Save scraped books",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="books.csv",
        )
        if not destination:
            return

        try:
            export_rows = []
            code, symbol = self.currency_codes[self.selected_currency]
            rate = self.exchange_rates.get(code)
            for book in self.books:
                row = dict(book)
                row["Original Price (GBP)"] = book.get("Price", "")
                row["Display Currency"] = code
                row["Converted Price"] = self._price_in_selected_currency(
                    book.get("Price", "")
                )
                row["GBP Exchange Rate"] = rate if rate is not None else ""
                export_rows.append(row)

            export_fields = FIELDS + [
                "Original Price (GBP)", "Display Currency",
                "Converted Price", "GBP Exchange Rate"
            ]
            with open(destination, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, fieldnames=export_fields)
                writer.writeheader()
                writer.writerows(export_rows)

            messagebox.showinfo(
                "Export successful",
                f"Exported {len(self.books)} books to:\n{destination}"
            )
            self._log(f"CSV exported: {destination}")
        except (OSError, csv.Error) as error:
            messagebox.showerror("Export failed", str(error))

    def open_selected_book(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        values = self.tree.item(selection[0], "values")
        title = values[0]
        match = next(
            (book for book in self.filtered_books if book.get("Title") == title),
            None
        )
        if match and match.get("Book URL"):
            webbrowser.open(match["Book URL"])


if __name__ == "__main__":
    app = BooksScraperApp()
    app.mainloop()

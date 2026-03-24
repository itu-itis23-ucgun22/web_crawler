"""
Core crawler engine using strictly native Python libraries.
Responsible for fetching HTML, parsing links and text, and updating the shared index.
"""

import os
import queue
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from html.parser import HTMLParser
from typing import List, Tuple, Dict, Set

import config
import shared


class NativeHTMLParser(HTMLParser):
    """
    A custom HTML parser that extracts all valid URLs (hrefs) and
    cleans visible text from an HTML page without using third-party libraries.
    """

    def __init__(self):
        super().__init__()
        self._in_script = False
        self._in_style = False
        self._in_title = False
        self._extracted_links: List[str] = []
        self._word_frequencies: Dict[str, int] = defaultdict(int)
        self._title_words: Set[str] = set()

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]):
        """
        Handle start tags: set state flags for script, style, title; extract links from <a> tags.
        """
        if tag == "script":
            self._in_script = True
        elif tag == "style":
            self._in_style = True
        elif tag == "title":
            self._in_title = True
        elif tag == "a":
            for attr, value in attrs:
                if attr == "href" and value:
                    self._extracted_links.append(value)

    def handle_endtag(self, tag: str):
        """
        Handle end tags: reset state flags for script, style, title.
        """
        if tag == "script":
            self._in_script = False
        elif tag == "style":
            self._in_style = False
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data: str):
        """
        Handle text data: extract word frequencies if not in script or style tags.
        """
        if not self._in_script and not self._in_style:
            # Clean and split the text into words
            words = [word.lower() for word in data.split() if word.isalnum()]
            for word in words:
                self._word_frequencies[word] += 1
                if self._in_title:
                    self._title_words.add(word)

    def get_results(self) -> Tuple[List[str], Dict[str, int], Set[str]]:
        """
        Return the parsed results.
        
        Returns:
            Tuple containing:
            - List of extracted links (hrefs)
            - Dictionary of word frequencies
            - Set of words found in the title
        """
        return self._extracted_links, dict(self._word_frequencies), self._title_words


def normalize_url(url: str) -> str:
    """Strips query parameters and fragments to prevent duplicate indexing of the same page."""
    parsed = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, '', ''))

class SpiderWorker(threading.Thread):
    """
    A unified worker thread that fetches URLs, parses HTML, updates the index,
    and implements queue-depth back pressure for newly found links.
    """
    def __init__(self, worker_id: int):
        super().__init__(daemon=True)
        self.worker_id = worker_id

    def run(self):
        while True:
            try:
                item = shared.url_queue.get(timeout=2)
            except queue.Empty:
                continue

            current_url, origin_url, current_depth = item
            time.sleep(1.5) # Politeness / Rate limit

            try:
                req = urllib.request.Request(current_url, headers={"User-Agent": config.USER_AGENT})
                with urllib.request.urlopen(req, timeout=config.TIMEOUT_SECONDS) as response:
                    content_type = response.headers.get("Content-Type", "")
                    if "text/html" not in content_type:
                        continue
                        
                    html_bytes = response.read()

                html_text = html_bytes.decode("utf-8", errors="ignore")

                parser = NativeHTMLParser()
                parser.feed(html_text)
                extracted_links, word_frequencies, title_words = parser.get_results()

                with shared.index_lock:
                    for word, freq in word_frequencies.items():
                        if word not in shared.inverted_index:
                            shared.inverted_index[word] = {}
                        
                        in_title = word in title_words
                        
                        shared.inverted_index[word][current_url] = {
                            "origin": origin_url,
                            "depth": current_depth,
                            "freq": freq,
                            "in_title": in_title
                        }

                if current_depth < config.MAX_DEPTH:
                    for link in extracted_links:
                        full_url = urllib.parse.urljoin(current_url, link)
                        clean_url = normalize_url(full_url)

                        if not clean_url.startswith(("http://", "https://")):
                            continue

                        with shared.visited_lock:
                            if clean_url in shared.visited_urls:
                                continue
                            shared.visited_urls.add(clean_url)

                        # Enqueue with strict Back-Pressure
                        try:
                            shared.url_queue.put_nowait((clean_url, current_url, current_depth + 1))
                        except queue.Full:
                            # Back pressure action: drop the link to shed load
                            # We remove it from visited so it can be organically discovered again later
                            with shared.visited_lock:
                                shared.visited_urls.remove(clean_url)

            except (urllib.error.URLError, urllib.error.HTTPError) as e:
                log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "logs")
                os.makedirs(log_dir, exist_ok=True)
                with open(os.path.join(log_dir, "crawler_errors.log"), "a", encoding="utf-8") as f:
                    f.write(f"HTTP/URL Error on {current_url}: {e}\n")
            except Exception as e:
                log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "logs")
                os.makedirs(log_dir, exist_ok=True)
                with open(os.path.join(log_dir, "crawler_errors.log"), "a", encoding="utf-8") as f:
                    f.write(f"Unexpected Error on {current_url}: {e}\n")
            finally:
                shared.url_queue.task_done()

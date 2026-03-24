"""
Shared global state and synchronisation primitives for the web crawler.
"""

import queue
import threading
from typing import Set, Dict, Any

import config

# The queue of URLs to crawl.
url_queue: queue.Queue[tuple] = queue.Queue(maxsize=config.QUEUE_MAX_SIZE)

# Set of URLs that have already been visited or queued to avoid duplicate crawling.
visited_urls: Set[str] = set()

# The inverted index mapping keywords to sets of document URLs or relevance metrics.
inverted_index: Dict[str, Any] = dict()

# --- Locks ---

# Protects modifications and reads of the `visited_urls` set.
# Necessary because multiple spider threads will be checking and adding URLs concurrently.
visited_lock: threading.Lock = threading.Lock()

# Protects modifications and reads of the `inverted_index` dictionary.
# Necessary because multiple spider threads will be adding indexing data concurrently.
index_lock: threading.Lock = threading.Lock()

# Protects writing to the standard output (e.g., via print).
# Necessary to prevent interleaved terminal output from multiple threads.
stdout_lock: threading.Lock = threading.Lock()

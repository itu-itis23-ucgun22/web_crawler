"""
Persistence module to save and load crawler data from a JSON file.
"""

import copy
import json
import os
import queue
import threading
import time

import shared

# Resolves accurately to /ai_aided/data/storage/p.data
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "storage")
os.makedirs(DATA_DIR, exist_ok=True)
DB_FILE = os.path.join(DATA_DIR, "p.data")

def load_data():
    """Load the inverted index, visited URLs, and queue from disk if present."""
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            # Safely inject loaded data into shared memory
            with shared.visited_lock:
                shared.visited_urls.clear()
                for url in data.get("visited_urls", []):
                    shared.visited_urls.add(url)
                    
            with shared.index_lock:
                shared.inverted_index.clear()
                shared.inverted_index.update(data.get("inverted_index", {}))
                
            # Restore the url_queue cleanly using standard queue API
            with shared.url_queue.mutex:
                shared.url_queue.queue.clear()
                shared.url_queue.unfinished_tasks = 0
                
            for item in data.get("url_queue", []):
                try:
                    shared.url_queue.put_nowait(tuple(item))
                except queue.Full:
                    break
                
            print(f"✅ Loaded {len(shared.visited_urls)} visited pages, {len(shared.inverted_index)} indexed keywords, and {shared.url_queue.qsize()} queued links from {DB_FILE}")
        except Exception as e:
            print(f"❌ Failed to load database: {e}")

def save_data():
    """Save the inverted index, visited URLs, and queue to disk."""
    with shared.visited_lock:
        visited_list = list(shared.visited_urls)
    
    with shared.index_lock:
        # CRITICAL: deepcopy prevents inner dictionaries from changing size
        # while json.dump is iterating over them outside the lock
        index_dict = copy.deepcopy(shared.inverted_index)
        
    # Safely extract the items left in the queue
    with shared.url_queue.mutex:
        q_list = list(shared.url_queue.queue)
        
    data = {
        "visited_urls": visited_list,
        "inverted_index": index_dict,
        "url_queue": q_list
    }
    
    # Write to a temporary file first then rename for atomic write safety
    try:
        tmp_file = DB_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp_file, DB_FILE)
    except Exception as e:
        print(f"❌ Backup failed: {e}")

class StorageThread(threading.Thread):
    """Background daemon thread to periodically save crawler data."""
    def __init__(self, interval_seconds=30):
        super().__init__()
        self.daemon = True
        self.interval_seconds = interval_seconds

    def run(self):
        while True:
            time.sleep(self.interval_seconds)
            save_data()


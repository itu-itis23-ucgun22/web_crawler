"""
Main entry point for the Native Python Web Crawler engine.
Initializes all components, seeds the crawler, and handles interactive search.
"""

import os
import sys
import time

# Safely inject the src/ directory into the python path to resolve internal modules
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

import config
import shared
import crawler
import searcher
import storage
import web_server

def main():
    # 1. Provide a default seed URL or take it from command-line arguments
    if len(sys.argv) > 1:
        seed_url = sys.argv[1]
    else:
        seed_url = "https://en.wikipedia.org/wiki/"
        
    print(f"Starting crawler engine...")
    print(f"Seed URL: {seed_url}")
    
    # 2. Load existing persistence database to resume past tasks
    storage.load_data()
    
    # 3. If the queue is completely empty after an older database load, 
    # we MUST kickstart it with the seed URL to avoid threads doing nothing.
    if shared.url_queue.empty():
        shared.visited_urls.add(seed_url)
        shared.url_queue.put((seed_url, "Seed", 0))
    
    # 4. Start the background persistent storage thread (saves every 30s)
    storage_thread = storage.StorageThread(interval_seconds=30)
    storage_thread.start()
    
    # 5. Spawn and start configured number of SpiderWorker threads
    for i in range(config.NUM_SPIDER_THREADS):
        worker = crawler.SpiderWorker(worker_id=i)
        worker.start()
        
    # 6. Instantiate our search engine
    engine = searcher.QueryEngine()
    
    # 7. Start the modern Web Server UI
    web_thread = web_server.WebServerThread(engine_instance=engine, port=8002)
    web_thread.start()
    
    print("\n✅ Engine is actively running in the background.")
    print("👉 Open your browser to: http://localhost:8002")
    print("Press Ctrl+C in this terminal to safely shutdown and save.")
    
    # 8. Main thread stays alive to handle safely shutting down via Ctrl+C
    while True:
        time.sleep(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nShutting down Crawler Engine.")
        print("Saving final crawler data to database before exit...")
        storage.save_data()
        print("Data safely stored! Goodbye.")
        sys.exit(0)



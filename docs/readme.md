# PypiSearch: Native Python Web Crawler & Search Engine

**Repository Link:** [https://github.com/USERNAME/REPO_NAME](https://github.com/USERNAME/REPO_NAME)

## Overview
PypiSearch is a fully functional web crawler and real-time search engine built *entirely from scratch* using native Python libraries (`urllib`, `html.parser`, `threading`, `queue`). It avoids high-level frameworks like Scrapy or BeautifulSoup to demonstrate a deep understanding of concurrent system architecture, thread safety, and heuristic-based search relevancy.

## Core Features
- **Recursive Crawling**: Starts from a root URL (e.g., Wikipedia) and recursively crawls up to `MAX_DEPTH` (default: 3).
- **Uniqueness Guarantee**: Maintains a thread-safe `visited_urls` set to ensure zero duplicate crawling overhead.
- **Concurrency & Thread Safety**: Employs a multi-threaded `SpiderWorker` architecture protected by granular `threading.Lock` mechanisms (`visited_lock`, `index_lock`). The `url_queue` inherently safely distributes tasks.
- **Real-Time Live Indexing**: The Search Engine and Web UI operate independently of the Crawler. Complex locking logic with `copy.deepcopy` allows the user to query the engine while spiders are actively writing to the database.
- **Custom Relevancy Heuristic**: Ranks URLs organically based on term frequency, keyword presence in `<title>`, and penalizes depth distance: `Score = (Freq + (50 if in_title else 0)) / (Depth + 1)`.
- **Offline Persistence**: A background daemon securely dumps RAM indexes to a `crawler_db.json` document every 30 seconds, restoring the queue and inverted index on system restart to prevent data loss.
- **Concurrent Scaling**: Tuned to utilize 8 `SpiderWorker` threads, leveraging multi-core CPUs for maximum native fetch-and-parse velocity.
- **Throttling & Back-Pressure**: Operates with a strictly bounded `queue.Queue` capacity of 10,000. Employs `queue.Full` intentional **load shedding** (dropping links and reverting memory status) to achieve stable RAM equilibrium on infinite web graphs. Complemented by strict `time.sleep(1.5)` politeness delays.
- **URL Normalization**: Strips URL query trackers (`?trk=...`) organically prior to queue insertion to guarantee flawless uniqueness mapping.
- **Dashboard UI**: A zero-dependency native `http.server` frontend showing live UI metrics (Queue Depth, Visited, Indexed, Active Threads) and interactive search results displaying `(url, origin_url, depth)`.

## Usage
Start the internal nodes and the web server:
```bash
python main.py <seed_url>
# Example: python main.py http://quotes.toscrape.com/
```
Then navigate to `http://localhost:8080` in your browser. Feel free to `Ctrl+C` to gracefully terminate.

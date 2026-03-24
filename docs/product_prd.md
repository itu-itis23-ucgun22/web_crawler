# Product Requirement Document (PRD): Native Python Crawler

## 1. Goal
Construct a thread-safe, native Python web crawler and live-updating search engine that processes, indexes, and ranks web content completely in-memory with offline data persistence.

## 2. Technical Specs
- **Native Constraint**: strictly standard library (`html.parser`, `urllib.request`, `queue`, `threading`, `json`, `http.server`).
- **Crawler Spiders (Indexer)**:
  - Fetches and parses raw HTML.
  - Extracts visible text, cleans alphanumeric words, counts frequencies.
  - Generates inverted index mapping: `Word -> { URL: {freq, depth, origin_url, in_title} }`.
- **Search Engine**:
  - Accepts multi-word phrases.
  - Extrapolates Set Intersections for compound queries.
  - Emits ranked triples: `[URL, Origin, Depth]` weighted by `score`.

## 3. Concurrency Model
- Independent threaded environment (4 Spiders + 1 UI Server + 1 Persistence Daemon).
- **Back-Pressure Management**: Employs a strictly-bounded `queue.Queue` capacity (default `10,000`). If capacity is overwhelmed, new links are locally shed (`queue.Full`) and reverted in the visited status to be organically discovered later without crashing the RAM. Complemented by `TIMEOUT_SECONDS` and `1.5s` algorithmic politeness delays.
- **Critical Paths**: Mutex wrapping around mutating globals (`index_lock` and `visited_lock`) to prevent race conditions or `dictionary sizing` fatal errors.

## 4. System Visibility (UI)
- Serves an interface on localhost tracking:
  - Total Pages Visited
  - Unique Keywords Extracted
  - Current Pending Queue Depth
  - Active Crawler Worker Count (Throttling/Activity Status)

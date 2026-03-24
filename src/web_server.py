"""
Native Python Web Server for the Crawler UI.
Runs an HTTP server to provide a modern interface without external libraries.
"""

import http.server
import socketserver
import urllib.parse
import threading

import shared
import searcher

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Native Python Search</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #121212; color: #fff; margin: 0; padding: 20px; }}
        .container {{ max-width: 800px; margin: 0 auto; text-align: center; }}
        .logo {{ font-size: 48px; font-weight: bold; margin-bottom: 20px; background: -webkit-linear-gradient(45deg, #00C9FF 0%, #92FE9D 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }}
        .search-box {{ width: 100%; padding: 15px; font-size: 18px; border-radius: 30px; border: none; outline: none; margin-bottom: 30px; box-sizing: border-box; background: #2a2a2a; color: #fff; }}
        .stats {{ display: flex; justify-content: space-around; background: #1e1e1e; padding: 15px; border-radius: 10px; margin-bottom: 30px; }}
        .stat-item {{ text-align: center; }}
        .stat-value {{ font-size: 24px; font-weight: bold; color: #00C9FF; }}
        .results {{ text-align: left; }}
        .result-item {{ background: #1e1e1e; padding: 20px; border-radius: 10px; margin-bottom: 20px; border-left: 4px solid #92FE9D; }}
        .result-title {{ font-size: 18px; font-weight: bold; color: #92FE9D; text-decoration: none; word-break: break-all; }}
        .result-title:hover {{ text-decoration: underline; }}
        .result-meta {{ color: #888; font-size: 14px; margin-top: 10px; }}
        .no-results {{ font-size: 18px; color: #aaa; text-align: center; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="logo">🕸️ PypiSearch</div>
        
        <div class="stats">
            <div class="stat-item">
                <div class="stat-value">{visited_count}</div>
                <div>Pages Visited</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">{index_count}</div>
                <div>Keywords Indexed</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">{queue_size}</div>
                <div>Queue Size</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">{active_threads}</div>
                <div>Active Threads</div>
            </div>
        </div>
        
        <form method="GET" action="/">
            <input type="text" name="q" class="search-box" placeholder="Search the web (multi-word supported)..." value="{query_value}" autofocus>
        </form>
        
        <div class="results">
            {results_html}
        </div>
    </div>
</body>
</html>
"""

class CrawlerHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    engine = None
    
    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        
        if parsed_url.path == "/":
            query_params = urllib.parse.parse_qs(parsed_url.query)
            query = query_params.get("q", [""])[0]
            
            with shared.visited_lock:
                visited_count = len(shared.visited_urls)
            with shared.index_lock:
                index_count = len(shared.inverted_index)
            queue_size = shared.url_queue.qsize()
            
            # Estimate active spider worker threads (subtract main, storage, and web threads)
            active_threads = max(0, threading.active_count() - 3)
                
            results_html = ""
            if query:
                if self.engine:
                    results = self.engine.search(query)
                    if results:
                        for idx, res in enumerate(results[:20]):
                            results_html += f'''
                            <div class="result-item">
                                <a href="{res['url']}" class="result-title" target="_blank">{res['url']}</a>
                                <div class="result-meta">
                                    <strong>Origin:</strong> {res['origin_url']} <br>
                                    Depth: {res['depth']} | Score: {res['score']:.2f} | Hits: {res['freq']} | In-Title: {res['in_title']}
                                </div>
                            </div>
                            '''
                    else:
                        results_html = f'<div class="no-results">No results found for "{query}".</div>'
            else:
                results_html = f'<div class="no-results">PypiSearch engine is active and crawling...</div>'
            
            html = HTML_TEMPLATE.format(
                visited_count=visited_count,
                index_count=index_count,
                queue_size=queue_size,
                active_threads=active_threads,
                query_value=query.replace('"', '&quot;'),
                results_html=results_html
            )
            
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))
        else:
            self.send_error(404, "File not found")

    def log_message(self, format, *args):
        # Suppress standard logging to keep terminal clean
        pass


def start_server(engine_instance, port=8000):
    CrawlerHTTPRequestHandler.engine = engine_instance
    # Allow port reuse
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", port), CrawlerHTTPRequestHandler) as httpd:
        print(f"🌐 Web UI started at http://localhost:{port}")
        httpd.serve_forever()

class WebServerThread(threading.Thread):
    def __init__(self, engine_instance, port=8000):
        super().__init__()
        self.daemon = True
        self.engine_instance = engine_instance
        self.port = port
        
    def run(self):
        start_server(self.engine_instance, self.port)

#!/usr/bin/env python3
"""Serve the project folder for the Videos Reference site, telling the browser never to cache
HTML/JS/CSS (so edits show up on a normal refresh). Thumbnails may be cached.

Usage: python3 -I tools/serve.py [port]   then open http://127.0.0.1:<port>/videos-reference/
"""
import http.server, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        if self.path.split("?")[0].endswith((".html", ".js", ".css", ".json", "/")):
            self.send_header("Cache-Control", "no-store")
        else:
            self.send_header("Cache-Control", "public, max-age=86400")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"Serving http://127.0.0.1:{port}/videos-reference/", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

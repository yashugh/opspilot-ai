"""A test dependency for the failure lab. No real orders or charges."""
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Dependency(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path not in ("/ok", "/delay", "/unavailable"):
            self.send_error(404)
            return
        if self.path == "/delay":
            time.sleep(1.2)
        self.send_response(503 if self.path == "/unavailable" else 204)
        self.send_header("X-Request-ID", self.headers["X-Request-ID"])
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer((sys.argv[1], int(sys.argv[2])), Dependency) as server:
        print(server.server_port, flush=True)
        server.serve_forever()

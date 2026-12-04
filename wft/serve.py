"""Serve the corpus over HTTPS and log every request.

Run:  python3 -m wft.serve --bind 192.0.2.10 --port 8445 \
          --cert ~/.config/webfetchtest/ts.crt --key ~/.config/webfetchtest/ts.key
"""
import argparse
import json
import ssl
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


def make_handler(pages_dir, log_path):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            # The query string only exists to make each trial's address unique.
            path = urlsplit(self.path).path
            file = pages_dir / Path(path).name
            ok = path.startswith("/p/") and file.suffix == ".html" and file.is_file()
            body = file.read_bytes() if ok else b"not found\n"
            self.send_response(200 if ok else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8" if ok else "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "path": self.path,
                    "status": 200 if ok else 404,
                    "agent": self.headers.get("User-Agent", "")}) + "\n")

        def log_message(self, *args):
            pass

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bind", required=True)
    ap.add_argument("--port", type=int, default=8445)
    ap.add_argument("--cert", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--pages", default="corpus/pages")
    ap.add_argument("--log", default="out/server.log")
    a = ap.parse_args()
    Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((a.bind, a.port), make_handler(Path(a.pages), a.log))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(Path(a.cert).expanduser(), Path(a.key).expanduser())
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()

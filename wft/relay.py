"""Pass-through between Claude Code and the Anthropic API that records what
Claude Code sends to the model.

Only request and response BODIES of /v1/messages are written, under
out/captures/ (git-ignored: they hold proprietary prompt text). Headers,
which carry the login token, are forwarded and never stored or printed.

Run:  python3 -m wft.relay --port 8446
Use:  ANTHROPIC_BASE_URL=http://127.0.0.1:8446 claude -p ...
"""
import argparse
import http.client
import itertools
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UPSTREAM = "api.anthropic.com"
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
       "te", "trailers", "transfer-encoding", "upgrade", "host",
       "content-length", "accept-encoding"}
_counter = itertools.count(1)
_lock = threading.Lock()


def make_handler(outdir):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _relay(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
            headers["Host"] = UPSTREAM
            headers["Accept-Encoding"] = "identity"   # keep the reply readable
            conn = http.client.HTTPSConnection(UPSTREAM, timeout=900)
            conn.request(self.command, self.path, body=body or None, headers=headers)
            resp = conn.getresponse()
            record = self.command == "POST" and self.path.split("?")[0].endswith("/v1/messages")
            stem = None
            if record:
                with _lock:
                    stem = outdir / f"{time.strftime('%Y%m%dT%H%M%S')}-{next(_counter):05d}"
                stem.with_suffix(".request.json").write_bytes(body)
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Connection", "close")
            self.end_headers()
            sink = open(stem.with_suffix(".response.txt"), "wb") if stem else None
            try:
                while True:
                    chunk = resp.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                    self.wfile.flush()
                    if sink:
                        sink.write(chunk)
                self.wfile.write(b"0\r\n\r\n")
            finally:
                if sink:
                    sink.close()
                conn.close()
            self.close_connection = True
            with open(outdir / "index.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                                     "method": self.command,
                                     "path": self.path.split("?")[0],
                                     "status": resp.status,
                                     "saved": stem.name if stem else None}) + "\n")

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = _relay

        def log_message(self, *args):
            pass

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8446)
    ap.add_argument("--out", default="out/captures")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    out.chmod(0o700)
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(out)).serve_forever()


if __name__ == "__main__":
    main()

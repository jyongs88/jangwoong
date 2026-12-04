"""Serve the slope dashboard and relay the official public slope feed."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


SLOPE_PATH = "/api/snowpark/slope"
OFFICIAL_API = "https://www.phoenixhnr.co.kr" + SLOPE_PATH
DASHBOARD = Path(__file__).with_name("slope-live.html")
MAX_RESPONSE = 1_048_576


def fetch_slopes():
    request = Request(OFFICIAL_API, headers={"Accept": "application/json"})
    with urlopen(request, timeout=10) as response:
        body = response.read(MAX_RESPONSE + 1)
    if len(body) > MAX_RESPONSE:
        raise ValueError("Official slope response exceeds the expected size")
    rows = json.loads(body)
    if not isinstance(rows, list) or not rows or not all(
        isinstance(row, dict)
        and isinstance(row.get("slopeNm"), str)
        and row["slopeNm"].strip()
        for row in rows
    ):
        raise ValueError("Unexpected official slope response")
    return json.dumps(rows, ensure_ascii=False).encode("utf-8")


class SlopeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/", "/slope-live.html"):
            self.send_payload(200, "text/html", DASHBOARD.read_bytes())
        elif path == SLOPE_PATH:
            try:
                body = fetch_slopes()
            except (URLError, OSError, ValueError) as error:
                self.log_error("Official slope request failed: %s", error)
                self.send_error(502, "Official slope feed unavailable")
                return
            self.send_payload(200, "application/json", body)
        else:
            self.send_error(404)

    def send_payload(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer((args.host, args.port), SlopeHandler) as server:
        print(f"http://{args.host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

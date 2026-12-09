#!/usr/bin/env python3
"""LongTail Scout demo server — stdlib only, no pip install.

Usage: python3 app.py [--port 8000]
Open http://localhost:8000
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from scout.clients import fetch_coingecko_trending, fetch_solana_pools, verify_mint
from scout.report import build_report
from scout.scoring import rank_pools

STATIC = Path(__file__).parent / "static"
_cache: dict = {}


def get_ranked(kind: str) -> tuple[list[dict], str]:
    if kind not in _cache:
        pools, source = fetch_solana_pools(kind)
        _cache[kind] = (rank_pools(pools, top=20), source)
    return _cache[kind]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path in ("/", "/index.html"):
            return self._send(200, (STATIC / "index.html").read_bytes(),
                              "text/html; charset=utf-8")
        if url.path == "/api/ranked":
            kind = q.get("kind", ["trending"])[0]
            if q.get("refresh"):
                _cache.pop(kind, None)
            ranked, source = get_ranked(kind)
            return self._send(200, json.dumps(
                {"source": source, "tokens": ranked}).encode())
        if url.path == "/api/report":
            ranked, source = get_ranked(q.get("kind", ["trending"])[0])
            return self._send(200, build_report(ranked, source).encode(),
                              "text/markdown; charset=utf-8")
        if url.path == "/api/verify":
            mint = q.get("mint", [""])[0]
            if not mint:
                return self._send(400, b'{"error":"mint required"}')
            return self._send(200, json.dumps(verify_mint(mint)).encode())
        if url.path == "/api/trending":
            return self._send(200, json.dumps(
                {"coins": fetch_coingecko_trending()}).encode())
        return self._send(404, b'{"error":"not found"}')

    def log_message(self, *a):  # quiet
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    print(f"LongTail Scout → http://localhost:{args.port}")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()

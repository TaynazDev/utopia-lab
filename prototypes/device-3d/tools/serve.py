"""Serve the prototype at http://localhost:8791 (or the port you give).

Like `python -m http.server`, but it answers byte-range requests, which the browser
needs to start the audio partway through a song (NOTES does, from any bar).

    .venv/bin/python prototypes/device-3d/tools/serve.py [port]
"""

from __future__ import annotations

import http.server
import os
import re
import sys
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Part:
    """`length` bytes of an open file, from where it was left."""

    def __init__(self, f, length: int):
        self.f, self.left = f, length

    def read(self, size: int = -1) -> bytes:
        if self.left <= 0:
            return b""
        data = self.f.read(self.left if size < 0 else min(size, self.left))
        self.left -= len(data)
        return data

    def close(self) -> None:
        self.f.close()


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")  # always check for a newer file, so a reload picks up every change
        super().end_headers()

    def send_head(self):
        wanted = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
        path = self.translate_path(self.path)
        if not wanted or os.path.isdir(path):
            return super().send_head()
        try:
            f = open(path, "rb")
        except OSError:
            self.send_error(404, "File not found")
            return None
        size = os.fstat(f.fileno()).st_size
        first, last = wanted.groups()
        if first:
            start, end = int(first), min(int(last), size - 1) if last else size - 1
        else:  # bytes=-N: the last N bytes
            start, end = max(0, size - int(last or 0)), size - 1
        if start > end or start >= size:
            f.close()
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        f.seek(start)
        return Part(f, end - start + 1)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
    server = http.server.ThreadingHTTPServer(("", port), partial(Handler, directory=str(ROOT)))
    print(f"utopia.lab prototype on http://localhost:{port}")
    server.serve_forever()

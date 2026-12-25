# SPDX-License-Identifier: GPL-3.0-or-later
"""Model downloads, against a little server on this computer that can be made to misbehave."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from utopialab.fetch import fetch

DATA = bytes(range(256)) * 9000


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        resumes, stop_at, asked = True, None, []

        def do_GET(self):
            want = self.headers.get("Range")
            Handler.asked.append(want)
            start = int(want[6:-1]) if want and Handler.resumes else 0
            body = DATA[start:]
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(body) if Handler.stop_at is None else Handler.stop_at))
            self.end_headers()
            self.wfile.write(body if Handler.stop_at is None else body[:Handler.stop_at])

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield Handler, f"http://127.0.0.1:{s.server_port}/model"
    s.shutdown()
    s.server_close()


@pytest.mark.parametrize("resumes", [True, False])
def test_a_stopped_download_is_finished_next_time(server, tmp_path, resumes):
    handler, url = server
    handler.stop_at = 1_000_000
    target = tmp_path / "models" / "m.ckpt"
    with pytest.raises(OSError, match="run it again"):
        fetch(url, target, len(DATA))
    assert not target.exists()   # half a model is never taken for a whole one
    handler.stop_at, handler.resumes, seen = None, resumes, []
    fetch(url, target, len(DATA), lambda have, size: seen.append(have / size))
    assert target.read_bytes() == DATA and handler.asked[-1] == "bytes=1000000-" and seen[-1] == 1
    asked = len(handler.asked)
    fetch(url, target, len(DATA))
    assert len(handler.asked) == asked   # already here


def test_leftovers_that_are_too_long_or_already_whole(server, tmp_path):
    _, url = server
    target = tmp_path / "m.ckpt"
    part = tmp_path / "m.ckpt.part"
    part.write_bytes(DATA + b"junk")
    assert fetch(url, target, len(DATA)).read_bytes() == DATA
    target.unlink()
    part.write_bytes(DATA)   # it finished, but the computer was switched off before it was renamed
    assert fetch(url, target, len(DATA)).read_bytes() == DATA

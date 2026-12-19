"""The visual sampler: `utopia sample` opens the song as a floating device (or in the browser).

The song's waveform scrolls sideways under a fixed window, like picking the part of a
song for an Instagram story: whatever sits in the window loops, and Keep turns it into
a Vital sampler preset (sampling.save). It runs on this Mac only (127.0.0.1, with a
one-off key in the address), needs no internet, and stops when the page is closed.
"""
from __future__ import annotations

import io
import json
import os
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

from . import sampling
from .style import accent_rgb

PAGE = Path(__file__).with_name("picker.html")
GRACE = 4.0   # seconds to wait after the page closes, in case it was only reloaded


class Sampler:
    """What the page asks for, kept apart from HTTP so it can be tested."""

    def __init__(self, folder: Path, report: dict, track: Path | None):
        self.folder, self.report, self.track = folder, report, track
        self.name = Path(report["source"]["file"]).stem
        self._audio: dict[str, sampling.Audio] = {}
        self._hits: dict[str, list] = {}
        self.lock = threading.Lock()

    def sources(self) -> list[str]:
        have = [s for s, (path, _) in sampling.SOURCES.items()
                if (path and (self.folder / path).is_file()) or (path is None and self.track and self.track.is_file())]
        return have

    def audio(self, source: str) -> sampling.Audio:
        if source not in sampling.SOURCES:
            raise ValueError(f"'{source}' isn't something to sample from")
        with self.lock:
            if source not in self._audio:
                self._audio[source] = sampling.source_audio(self.folder, source, self.track)
            return self._audio[source]

    def info(self) -> dict:
        tempo = self.report.get("tempo") or {}
        grid = {"bpm": tempo.get("exact_bpm") or tempo.get("bpm"), "origin": tempo.get("bar_one") or 0.0,
                "beats_per_bar": tempo.get("beats_per_bar") or 4} if tempo.get("bpm") else None
        return {"name": self.name, "sources": self.sources(), "bpm": tempo.get("bpm"), "grid": grid,
                "key": (self.report.get("key") or {}).get("name"), "accent": "#%02x%02x%02x" % accent_rgb()}

    def hits(self, source: str) -> dict:
        audio = self.audio(source)
        if source not in self._hits:
            self._hits[source] = sampling.candidates(self.report, source, audio)
        notes = []
        if source == "808":
            notes = self.report["bass"]["notes"]
        elif source == "synths":
            notes = (self.report.get("melody") or {}).get("notes") or []
        return {"hits": [{"start": c.start, "length": c.length, "note": c.note, "where": c.where}
                         for c in self._hits[source]],
                "notes": [{"start": n["start"], "end": n["end"], "note": n.get("note", "")} for n in notes],
                "seconds": audio.samples.shape[-1] / audio.sr}

    def wav(self, source: str) -> bytes:
        import soundfile as sf

        audio = self.audio(source)
        buf = io.BytesIO()
        sf.write(buf, np.atleast_2d(audio.samples).T, audio.sr, format="WAV", subtype="PCM_16")
        return buf.getvalue()

    def keep(self, source: str, start: float, length: float) -> Path:
        audio = self.audio(source)
        seconds = audio.samples.shape[-1] / audio.sr
        start = float(np.clip(start, 0, max(seconds - sampling.SHORTEST, 0)))
        cut = sampling.Cut(start, float(np.clip(length, sampling.SHORTEST, sampling.LONGEST)))
        return sampling.save(self.folder, self.name, source, audio, cut, self.report)


def serve(sampler: Sampler, source: str | None = None, open_page: bool = True, out=None,
          window: bool = True) -> int:
    """Run the page until it's closed (or Ctrl-C). Returns the exit code."""
    key = secrets.token_urlsafe(16)
    closing = threading.Event()
    timer: list[threading.Timer] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):   # quiet
            pass

        def _send(self, body: bytes, kind: str, code: int = 200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data, code: int = 200):
            self._send(json.dumps(data).encode(), "application/json", code)

        def _allowed(self, query) -> bool:
            if self.headers.get("X-Key") == key or query.get("k", [""])[0] == key:
                for t in timer:
                    t.cancel()   # the page is still open (it was reloaded)
                return True
            self._json({"error": "not allowed"}, 403)
            return False

        def do_GET(self):
            url = urlparse(self.path)
            q = parse_qs(url.query)
            if not self._allowed(q):
                return
            try:
                if url.path == "/":
                    html = PAGE.read_text().replace("__KEY__", key).replace("__SOURCE__", json.dumps(source))
                    self._send(html.encode(), "text/html; charset=utf-8")
                elif url.path == "/info":
                    self._json(sampler.info())
                elif url.path == "/hits":
                    self._json(sampler.hits(q["source"][0]))
                elif url.path == "/audio":
                    self._send(sampler.wav(q["source"][0]), "audio/wav")
                else:
                    self._json({"error": "not found"}, 404)
            except (ValueError, FileNotFoundError, KeyError) as e:
                self._json({"error": str(e)}, 400)

        def do_POST(self):
            url = urlparse(self.path)
            if not self._allowed(parse_qs(url.query)):
                return
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            try:
                if url.path == "/keep":
                    path = sampler.keep(body["source"], float(body["start"]), float(body["length"]))
                    if out is not None:
                        print(out.good("✓ ") + sampling._home(path))
                    self._json({"path": str(path), "short": sampling._home(path), "file": path.name})
                elif url.path == "/reveal":
                    path = Path(body["path"])
                    if sys.platform == "darwin" and path.is_file() and sampler.folder in path.parents:
                        subprocess.run(["open", "-R", str(path)], check=False)
                    self._json({})
                elif url.path == "/bye":
                    t = threading.Timer(GRACE, closing.set)
                    timer.append(t)
                    t.start()
                    self._json({})
                else:
                    self._json({"error": "not found"}, 404)
            except (ValueError, FileNotFoundError, KeyError) as e:
                self._json({"error": str(e)}, 400)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True   # an open connection from the page mustn't keep the program running after it closes
    address = f"http://127.0.0.1:{server.server_port}/?k={key}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    floating = window and open_page and _can_float()
    if out is not None:
        where = "a floating window" if floating else "your browser"
        print(out.head("✶ Sample a sound") + out.dim(f"  ·  {sampler.name}  ·  open in {where}"))
        print(out.dim("  scroll the song under the window, Keep saves it. Close it (or Ctrl-C here) when done."))
        if not floating:
            print(out.dim("  ") + out.under(address) if hasattr(out, "under") else address, flush=True)
    try:
        if floating:
            _float(address, sampler.name)   # returns when the window is closed
        else:
            if open_page:
                webbrowser.open(address)
            closing.wait()
    except KeyboardInterrupt:
        print()
    finally:
        server.shutdown()
        server.server_close()
    return 0


def _can_float() -> bool:
    try:
        import webview  # noqa: F401  (pywebview: the Mac's own WebKit in a window of its own)
    except ImportError:
        return False
    return sys.platform == "darwin"


def _float(address: str, name: str) -> None:
    """Show the page as the device alone: no title bar, see-through around its rounded corners.
    The page's own keys close, minimise and pin it (window.pywebview.api)."""
    import webview

    webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = True   # the device's body drags it, its keys don't
    held = []

    def later(job, wait=0.0):   # window jobs wait for the Mac's main thread: never make the page wait with them (it froze)
        timer = threading.Timer(wait, job)
        timer.daemon = True
        timer.start()

    class Keys:   # what the page can ask of the window
        def close(self):   # after the key's answer has gone back to the page, or that answer waits forever
            later(held[0].destroy, 0.25)

        def minimise(self):
            later(held[0].minimize)

        def fit(self, width, height):   # the page asks for the size that holds the device exactly
            later(lambda: (held[0].resize(int(width), int(height)), _keep_shape(held[0], width, height)))

        def pin(self, on):
            later(lambda: setattr(held[0], "on_top", bool(on)))
            return bool(on)

    try:   # about a third of the screen's width: a small unit on the desk, scaled up by its grip or ⌘ +
        width = int(min(600, webview.screens[0].width * 0.36))
    except (IndexError, AttributeError):
        width = 530
    held.append(webview.create_window(f"{name} · utopia.lab sample", address + "&float=1", js_api=Keys(),
                                      width=width, height=int(width * 0.57), min_size=(380, 220), frameless=True,
                                      transparent=True, easy_drag=False, background_color="#000000"))
    webview.start()
    for t in threading.enumerate():   # anything pywebview left waiting on the closed page gets a moment, then is let go
        if t is not threading.current_thread() and not t.daemon:
            t.join(1.0)
    if any(t.is_alive() and not t.daemon for t in threading.enumerate() if t is not threading.current_thread()):
        sys.stdout.flush()
        os._exit(0)


def _keep_shape(window, width, height) -> None:
    """Lock the window to the device's shape, so dragging an edge scales it rather than leaving empty glass."""
    try:
        import AppKit
        from PyObjCTools import AppHelper

        AppHelper.callAfter(lambda: window.native.setContentAspectRatio_(AppKit.NSMakeSize(width, height)))
    except Exception:   # only a nicety: without it the page still zooms to fit
        pass

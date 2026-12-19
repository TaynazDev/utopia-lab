"""The visual sampler page: what it serves, and that only the page that was opened can use it."""
import json
import threading
import urllib.error
import urllib.request

import numpy as np
import soundfile as sf

from utopialab import picker, sampling

from test_sampling import SR, track  # noqa: F401  (the fixture)


def _start(sampler, monkeypatch):
    """Run serve() on a thread and hand back its address."""
    seen = {}
    monkeypatch.setattr(picker.webbrowser, "open", lambda url: seen.setdefault("url", url))

    class Out:
        def __getattr__(self, name):
            return lambda text="": text
    monkeypatch.setattr(picker, "GRACE", 0.1)
    thread = threading.Thread(target=picker.serve, args=(sampler, "808"), kwargs={"out": Out(), "window": False}, daemon=True)
    thread.start()
    for _ in range(500):   # the first start imports a lot
        if "url" in seen:
            break
        threading.Event().wait(0.02)
    return seen["url"], thread


def test_the_sampler_lists_hits_notes_and_audio(track):  # noqa: F811
    folder, report = track
    s = picker.Sampler(folder, report, None)
    assert s.sources() == ["808"]
    got = s.hits("808")
    assert [h["note"] for h in got["hits"]] == ["A1", "E1"]
    assert got["seconds"] == 4.0 and len(got["notes"]) == 2
    data, sr = sf.read(__import__("io").BytesIO(s.wav("808")))
    assert sr == SR and data.shape == (SR * 4, 2)


def test_keep_replaces_the_parts_last_sample(track):  # noqa: F811
    folder, report = track
    s = picker.Sampler(folder, report, None)
    first = s.keep("808", 0.0, 1.0)
    second = s.keep("808", 2.0, 99)          # too long: held to the longest cut
    assert first.name == second.name == "Song 808 (sampled).vital"
    assert [f.name for f in (folder / "Vital").glob("*(sampled).vital")] == ["Song 808 (sampled).vital"]
    preset = json.loads(second.read_text())
    assert preset["settings"]["sample"]["length"] == int(2.0 * SR)   # only what's left of the song


def test_the_page_needs_its_key_and_stops_when_closed(track, monkeypatch):  # noqa: F811
    folder, report = track
    url, thread = _start(picker.Sampler(folder, report, None), monkeypatch)
    base, key = url.split("/?k=")
    page = urllib.request.urlopen(url).read().decode()
    assert key in page and '"808"' in page and "__KEY__" not in page
    try:
        urllib.request.urlopen(base + "/info")
        assert False, "no key should be refused"
    except urllib.error.HTTPError as e:
        assert e.code == 403
    ask = urllib.request.Request(base + "/keep", json.dumps({"source": "808", "start": 2.0, "length": 1}).encode(),
                                 {"X-Key": key, "Content-Type": "application/json"})
    saved = json.loads(urllib.request.urlopen(ask).read())
    assert saved["file"] == "Song 808 (sampled).vital"
    urllib.request.urlopen(urllib.request.Request(base + f"/bye?k={key}", b"", method="POST"))
    thread.join(5)
    assert not thread.is_alive()


def test_it_floats_in_its_own_window_when_it_can(track, monkeypatch):  # noqa: F811
    folder, report = track
    opened = []
    monkeypatch.setattr(picker, "_can_float", lambda: True)
    monkeypatch.setattr(picker, "_float", lambda address, name: opened.append((address, name)))
    monkeypatch.setattr(picker.webbrowser, "open", lambda url: opened.append("browser"))
    assert picker.serve(picker.Sampler(folder, report, None), "808") == 0   # returns once the window closes
    (address, name), = opened
    assert name == "Song" and "/?k=" in address


def test_without_pywebview_it_opens_the_browser(track, monkeypatch):  # noqa: F811
    import builtins

    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__",
                        lambda name, *a, **k: (_ for _ in ()).throw(ImportError(name)) if name == "webview" else real(name, *a, **k))
    assert picker._can_float() is False


def test_the_page_has_its_window_keys():
    page = picker.PAGE.read_text()
    for key in ('id="pin"', 'id="mini"', 'id="shut"', "pywebview-drag-region", "win().pin("):
        assert key in page

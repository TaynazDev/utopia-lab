"""utopia sample: picking a cut by ear and turning it into a Vital sampler preset."""
import json

import numpy as np
import pytest
import soundfile as sf

from utopialab import sampling
from utopialab.audio import Audio

SR = 22050


@pytest.fixture
def track(tmp_path, monkeypatch):
    """A results folder with an 808 stem (two notes) and its report."""
    monkeypatch.setattr(sampling.Player, "play", lambda self, piece, sr: None)   # silent tests
    t = np.arange(SR * 4) / SR
    f = np.where(t < 2, 55.0, 41.2)                                             # A1, then E1
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-(t % 2) / 1.0)
    (tmp_path / "stems").mkdir()
    sf.write(tmp_path / "stems" / "bass.wav", np.stack([y, y], 1), SR)
    report = {"source": {"file": "Song.wav"},
              "bass": {"notes": [{"start": 0.0, "end": 2.0, "pitch": 33, "cents": 0, "note": "A1", "where": "1.1.1"},
                                 {"start": 2.0, "end": 4.0, "pitch": 28, "cents": 10, "note": "E1", "where": "2.1.1"}]}}
    return tmp_path, report


def test_times():
    assert sampling.parse_time("54.6") == 54.6
    assert sampling.parse_time("0:54.6") == pytest.approx(54.6)
    with pytest.raises(ValueError):
        sampling.parse_time("soon")


def test_the_list_holds_the_808_notes(track):
    folder, report = track
    audio = sampling.source_audio(folder, "808", None)
    hits = sampling.candidates(report, "808", audio)
    assert [(h.start, h.note) for h in hits] == [(0.0, "A1"), (2.0, "E1")]


def test_a_cut_is_saved_in_tune_from_the_note_it_sits_on(track):
    folder, report = track
    audio = sampling.source_audio(folder, "808", None)
    path = sampling.save(folder, "Song", "808", audio, sampling.Cut(2.1, 1.0), report)
    s = json.loads(path.read_text())["settings"]
    assert path.name == "Song 808 (sampled).vital"
    assert s["sample_transpose"] == 60 - 28 and s["sample_tune"] == pytest.approx(-0.1)
    assert s["sample"]["length"] == SR


def test_scrubbing_moves_the_start_and_length(track, monkeypatch, capsys):
    folder, report = track
    audio = sampling.source_audio(folder, "808", None)
    keys = iter(["right", "right", ".", "up", "down", "down", "\n"])
    monkeypatch.setattr(sampling, "_keys", lambda: keys)
    cut = sampling.scrub(audio, sampling.Cut(1.0, 1.0), sampling.Player(), _Plain(), "808")
    assert cut.start == pytest.approx(1.12) and cut.length == pytest.approx(0.95)


def test_q_goes_back_without_a_cut(track, monkeypatch):
    folder, report = track
    audio = sampling.source_audio(folder, "808", None)
    monkeypatch.setattr(sampling, "_keys", lambda: iter(["left", "q"]))
    assert sampling.scrub(audio, sampling.Cut(1.0, 1.0), sampling.Player(), _Plain(), "808") is None


def test_a_missing_stem_is_explained(track):
    folder, _ = track
    with pytest.raises(FileNotFoundError, match="no vocals stem"):
        sampling.source_audio(folder, "vocals", None)


def test_the_strip_shows_a_fading_hit():
    piece = np.exp(-np.arange(SR) / SR * 5)[None, :]
    bars = sampling.strip(piece, width=8)
    assert bars[0] == "█" and bars[-1] in "▁▂"


class _Plain:
    def __getattr__(self, _):
        return lambda text: text

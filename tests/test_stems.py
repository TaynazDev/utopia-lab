"""Stem splitting with Demucs: saving the stems and reusing them.

How accurate the analysis is with stems is checked in test_full.py.
"""

import json

import pytest

from utopialab import example, stems
from utopialab.pipeline import analyze

pytestmark = pytest.mark.slow


def test_stems_are_saved_and_reused(tmp_path):
    track = example.make()
    path = tmp_path / "example_track.wav"
    example.save(track, path)
    out = tmp_path / "results"

    messages = []
    report, _, folder = analyze(path, out, say=messages.append)
    assert any("splitting stems with Demucs" in m for m in messages)
    assert report["stems"]["passes"] == stems.PASSES
    shares = report["stems"]["share"]
    assert shares["bass"] > shares["drums"] > shares["vocals"]
    for name in stems.NAMES:
        assert (folder / "stems" / f"{name}.wav").is_file()

    # A second run reuses them, and reads the same answers.
    messages = []
    again, _, _ = analyze(path, out, say=messages.append)
    assert any("saved last time" in m for m in messages)
    assert again["bass"] == report["bass"] and again["drums"] == report["drums"]

    # Asking for a different number of passes, or a fresh split, splits again.
    messages = []
    analyze(path, out, passes=1, say=messages.append)
    assert not any("saved last time" in m for m in messages)
    assert json.loads((folder / "report.json").read_text())["stems"]["passes"] == 1
    messages = []
    analyze(path, out, passes=1, fresh=True, say=messages.append)
    assert not any("saved last time" in m for m in messages)


def test_present_tells_parts_from_leakage():
    track = example.make()
    from utopialab.audio import Audio

    parts = {"drums": Audio(track.parts["drums"], track.sr), "bass": Audio(track.parts["bass"], track.sr),
             "other": Audio(track.parts["other"], track.sr), "vocals": Audio(track.parts["other"] * 0.01, track.sr)}
    assert stems.present(parts) == {"drums", "bass", "other"}

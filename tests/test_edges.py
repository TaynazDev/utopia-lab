"""Awkward input: silence, tiny clips, missing parts, mono files, long silent intros.

Each one runs the whole analysis with stems. The point is that nothing crashes
and the report says plainly what isn't there.
"""

import json

import numpy as np
import pytest
import soundfile as sf

from utopialab import example
from utopialab.pipeline import analyze

pytestmark = pytest.mark.slow


def run(tmp_path, samples, sr=44100, name="clip.wav"):
    path = tmp_path / name
    sf.write(str(path), np.asarray(samples, dtype=np.float32).T, sr)
    report, text, folder = analyze(path, tmp_path / "results", say=lambda _: None)
    def refuse(word):
        raise ValueError(f"report.json holds {word}, which strict JSON readers reject")

    saved = json.loads((folder / "report.json").read_text(), parse_constant=refuse)
    assert saved["source"]["file"] == name
    assert (folder / "recipe.md").read_text().startswith("# How to make a beat like")
    return report, text, folder


def test_silence(tmp_path):
    report, text, _ = run(tmp_path, np.zeros((2, 10 * 44100)))
    assert report["bass"]["notes"] == []
    assert "no 808 or bass line found" in text
    assert not report["drums"]["hits"] and not report["melody"]["notes"]
    assert report["mix"]["lufs"] is None and "MIX     The track is silent" in text


def test_a_blip(tmp_path):
    report, text, _ = run(tmp_path, 0.5 * np.ones((2, 4410)))  # a tenth of a second
    assert report["mix"]["lufs"] is None and "too short" in text


def test_two_second_clip(tmp_path):
    track = example.make()
    report, _, _ = run(tmp_path, track.mix[:, int(3.5 * track.sr):int(5.5 * track.sr)])
    assert report["tempo"]["bpm"] > 0


def test_drums_only(tmp_path):
    track = example.make()
    report, text, _ = run(tmp_path, track.parts["drums"])
    assert report["tempo"]["bpm"] == 140
    assert report["drums"]["counts"]["kick"] >= 30
    assert report["bass"]["notes"] == [] and "no 808 or bass line found" in text
    assert not report["melody"]["notes"] and not report["chords"]["chords"]
    assert {p for s in report["arrangement"] for p in s["parts"]} == {"drums"}


def test_no_drums(tmp_path):
    track = example.make()
    report, _, _ = run(tmp_path, track.parts["bass"] + track.parts["other"])
    assert report["key"]["name"] == "F minor"
    assert len(report["bass"]["notes"]) >= 45
    assert sum(report["drums"]["counts"].values()) <= 10
    assert [c["name"] for c in report["chords"]["progression"]] == ["Fm", "Fm", "D♭", "E♭"]


def test_mono_file(tmp_path):
    track = example.make()
    report, _, folder = run(tmp_path, track.mix.mean(axis=0, keepdims=True))
    assert report["tempo"]["bpm"] == 140 and report["key"]["name"] == "F minor"
    assert report["mix"]["width"] and (folder / "stems" / "bass.wav").is_file()


def test_long_silent_intro(tmp_path):
    track = example.make()
    lead = 9.0
    padded = np.concatenate([np.zeros((2, int(lead * track.sr))), track.mix], axis=1)
    report, _, _ = run(tmp_path, padded)
    assert report["tempo"]["bpm"] == 140
    beats = (report["tempo"]["bar_one"] - (track.bar_one + lead)) / (60 / 140)
    assert abs(beats - 4 * round(beats / 4)) < 0.05  # bar 1 still falls on a real downbeat

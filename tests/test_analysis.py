"""Checks each step against the example track, whose answers are known exactly.

These use the example's separate parts (drums, bass, other) in place of stems,
so they run in seconds. test_stems.py runs the real stem split.
"""

import librosa
import numpy as np
import pytest

from utopialab import bass, example, key, tempo


def mono(x: np.ndarray, sr: int, target: int) -> np.ndarray:
    return librosa.resample(x.mean(axis=0), orig_sr=sr, target_sr=target).astype(np.float32)


def score_bass(notes, truth, tolerance=0.03):
    """How many true notes were found with the right start, pitch and slide."""
    found = right = slides = 0
    for t in truth:
        match = [n for n in notes if abs(n.start - t.start) < tolerance]
        if not match:
            continue
        found += 1
        right += match[0].pitch == t.pitch
        if t.glide_to is not None and match[0].glides and match[0].glides[0].pitch == t.glide_to:
            slides += 1
    extra = sum(not any(abs(n.start - t.start) < tolerance for t in truth) for n in notes)
    return found, right, slides, extra


@pytest.mark.parametrize("bpm", [92, 128, 140, 160])
def test_tempo_and_bar_one(bpm):
    track = example.make(bpm=bpm)
    drums = mono(track.parts["drums"], track.sr, tempo.SR)
    other = mono(track.parts["other"], track.sr, tempo.SR)
    notes = [(n.start, n.end - n.start) for n in track.bass_notes]
    grid = tempo.estimate(drums, bass_notes=notes, harmony=other)
    assert grid.bpm == bpm
    assert abs(grid.origin - track.bar_one) < 0.015
    assert grid.fit > 0.9


@pytest.mark.parametrize("bpm", [75, 174])
def test_half_and_double_time_are_offered(bpm):
    track = example.make(bpm=bpm)
    grid = tempo.estimate(mono(track.parts["drums"], track.sr, tempo.SR))
    assert bpm in [grid.bpm] + grid.alternatives


@pytest.mark.parametrize("tonic,mode", [
    ("F", "minor"), ("A", "minor"), ("C#", "minor"), ("G", "minor"),
    ("D", "major"), ("Bb", "major"), ("E", "major"), ("Eb", "major"),
])
def test_key(tonic, mode):
    track = example.make(tonic=tonic, mode=mode)
    melodic = mono(track.parts["other"] + track.parts["bass"], track.sr, key.SR)
    found = key.detect(melodic)
    assert (found.pc, found.mode) == (example.PITCH_CLASSES[track.tonic], mode)
    assert found.strength == "strong"
    assert abs(found.tuning_cents) < 10


@pytest.mark.parametrize("bpm", [92, 140, 160])
def test_808_line(bpm):
    track = example.make(bpm=bpm)
    notes = bass.trace(track.parts["bass"].mean(axis=0), track.sr)
    found, right, slides, extra = score_bass(notes, track.bass_notes)
    assert (found, right, slides, extra) == (56, 56, 14, 0)
    errors = [min(abs(n.start - t.start) for n in notes) for t in track.bass_notes]
    assert max(errors) < 0.015
    glide_ms = [g.time * 1000 for n in notes for g in n.glides]
    assert abs(np.median(glide_ms) - example.GLIDE_TIME * 1000) < 15
    measured = [n.cents for n in notes if n.cents is not None]
    assert len(measured) > 30 and max(abs(c) for c in measured) < 3  # the example is in tune


def test_808_line_at_drum_and_bass_speed():
    # At 174 BPM some slides start within 90 ms of the note; those come out as
    # starting on the slide's target. Everything else should still be found.
    track = example.make(bpm=174)
    notes = bass.trace(track.parts["bass"].mean(axis=0), track.sr)
    found, right, slides, extra = score_bass(notes, track.bass_notes)
    assert found == 56 and right >= 50 and slides >= 11 and extra == 0


def test_silence_has_no_808():
    assert bass.trace(np.zeros(44100 * 3, dtype=np.float32), 44100) == []

"""Joining YourMT3+'s two runs (nets/yourmt3.py), and reading a real part with it."""
from pathlib import Path

import numpy as np
import pytest

from utopialab.nets import yourmt3
from utopialab.nets.yourmt3 import SEG, join

HALF = SEG / 2


def test_a_held_note_cut_at_a_chunk_edge_gets_its_length_back():
    a = [[1.5, SEG, 60, 100]]                  # run a stops at its chunk edge
    b = [[1.5, 3.4, 60, 100]]                  # run b heard it whole
    assert join(a, b) == [[1.5, 3.4, 60, 100]]


def test_the_rest_of_a_held_note_is_joined_on_not_a_new_note():
    a = [[0.2, SEG, 60, 100], [SEG, 3.0, 60, 100]]   # run a: cut, then the rest
    b = [[0.2, 1.0, 64, 100]]
    out = join(a, b)
    assert [n for n in out if n[2] == 60] == [[0.2, 3.0, 60, 100]]


def test_notes_both_runs_heard_are_one_note():
    a = [[0.3, 0.7, 60, 100], [0.3, 0.7, 64, 100]]
    b = [[0.31, 0.72, 60, 100], [0.3, 0.7, 64, 100]]
    out = join(a, b)
    assert len(out) == 2
    assert next(n for n in out if n[2] == 60)[1] == pytest.approx(0.71)   # neither was cut: the ends averaged


def test_a_note_only_one_run_heard_is_kept():
    out = join([[0.5, 1.0, 60, 100]], [[3.3, 3.9, 67, 100]])
    assert [n[2] for n in out] == [60, 67]


def test_repeated_notes_stay_apart():
    a = [[0.5, 0.9, 60, 100], [1.1, 1.5, 60, 100]]
    assert join(a, []) == a



@pytest.mark.slow
@pytest.mark.skipif(not yourmt3.downloaded(), reason="YourMT3+'s weights aren't downloaded")
def test_it_reads_held_chords_with_their_lengths():
    """Three organ chords; the last is held 3.9 s, across two of the model's chunk edges."""
    from mir_eval.transcription import precision_recall_f1_overlap as prf

    sr = 22050
    t = np.arange(sr * 8) / sr
    truth = [(0.0, 1.9, 57), (0.0, 1.9, 60), (0.0, 1.9, 64), (2.0, 3.9, 55), (2.0, 3.9, 59), (2.0, 3.9, 62),
             (4.0, 7.9, 53), (4.0, 7.9, 57), (4.0, 7.9, 60)]
    y = np.zeros_like(t)
    for s, e, p in truth:
        on = (t >= s) & (t < e)
        fade = np.minimum(1, (t[on] - s) / 0.01) * np.minimum(1, (e - t[on]) / 0.02)
        f = 440 * 2 ** ((p - 69) / 12)
        y[on] += 0.15 * fade * sum(np.sin(2 * np.pi * k * f * t[on]) / k ** 1.5 for k in range(1, 6))

    found = yourmt3.notes(y, sr)
    ref = np.array([[s, e] for s, e, _ in truth]), np.array([440 * 2 ** ((p - 69) / 12) for *_, p in truth])
    est = np.array([[n.start, n.end] for n in found]), np.array([440 * 2 ** ((n.pitch - 69) / 12) for n in found])
    assert prf(*ref, *est, onset_tolerance=0.05, offset_ratio=0.2)[2] >= 0.85


def test_the_vote_drops_notes_basic_pitch_never_heard():
    from utopialab.harmony import Note
    from utopialab.pipeline import _vote

    found = [Note(0.0, 1.0, 60, 100), Note(0.0, 1.0, 64, 100), Note(1.0, 2.0, 67, 100), Note(2.0, 3.0, 71, 100)]
    played = [Note(0.01, 0.9, 60, 90), Note(0.03, 0.5, 64, 90), Note(0.5, 2.5, 67, 90)]   # 67 already ringing
    assert [n.pitch for n in _vote(found, played)] == [60, 64, 67]


def test_the_vote_stays_out_where_basic_pitch_barely_hears_the_part():
    from utopialab.harmony import Note
    from utopialab.pipeline import _vote

    found = [Note(t, t + 1, 60 + t, 100) for t in range(10)]
    played = [Note(0.0, 1.0, 60, 90)]   # a soft pad: Basic Pitch heard 1 note in 10
    assert _vote(found, played) == found

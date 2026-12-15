"""The note readers picked per stem: Transkun for piano, RMVPE for vocals (piano.py, lead.voice)."""

import numpy as np
import pytest

from utopialab import lead, piano
from utopialab.nets import rmvpe

SR = 22050


def _piano_tone(pitch, length):
    """A struck string: harmonics that fade, the high ones first."""
    t = np.arange(int(length * SR)) / SR
    f = 440 * 2 ** ((pitch - 69) / 12)
    return sum(np.sin(2 * np.pi * f * h * t) * 0.5 ** h * np.exp(-t * h / 0.6) for h in range(1, 8)) \
        * np.minimum(1, t / 0.002)


def _sung(pitch, length):
    """An 'ah' with vibrato: harmonics shaped by one vowel formant around 700 Hz."""
    t = np.arange(int(length * SR)) / SR
    f = 440 * 2 ** ((pitch - 69 + 0.3 * np.sin(2 * np.pi * 5.5 * t)) / 12)
    phase = np.cumsum(f) / SR
    y = sum(np.sin(2 * np.pi * h * phase) * np.exp(-((h * f - 700) / 300) ** 2) for h in range(1, 25))
    return y * np.minimum(1, t / 0.03) * np.minimum(1, (len(t) - np.arange(len(t))) / (0.03 * SR))


@pytest.mark.skipif(not piano.available(), reason="Transkun isn't installed")
def test_piano_notes_come_out_one_each():
    tune = (60, 64, 67, 72)
    y = np.concatenate([_piano_tone(p, 0.5) for p in tune]).astype(np.float32) * 0.3
    found = piano.notes(y, SR)
    assert [n.pitch for n in found] == list(tune)
    assert max(abs(n.start - 0.5 * i) for i, n in enumerate(found)) < 0.03


@pytest.mark.skipif(not rmvpe.downloaded(), reason="RMVPE isn't downloaded")
def test_a_sung_line_with_vibrato_reads_as_its_notes():
    tune = (57, 60, 62, 57)
    y = np.concatenate([_sung(p, 0.6) for p in tune]).astype(np.float32) * 0.2
    found = lead.voice(y, SR)
    assert [n.pitch for n in found] == list(tune)
    assert max(abs(n.start - 0.6 * i) for i, n in enumerate(found)) < 0.05


def test_rmvpe_decodes_its_bins_to_hertz():
    # One frame whose salience peaks on bin 180: 1997.38 + 20 * 180 cents above 10 Hz.
    salience = np.zeros((2, 360), dtype=np.float32)
    salience[0, 179:182] = (0.5, 1.0, 0.5)
    hz = rmvpe._decode(salience)
    assert abs(hz[0] - 10 * 2 ** ((1997.3794 + 3600) / 1200)) < 0.5
    assert hz[1] == 0  # nothing there: no pitch

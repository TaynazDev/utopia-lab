"""Reading drum hits from each kit piece's own track (drumparts.read).

The split itself (DrumSep) is checked against audio-separator and true hits in
the model tests; these build piece tracks by hand, so no model is needed.
"""

import numpy as np

from utopialab import drumparts
from utopialab.audio import Audio

SR = 44100


def _hits(times, sound, n=None, gain=1.0):
    y = np.zeros(n or int(SR * 4.5), dtype=np.float32)
    for t in times:
        i = int(t * SR)
        y[i:i + len(sound)] += gain * sound[:len(y) - i]
    return y


def _kick():
    t = np.arange(int(0.3 * SR)) / SR
    return (np.sin(2 * np.pi * (50 * t + 110 * 0.03 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.12)).astype(np.float32)


def _hat(seed=0):
    noise = np.random.default_rng(seed).standard_normal(int(0.05 * SR)).astype(np.float32)
    return np.diff(noise, prepend=0.0) * np.exp(-np.arange(len(noise)) / SR / 0.01) * 0.5


def _audio(y):
    return Audio(np.stack([y, y]), SR)


def test_each_piece_reads_its_own_hits():
    kicks = [0.5, 1.5, 2.5, 3.5]
    hats = [0.5 + i * 0.25 for i in range(16)]
    pieces = {"kick": _audio(_hits(kicks, _kick())), "hats": _audio(_hits(hats, _hat()))}
    playing, hits = drumparts.read(pieces)
    assert set(playing) == {"kick", "hats"}
    found = {kind: [h.time for h in hits if h.kind == kind] for kind in ("kick", "hat")}
    assert len(found["kick"]) == 4 and len(found["hat"]) == 16
    assert max(abs(a - b) for a, b in zip(found["kick"], kicks)) < 0.02


def test_leakage_and_noise_tracks_are_left_out():
    kicks = [0.5, 1.5, 2.5, 3.5]
    hats = [0.5 + i * 0.25 for i in range(16)]
    pieces = {
        "kick": _audio(_hits(kicks, _kick())),
        "hats": _audio(_hits(hats, _hat())),
        # a toms track holding only a quiet copy of the kicks: leakage
        "toms": _audio(_hits(kicks, _kick(), gain=0.1)),
        # a cymbal track 40 dB under everything else: noise
        "cymbals": _audio(_hits(hats[::2], _hat(1), gain=0.01)),
    }
    playing, hits = drumparts.read(pieces)
    assert set(playing) == {"kick", "hats"}
    assert not any(h.kind in ("tom", "cymbal") for h in hits)

"""The answers the example track was built from, to check the analysis against."""

from __future__ import annotations

import dataclasses

import numpy as np

from utopialab import example
from utopialab.tempo import Grid


def bars_of(track) -> int:
    """How many bars the example was made with (it ends with 2 s of tail)."""
    seconds = track.parts["drums"].shape[1] / track.sr - 2.0 - track.bar_one
    return int(round(seconds / (4 * 60 / track.bpm)))


def drum_truth(track) -> list[tuple[float, str]]:
    """(time, kind) for every hit the example plays."""
    beat = 60 / track.bpm
    intro = track.first_808_bar - 1
    out = []

    def at(b, x):
        return track.bar_one + b * 4 * beat + x * beat

    for b in range(bars_of(track)):
        m, full = b - intro, b >= intro
        hats = [i * 0.5 for i in range(8)]
        if full and m % 4 == 1:
            hats = [i * 0.5 for i in range(6)] + [3 + i * 0.25 for i in range(4)]
        elif full and m % 4 == 3:
            hats = [i * 0.5 for i in range(7)] + [3.5 + i / 6 for i in range(3)]
        out += [(at(b, h), "hat") for h in hats]
        if full:
            out += [(at(b, k), "kick") for k in (0.0, 1.5) + ((3.25,) if m % 2 else ())]
            out.append((at(b, 2.0), "snare"))
    return out


def melody_truth(track) -> list[tuple[float, int]]:
    """(time, MIDI pitch) of every bell note."""
    beat = 60 / track.bpm
    home = example.PITCH_CLASSES[track.tonic]
    tune = example.MELODIES[track.mode]
    out = []
    for b in range(bars_of(track)):
        for i, step in enumerate(tune[(b % 2) * 8:(b % 2) * 8 + 8]):
            if step is not None:
                out.append((track.bar_one + (4 * b + i * 0.5) * beat, 72 + home + step))
    return out


def chord_truth(track) -> list[tuple[int, str]]:
    """(root pitch class, "" or "m") for each bar."""
    home = example.PITCH_CLASSES[track.tonic]
    progression = example.PROGRESSIONS[track.mode]
    return [((home + root) % 12, "m" if quality == "min" else "")
            for root, quality in (progression[b % len(progression)] for b in range(bars_of(track)))]


def grid_for(track) -> Grid:
    return Grid(float(track.bpm), 60 / track.bpm, track.bar_one, [], 1.0, 1.0)


def distorted(track, drive_808: float = 8.0, drive_synths: float = 6.0):
    """The same track with its 808 and synths pushed through heavy distortion, the
    way a lot of rage and distorted trap is made. The drums stay clean."""
    def drive(x, amount):
        return np.tanh(amount * x / np.abs(x).max()) / np.tanh(amount)

    parts = {"drums": track.parts["drums"],
             "bass": 0.5 * drive(track.parts["bass"], drive_808),
             "other": 0.35 * drive(track.parts["other"], drive_synths)}
    gain = 0.9 / np.abs(sum(parts.values())).max()
    return dataclasses.replace(track, parts={k: (v * gain).astype(np.float32) for k, v in parts.items()})


def score_hits(found_times, wanted_times, window: float = 0.025) -> tuple[int, int]:
    """(how many wanted times were found, how many found times match nothing)."""
    right = sum(any(abs(f - w) < window for f in found_times) for w in wanted_times)
    extra = sum(not any(abs(f - w) < window for w in wanted_times) for f in found_times)
    return right, extra

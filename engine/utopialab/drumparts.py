"""The drum stem split into kit pieces, and each piece's hits read from its own track.

DrumSep (see nets/run.py) splits the drum stem into kick, snare, toms, hi-hat,
ride and crash. We keep ride and crash together as cymbals. Then each piece's
hits are found on that piece's own track, where nothing else is playing. On
beats built from Logic's drum kits, with the true hits known, this found
hi-hats and snares far more reliably than reading the whole drum stem:

- kick: find hits on the kick track, keep the ones that sound like kicks
  (the track still holds a little of the other drums)
- every other piece: every hit on its track within GATE dB of its usual level

A piece whose track holds only leakage from the others is left out: leakage
only sounds when another piece hits, and is clearly quieter than it.
"""

from __future__ import annotations

import numpy as np

from . import drums
from .audio import Audio
from .drums import Hit

# Our track name: DrumSep's stems that go on it.
PIECES = {"kick": ("kick",), "snare": ("snare",), "toms": ("toms",), "hats": ("hh",), "cymbals": ("ride", "crash")}
# What a hit on each track is called, when the reader doesn't say better.
KIND = {"kick": "kick", "snare": "snare", "toms": "tom", "hats": "hat", "cymbals": "cymbal"}
# Which of the reader's own names it may keep on each track (others become KIND).
KEEP = {"kick": {"kick"}, "snare": {"snare", "perc"}, "hats": {"hat", "open hat"}, "toms": set(), "cymbals": set()}
GATE = 12.0  # dB below a track's loud hits (90th percentile) that still counts as a hit
LOOK = 0.05  # seconds after a hit to measure its level
SILENT = 1e-4  # a track with less than this share of the drum stem's energy is silent
TOGETHER = 0.03  # seconds apart that two tracks' hits count as the same moment
LEAKS = 0.9  # a track whose hits nearly all (this share) land on another track's louder hits is leakage
QUIETER = 6.0  # ... where louder means by at least this many dB
FLOOR = 30.0  # a track peaking this many dB under the loudest piece holds only noise


def split(stem: Audio, device: str, progress=None) -> dict[str, Audio]:
    """The drum stem as one Audio per kit piece that isn't silent (it may still be leakage: see read)."""
    from .nets import run

    samples = _stereo_44k(stem)
    net = run.load("drumsep", device)
    raw = run.separate(net, "drumsep", samples, device, progress=progress)
    pieces = {name: sum(raw[s] for s in sources) for name, sources in PIECES.items()}
    total = float(np.mean(np.square(samples, dtype=np.float64))) or 1.0
    return {name: Audio(y.astype(np.float32), run.SR) for name, y in pieces.items()
            if float(np.mean(np.square(y, dtype=np.float64))) / total >= SILENT}


def read(pieces: dict[str, Audio]) -> tuple[dict[str, Audio], list[Hit]]:
    """The pieces really playing, and every drum hit, each read from its own track, in time order."""
    peaks = {name: float(np.abs(a.samples).max()) for name, a in pieces.items()}
    top = max(peaks.values(), default=0.0)
    pieces = {name: a for name, a in pieces.items() if top and peaks[name] >= top * 10 ** (-FLOOR / 20)}
    found = {name: _track_hits(name, audio) for name, audio in pieces.items()}
    found = {name: these for name, these in found.items() if these}
    playing = [name for name in found if not _leakage(name, found)]
    out = sorted((h for name in playing for h, _ in found[name]), key=lambda h: h.time)
    return {name: pieces[name] for name in playing}, out


def _leakage(name: str, found: dict[str, list[tuple[Hit, float]]]) -> bool:
    """Whether a track's hits are just the echo of another track's louder hits."""
    mine = found[name]
    for other, theirs in found.items():
        if other == name:
            continue
        times = np.array([h.time for h, _ in theirs])
        levels = np.array([lv for _, lv in theirs])
        under = 0
        for h, lv in mine:
            near = np.abs(times - h.time) <= TOGETHER
            if near.any() and levels[near].max() >= lv * 10 ** (QUIETER / 20):
                under += 1
        if under >= LEAKS * len(mine):
            return True
    return False


def _track_hits(name: str, audio: Audio) -> list[tuple[Hit, float]]:
    """The hits on one piece's track, with each hit's peak level."""
    out: list[tuple[Hit, float]] = []
    y = audio.mono()
    found = drums.find(y, audio.sr)
    if name == "kick":
        found = [h for h in found if h.kind == "kick"]
    # One hit per moment: the reader can call one sound two things.
    merged: dict[float, Hit] = {}
    for h in found:
        key = round(h.time, 2)
        if key not in merged or h.kind in KEEP[name]:
            merged[key] = h
    found = sorted(merged.values(), key=lambda h: h.time)
    if not found:
        return out
    w = int(LOOK * audio.sr)
    level = np.array([float(np.abs(y[int(h.time * audio.sr):int(h.time * audio.sr) + w]).max(initial=0.0))
                      for h in found])
    loud = float(np.percentile(level, 90))
    if loud <= 0:
        return out
    for h, lv in zip(found, level):
        if lv < loud * 10 ** (-GATE / 20):
            continue
        kind = h.kind if h.kind in KEEP[name] else KIND[name]
        velocity = int(np.clip(round(127 + 3 * 20 * np.log10(lv / loud)), 30, 127))
        out.append((Hit(h.time, kind, velocity), lv))
    return out


def _stereo_44k(audio: Audio) -> np.ndarray:
    from .nets.run import SR

    y = audio.samples
    if y.shape[0] == 1:
        y = np.repeat(y, 2, axis=0)
    elif y.shape[0] > 2:
        y = y[:2]
    if audio.sr != SR:
        import librosa

        y = librosa.resample(y, orig_sr=audio.sr, target_sr=SR, axis=1)
    return np.ascontiguousarray(y, dtype=np.float32)

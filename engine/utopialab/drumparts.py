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
MIRRORS = 0.5  # ... and that repeats at least this share of that track's hits. A leak copies the whole
# pattern; a snare on 2 and 4 under 8th-note hats lands on louder hats every time, but on only a quarter of them.
FLOOR = 30.0  # a track peaking this many dB under the loudest piece holds only noise
BLEED = 20.0  # a hit this many dB under another track's hit at the same moment is that hit's echo
JUMP = 12.0  # dB a hit must rise above the quietest moment just before it (a steady hum never does)
BEFORE = 0.03  # seconds before a hit to look for that quiet moment
FRAME = 0.004  # seconds per step of the loudness curve used for JUMP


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
    found = {name: _without_bleed(name, found) for name in playing}
    playing = [name for name in playing if found[name]]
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
        if under >= LEAKS * len(mine) and under >= MIRRORS * len(theirs):
            return True
    return False


def _without_bleed(name: str, found: dict[str, list[tuple[Hit, float]]]) -> list[tuple[Hit, float]]:
    """A track's hits, less those that only echo a far louder hit on another track."""
    louder = [(h.time, lv) for other, theirs in found.items() if other != name for h, lv in theirs]
    if not louder:
        return found[name]
    times = np.array([t for t, _ in louder])
    levels = np.array([lv for _, lv in louder])
    keep = []
    for h, lv in found[name]:
        near = np.abs(times - h.time) <= TOGETHER
        if not (near.any() and levels[near].max() >= lv * 10 ** (BLEED / 20)):
            keep.append((h, lv))
    return keep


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
    jump = _jumps(y, audio.sr, [h.time for h in found])
    loud = float(np.percentile(level, 90))
    if loud <= 0:
        return out
    for h, lv, up in zip(found, level, jump):
        if lv < loud * 10 ** (-GATE / 20) or up < JUMP:
            continue
        kind = h.kind if h.kind in KEEP[name] else KIND[name]
        velocity = int(np.clip(round(127 + 3 * 20 * np.log10(lv / loud)), 30, 127))
        out.append((Hit(h.time, kind, velocity), lv))
    return out


def _jumps(y: np.ndarray, sr: int, times: list[float]) -> np.ndarray:
    """How many dB each moment's loudness rises from the quietest point just before it."""
    hop = max(1, int(FRAME * sr))
    n = len(y) // hop
    if n == 0:
        return np.zeros(len(times))
    frames = np.abs(y[:n * hop]).reshape(n, hop).max(axis=1)
    db = 20 * np.log10(frames + 1e-9)
    step = hop / sr  # the true seconds per step (FRAME, rounded to whole samples)
    back, ahead = max(1, int(BEFORE / step)), max(1, int(LOOK / step))
    out = []
    for t in times:
        # The reader's time can sit a few ms off the attack, so look either side of it.
        f = int(round(t / step))
        start = max(0, f - back)
        peak = db[max(0, f - 2):min(n, f + ahead)].max(initial=-180.0)
        quiet = db[start:max(start + 1, f - 1)].min(initial=peak)
        out.append(peak - quiet)
    return np.array(out)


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

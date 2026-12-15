"""Drum hits: kicks, snares and claps, hi-hats (closed and open) and percussion.

Our own method on top of librosa's spectrogram. It watches four frequency bands
for sudden jumps in energy, then decides what made each jump from which bands
moved, how the energy is balanced and how quickly the sound dies away.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import librosa
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

SR = 22050
N_FFT = 1024
HOP = 128  # 5.8 ms
BANDS = {"low": (35, 150), "body": (150, 600), "crack": (1000, 5000), "air": (6500, 11000)}
RISE_DB = 6.0  # a band has to jump at least this much for a hit to count there
HAT_RISE_DB = 4.5  # hats are often quieter and land on other sounds' tails
LOUD_DB = -24.0  # ... and reach within this much of the band's loudest moments
SNARE_TILT = -4.0  # a snare's 1-5 kHz crack is about as loud as its air, or louder; a hat's isn't
OPEN_HAT = 0.13  # seconds a hat rings before fading 15 dB: longer is an open hat
OPEN_STANDS_OUT = 1.5  # ... and, among shorter hats, this many times the song's usual hat
TONAL = 0.22  # share of a hit's new 1-11 kHz energy in its 3 strongest bins: more is a click or rim
LATENCY = 0.012  # the spectrogram hears a hit this much before it lands
KICK_ATTACK = 3  # frames (17 ms): a kick climbs RISE_DB in this long; 808 leakage in a stem swells slower

KINDS = ("kick", "snare", "hat", "open hat", "perc", "tom", "cymbal")
GENERAL_MIDI = {"kick": 36, "snare": 38, "hat": 42, "open hat": 46, "perc": 37, "tom": 47, "cymbal": 49}
SYMBOL = {"kick": "x", "snare": "x", "hat": "x", "open hat": "o", "perc": "x", "tom": "x", "cymbal": "x"}


@dataclass
class Hit:
    time: float
    kind: str
    velocity: int  # 1 to 127


def find(y: np.ndarray, sr: int, mixed: bool = False) -> list[Hit]:
    """Every drum hit in a mono drum signal.

    `mixed` means the drums still share the signal with the 808 and everything
    else (no stems). Then a kick's attack is blurred by the bass under it, so
    the check that kicks climb quickly is skipped.
    """
    y = np.asarray(y, dtype=np.float32)
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    if len(y) < N_FFT or float(np.max(np.abs(y))) < 1e-4:
        return []
    power = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=HOP)) ** 2
    freqs = librosa.fft_frequencies(sr=SR, n_fft=N_FFT)
    level = {name: 10 * np.log10(power[(freqs >= lo) & (freqs < hi)].sum(axis=0) + 1e-10)
             for name, (lo, hi) in BANDS.items()}
    top = {name: float(np.percentile(db, 99.5)) for name, db in level.items()}
    before, after = int(0.03 * SR / HOP), int(0.035 * SR / HOP)  # a clap takes ~25 ms to peak
    peak = {name: _ahead_max(db, after) for name, db in level.items()}
    rise = {name: peak[name] - _behind_min(db, before) for name, db in level.items()}
    low = level["low"]
    climb = low - np.concatenate([np.full(KICK_ATTACK, low[0]), low[:-KICK_ATTACK]])

    # Candidate hits: where any band's energy jumps.
    flux = sum(np.clip(db - np.roll(db, 2), 0, None) * (db > top[name] - 40) for name, db in level.items())
    flux[:2] = 0
    frames = librosa.util.peak_pick(flux, pre_max=3, post_max=3, pre_avg=10, post_avg=10,
                                    delta=3.0, wait=4)
    high = (freqs >= 1000) & (freqs < 11000)
    hits: list[Hit] = []
    rings: list[tuple[int, float | None]] = []  # (hat's index in hits, seconds it rings)
    for f in frames:
        r = {name: float(np.max(values[max(0, f - 2):f + 3])) for name, values in rise.items()}
        loud = {name: float(peak[name][f]) - top[name] for name in BANDS}
        t = max(0.0, f * HOP / SR + LATENCY)
        # A kick is loudest in the lows; a snare's body can reach down there too.
        lows_lead = float(peak["low"][f] - peak["body"][f]) >= 0 or r["low"] >= r["body"] + 6
        quick = mixed or float(np.max(climb[f:f + 9])) >= RISE_DB  # the steepest 17 ms in the next 50
        kick = r["low"] >= RISE_DB and loud["low"] >= LOUD_DB and lows_lead and quick
        tilt = float(peak["crack"][f] - peak["air"][f])
        snare = r["crack"] >= RISE_DB and loud["crack"] >= LOUD_DB and tilt >= SNARE_TILT
        # Snares and claps are noise. A crack that's mostly a few pitches is a click,
        # rim, metronome or a distorted synth's attack: percussion, not a snare.
        click = snare and _tonal(power, high, f)
        snare = snare and not click
        hat = r["air"] >= HAT_RISE_DB and loud["air"] >= LOUD_DB - 6 and (not snare or r["air"] >= r["crack"] + 6)
        if kick:
            hits.append(Hit(t, "kick", _velocity(loud["low"])))
        if snare:
            hits.append(Hit(t, "snare", _velocity(loud["crack"])))
        if hat:
            hits.append(Hit(t, "hat", _velocity(loud["air"])))
            rings.append((len(hits) - 1, _ring(level["air"], f, frames)))
        if click or (not (kick or snare or hat) and r["body"] >= RISE_DB and loud["body"] >= LOUD_DB):
            hits.append(Hit(t, "perc", _velocity(loud["crack" if click else "body"])))
    _open_hats(hits, rings)
    return hits


def _ahead_max(x: np.ndarray, n: int) -> np.ndarray:
    return sliding_window_view(np.pad(x, (0, n), mode="edge"), n + 1).max(axis=1)


def _behind_min(x: np.ndarray, n: int) -> np.ndarray:
    return sliding_window_view(np.pad(x, (n, 0), mode="edge"), n + 1).min(axis=1)


def _velocity(db_below_top: float) -> int:
    return int(np.clip(round(127 + 3 * db_below_top), 30, 127))


def _ring(air: np.ndarray, f: int, frames: np.ndarray) -> float | None:
    """How long a hat at frame `f` rings before fading 15 dB, in seconds. If the
    next hit cuts it off first, how long it rang until then, when that's already
    long enough for an open hat; otherwise None (we can't tell)."""
    later = frames[frames > f + 2]
    stop = int(later[0]) if len(later) else len(air)
    top = float(np.max(air[f:f + 4]))
    k = f + int(np.argmax(air[f:f + 4]))
    while k < stop and air[k] > top - 15:
        k += 1
    seconds = (k - f) * HOP / SR
    if k >= stop and seconds < OPEN_HAT:
        return None
    return seconds


def _open_hats(hits: list[Hit], rings: list[tuple[int, float | None]]) -> None:
    """Call the hats that ring long open. One hat sound played all through a song
    rings about the same each time, so it gets one name: open hats are the ones
    that ring long and stand out from the usual hat, unless the usual hat is open."""
    heard = [seconds for _, seconds in rings if seconds is not None]
    if not heard:
        return
    usual = float(np.median(heard))
    for i, seconds in rings:
        if seconds is None:
            continue  # cut off before we can tell: call it closed
        if usual >= OPEN_HAT:
            is_open = seconds >= 0.8 * OPEN_HAT
        else:
            is_open = seconds >= max(OPEN_HAT, OPEN_STANDS_OUT * usual)
        if is_open:
            hits[i].kind = "open hat"


def _tonal(power: np.ndarray, band: np.ndarray, f: int) -> bool:
    """Whether the energy a hit adds between 1 and 11 kHz sits in a few pitches.
    Only the new energy counts, so a synth already ringing doesn't make a snare tonal.
    Snares and claps stay under about 0.18 (Logic's sample library); clicks and rims
    go well over."""
    now = power[band, f:f + 6].mean(axis=1)
    before = power[band, max(0, f - 8):max(1, f - 2)].mean(axis=1)
    new = np.clip(now - before, 0, None)
    total = float(new.sum())
    if total <= 0:
        return False
    return float(np.sort(new)[-3:].sum()) / total >= TONAL


# --- on the grid ------------------------------------------------------------

def placed(hits: list[Hit], grid) -> list[dict]:
    """Each hit with its place on the grid: bar, the 16th within the bar (0-15),
    and how far off the 16th it sits (in 16ths; rolls and triplets sit between)."""
    out = []
    steps = 4 * grid.beats_per_bar
    for h in hits:
        position = float(grid.beats(h.time)) * 4
        nearest = int(round(position))
        bar, step = divmod(nearest, steps)
        out.append({"time": round(h.time, 4), "kind": h.kind, "velocity": h.velocity,
                    "bar": bar + 1, "step": step, "off": round(position - nearest, 3),
                    "where": grid.where(h.time)})
    return out


def swing(placed_hits: list[dict]) -> float | None:
    """Swing as a percentage, the way drum machines show it: 50 is straight,
    about 66 is a full triplet shuffle. From the hats on the in-between 16ths."""
    offs = [h["off"] for h in placed_hits if h["kind"] in ("hat", "open hat") and h["step"] % 2 == 1
            and abs(h["off"]) < 0.4]
    if len(offs) < 8:
        return None
    return round(50 * (1 + float(np.median(offs))), 1)


def rolls(placed_hits: list[dict]) -> list[dict]:
    """Hi-hat rolls: three or more hats closer together than a 16th note.
    Each is {bar, step, count, speed} where speed is '32nd' or 'triplet'."""
    hats = sorted((h for h in placed_hits if h["kind"] in ("hat", "open hat")),
                  key=lambda h: h["time"])
    found, run = [], []
    for h in hats:
        if run and _gap16(run[-1], h) < 0.85:
            run.append(h)
            continue
        if len(run) >= 3:
            found.append(_roll(run))
        run = [h]
    if len(run) >= 3:
        found.append(_roll(run))
    return found


def _gap16(a: dict, b: dict) -> float:
    return (b["bar"] * 16 + b["step"] + b["off"]) - (a["bar"] * 16 + a["step"] + a["off"])


def _roll(run: list[dict]) -> dict:
    gap = float(np.median([_gap16(a, b) for a, b in zip(run, run[1:])]))
    speed = "triplet" if abs(gap - 2 / 3) < abs(gap - 0.5) else "32nd"
    return {"bar": run[0]["bar"], "step": run[0]["step"], "count": len(run), "speed": speed,
            "where": run[0]["where"]}


def grid_rows(placed_hits: list[dict], bar: int) -> dict[str, str]:
    """One bar as step-sequencer rows: {'kick': 'x . . . . . x . ...', ...}.
    x = hit, X = accented hit, o = open hat, r = part of a roll."""
    rows: dict[str, list[str]] = {}
    for h in placed_hits:
        if h["bar"] != bar:
            continue
        row = "hat" if h["kind"] == "open hat" else h["kind"]
        cells = rows.setdefault(row, ["."] * 16)
        mark = SYMBOL[h["kind"]]
        if abs(h["off"]) >= 0.2:
            mark = "r"
        elif h["velocity"] >= 110 and mark == "x":
            mark = "X"
        if cells[h["step"]] in (".", "x") or mark == "r":
            cells[h["step"]] = mark
    order = ["kick", "snare", "hat", "perc", "tom", "cymbal"]
    return {name: " ".join(rows[name]) for name in order if name in rows}


def main_patterns(placed_hits: list[dict], top: int = 2) -> list[tuple[dict[str, str], list[int]]]:
    """The bar patterns that repeat most, with the bars that use each."""
    bars = sorted({h["bar"] for h in placed_hits})
    seen: dict[tuple, list[int]] = {}
    rows_for: dict[tuple, dict[str, str]] = {}
    for bar in bars:
        rows = grid_rows(placed_hits, bar)
        if not rows:
            continue
        signature = tuple(sorted(rows.items()))
        seen.setdefault(signature, []).append(bar)
        rows_for[signature] = rows
    ranked = sorted(seen.items(), key=lambda item: (-len(item[1]), item[1][0]))
    return [(rows_for[sig], used) for sig, used in ranked[:top]]


def counts(hits: list[Hit]) -> dict[str, int]:
    tally = Counter(h.kind for h in hits)
    return {kind: tally[kind] for kind in KINDS if tally[kind]}


def midi_events(hits: list[Hit]) -> list[tuple[float, float, int, int]]:
    return [(h.time, h.time + 0.06, GENERAL_MIDI[h.kind], h.velocity) for h in hits]

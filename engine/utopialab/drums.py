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
OPEN_HAT = 0.09  # seconds a hat rings before fading 15 dB: longer is an open hat
LATENCY = 0.012  # the spectrogram hears a hit this much before it lands
KICK_ATTACK = 3  # frames (17 ms): a kick climbs RISE_DB in this long; 808 leakage in a stem swells slower

KINDS = ("kick", "snare", "hat", "open hat", "perc")
GENERAL_MIDI = {"kick": 36, "snare": 38, "hat": 42, "open hat": 46, "perc": 37}
SYMBOL = {"kick": "x", "snare": "x", "hat": "x", "open hat": "o", "perc": "x"}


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
    hits: list[Hit] = []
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
        hat = r["air"] >= HAT_RISE_DB and loud["air"] >= LOUD_DB - 6 and (not snare or r["air"] >= r["crack"] + 6)
        if kick:
            hits.append(Hit(t, "kick", _velocity(loud["low"])))
        if snare:
            hits.append(Hit(t, "snare", _velocity(loud["crack"])))
        if hat:
            kind = "open hat" if _rings(level["air"], f, frames) else "hat"
            hits.append(Hit(t, kind, _velocity(loud["air"])))
        if not (kick or snare or hat) and r["body"] >= RISE_DB and loud["body"] >= LOUD_DB:
            hits.append(Hit(t, "perc", _velocity(loud["body"])))
    return hits


def _ahead_max(x: np.ndarray, n: int) -> np.ndarray:
    return sliding_window_view(np.pad(x, (0, n), mode="edge"), n + 1).max(axis=1)


def _behind_min(x: np.ndarray, n: int) -> np.ndarray:
    return sliding_window_view(np.pad(x, (n, 0), mode="edge"), n + 1).min(axis=1)


def _velocity(db_below_top: float) -> int:
    return int(np.clip(round(127 + 3 * db_below_top), 30, 127))


def _rings(air: np.ndarray, f: int, frames: np.ndarray) -> bool:
    """Whether a hat at frame `f` keeps ringing long enough to be an open hat."""
    later = frames[frames > f + 2]
    stop = int(later[0]) if len(later) else len(air)
    need = int(OPEN_HAT * SR / HOP)
    if stop - f < need:
        return False  # the next hit cuts it off before we can tell: call it closed
    top = float(np.max(air[f:f + 4]))
    return bool(np.all(air[f:f + need] > top - 15))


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
    order = ["kick", "snare", "hat", "perc"]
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

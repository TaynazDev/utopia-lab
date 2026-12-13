"""Mix measurements: loudness, peaks, dynamics, frequency balance and stereo width.

Loudness follows ITU-R BS.1770 (LUFS) through pyloudnorm. Each number comes
with a plain note on what it means.
"""

from __future__ import annotations

import numpy as np
import pyloudnorm
from scipy import signal

BANDS = [("sub", 20, 60), ("bass", 60, 250), ("low mids", 250, 500), ("mids", 500, 2000),
         ("upper mids", 2000, 6000), ("highs", 6000, 20000)]
STREAMING = -14.0  # LUFS that Spotify and YouTube turn songs to


def measure(samples: np.ndarray, sr: int) -> dict:
    """samples: (channels, frames)."""
    x = np.atleast_2d(np.asarray(samples, dtype=np.float64))
    if x.shape[0] == 1:
        x = np.vstack([x, x])
    meter = pyloudnorm.Meter(sr)
    if x.shape[1] < int(meter.block_size * sr) + 1:
        return _unmeasured("The track is too short to measure its loudness.")
    lufs = float(meter.integrated_loudness(x.T))
    if not np.isfinite(lufs):  # nothing above the -70 LUFS gate
        return _unmeasured("The track is silent, or too quiet to measure (below -70 LUFS).")
    true_peak = 20 * np.log10(np.max(np.abs(signal.resample_poly(x, 4, 1, axis=1))) + 1e-12)
    short = _short_term(meter, x, sr)
    gated = short[(short > -70) & (short > lufs - 20)] if len(short) else short
    lra = float(np.percentile(gated, 95) - np.percentile(gated, 10)) if len(gated) > 2 else 0.0

    mid, side = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2
    freqs, p_mid = signal.welch(mid, sr, nperseg=8192)
    _, p_side = signal.welch(side, sr, nperseg=8192)
    total = float(np.sum(p_mid + p_side)) or 1.0
    balance, width = {}, {}
    for name, lo, hi in BANDS:
        band = (freqs >= lo) & (freqs < hi)
        m, s = float(np.sum(p_mid[band])), float(np.sum(p_side[band]))
        balance[name] = round((m + s) / total, 3)
        width[name] = round(s / (m + s), 3) if m + s > 0 else 0.0

    result = {
        "lufs": round(lufs, 1),
        "true_peak_db": round(float(true_peak), 1),
        "loudness_range_lu": round(lra, 1),
        "peak_to_loudness_db": round(float(true_peak) - lufs, 1),
        "balance": balance,
        "width": width,
    }
    result["notes"] = notes(result)
    return result


def _unmeasured(why: str) -> dict:
    return {"lufs": None, "true_peak_db": None, "loudness_range_lu": None, "peak_to_loudness_db": None,
            "balance": {}, "width": {}, "notes": [why]}


def _short_term(meter, x: np.ndarray, sr: int) -> np.ndarray:
    """Loudness over 3-second windows, a second apart."""
    window, hop = 3 * sr, sr
    values = []
    for start in range(0, max(1, x.shape[1] - window + 1), hop):
        block = x[:, start:start + window]
        if block.shape[1] < window:
            break
        with np.errstate(divide="ignore"):
            values.append(meter.integrated_loudness(block.T))
    return np.array([v for v in values if np.isfinite(v)])


def width_word(share: float) -> str:
    if share < 0.03:
        return "mono"
    if share < 0.12:
        return "slightly wide"
    if share < 0.25:
        return "wide"
    return "very wide"


def notes(m: dict) -> list[str]:
    out = []
    lufs = m["lufs"]
    turned = lufs - STREAMING
    if turned > 3:
        out.append(f"It's mastered loud: {lufs:.1f} LUFS. Spotify and YouTube play songs at about "
                   f"{STREAMING:.0f} LUFS, so they'll turn this down by about {turned:.0f} dB. "
                   "Most trap and drill is mastered between -9 and -6 LUFS.")
    elif turned > 1:
        out.append(f"It's at {lufs:.1f} LUFS, a little above the {STREAMING:.0f} LUFS that streaming services "
                   f"play at, so they'll turn it down about {turned:.0f} dB. Most trap and drill is mastered "
                   "louder, between -9 and -6 LUFS.")
    elif turned < -1:
        out.append(f"It's fairly quiet: {lufs:.1f} LUFS, below the {STREAMING:.0f} LUFS that streaming "
                   "services play at, so they won't turn it down (some will turn it up).")
    else:
        out.append(f"It's at {lufs:.1f} LUFS, right where streaming services play songs.")
    if m["true_peak_db"] > -1.0:
        out.append(f"The peaks reach {m['true_peak_db']:+.1f} dBTP. Streaming services ask for -1 dBTP or "
                   "lower, or the peaks can crunch after they convert the file.")
    plr = m["peak_to_loudness_db"]
    feel = "squashed flat (heavy limiting)" if plr < 8 else "punchy" if plr < 12 else "very open and dynamic"
    out.append(f"Peaks sit {plr:.0f} dB above the average loudness: {feel}.")
    b = m["balance"]
    low = b["sub"] + b["bass"]
    out.append(f"{round(100 * low)}% of the energy is below 250 Hz"
               + (" — a bass-heavy mix, typical of 808 music." if low > 0.6 else "."))
    w = m["width"]
    sub_width = w["sub"]
    if sub_width >= 0.05:
        out.append(f"The sub is {width_word(sub_width)}. Most producers keep everything below about 120 Hz "
                   "in mono, so it stays strong on club systems and phone speakers.")
    else:
        out.append("The sub is mono, as it should be.")
    out.append(f"The highs are {width_word(w['highs'])} and the mids are {width_word(w['mids'])}.")
    return out

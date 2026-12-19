"""Sound design clues: how the 808 and the synths were probably made.

These are estimates from the audio, meant as starting points for your own
sound: distortion from the 808's harmonics, layering from its stereo width,
its pitch drop and tail, and the synths' brightness, width and shape.
"""

from __future__ import annotations

import librosa
import numpy as np
from scipy import signal

from . import mix


def eight08(stem: np.ndarray, sr: int, notes) -> dict | None:
    """Clues about the 808 from its stem (channels, frames) and its notes."""
    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0)
    long_notes = [n for n in notes if n.length >= 0.15]
    if not long_notes:
        return None

    # Distortion: how loud the harmonics are next to the fundamental.
    ratios = []
    for n in long_notes[:200]:
        a, b = int((n.start + 0.05) * sr), int(min(n.end, n.start + 0.4) * sr)
        if b - a < int(0.08 * sr):
            continue
        f0 = librosa.midi_to_hz(n.pitch + (n.cents or 0) / 100)
        segment = mono[a:b] * np.hanning(b - a)
        spectrum = np.abs(np.fft.rfft(segment, 1 << 16))
        freqs = np.fft.rfftfreq(1 << 16, 1 / sr)
        amps = []
        for k in range(1, 11):
            band = (freqs > k * f0 * 0.97) & (freqs < k * f0 * 1.03)
            amps.append(float(spectrum[band].max()) if np.any(band) else 0.0)
        if amps[0] > 0:
            ratios.append(np.sqrt(np.sum(np.square(amps[1:]))) / amps[0])
    harmonics_db = round(float(20 * np.log10(np.median(ratios) + 1e-9)), 1) if ratios else None

    # Layers: is the sub mono while the upper part is wide?
    sub_width = top_width = 0.0
    if x.shape[0] == 2:
        lowpass = signal.butter(4, 120, "low", fs=sr, output="sos")
        highpass = signal.butter(4, 150, "high", fs=sr, output="sos")
        sub_width = _width(signal.sosfilt(lowpass, x, axis=1))
        top_width = _width(signal.sosfilt(highpass, x, axis=1))

    drops = [n.drop for n in notes if getattr(n, "drop", None)]
    tails = []
    for n in notes:
        if n.length < 0.5:
            continue
        a, b = int((n.start + 0.06) * sr), int((n.end - 0.04) * sr)
        rms = librosa.feature.rms(y=mono[a:b].astype(np.float32), frame_length=1024, hop_length=256)[0]
        if len(rms) > 8:
            db = 20 * np.log10(rms + 1e-9)
            tails.append(float(np.polyfit(np.arange(len(db)) * 256 / sr, db, 1)[0]))
    glides = [g.time for n in notes for g in n.glides]

    clues = {
        "harmonics_db": harmonics_db,
        "sub_width": round(sub_width, 3),
        "top_width": round(top_width, 3),
        "layered": bool(top_width >= 0.08 and sub_width < 0.05),
        "pitch_drop": None if len(drops) < max(3, 0.2 * len(notes)) else {
            "share": round(len(drops) / len(notes), 2),
            "semitones": round(float(np.median([d[0] for d in drops])), 1),
            "ms": round(1000 * float(np.median([d[1] for d in drops])))},
        "fade_db_per_s": round(float(np.median(tails)), 1) if tails else None,
        "glide_ms": round(1000 * float(np.median(glides))) if glides else None,
    }
    clues["notes"] = eight08_notes(clues)
    return clues


def _width(x: np.ndarray) -> float:
    mid, side = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2
    m, s = float(np.sum(mid ** 2)), float(np.sum(side ** 2))
    return s / (m + s) if m + s > 0 else 0.0


def distortion_word(db: float | None) -> str:
    if db is None:
        return "unknown"
    if db < -30:
        return "clean (almost a pure sine)"
    if db < -18:
        return "warm (light saturation)"
    if db < -8:
        return "distorted"
    return "heavily distorted (fuzz or hard clipping)"


def eight08_notes(c: dict) -> list[str]:
    out = []
    word = distortion_word(c["harmonics_db"])
    if c["harmonics_db"] is not None:
        how = {"clean (almost a pure sine)": "Use a clean 808 or a sine sub.",
               "warm (light saturation)": "Add a little saturation (Soundtrap: the Distortion effect, low drive).",
               "distorted": "Run it through distortion or saturation with the drive about halfway.",
               "heavily distorted (fuzz or hard clipping)": "Push a fuzz or hard clipper hard."}[word]
        out.append(f"Tone: {word}. {how}")
    if c["layered"]:
        out.append("Layers: the sub is mono but the upper part is wide, which usually means two layers: a clean "
                   "mono 808 for the weight, plus a distorted copy of the same notes, widened, for the texture.")
    elif c["top_width"] >= 0.08:
        out.append("Width: the whole 808 is wide, sub included. Keep the sub mono (below ~120 Hz) so it hits on "
                   "every speaker.")
    else:
        out.append("Width: one mono 808.")
    if c["pitch_drop"]:
        d = c["pitch_drop"]
        # A low note's pitch can't be measured faster than its own cycle (23 ms for F1),
        # so a quick drop reads smaller and smoother than it is: say "at least".
        start = max(1, round(d["semitones"]))
        out.append(f"Pitch drop: {round(100 * d['share'])}% of the hits start at least {d['semitones']:g} "
                   f"semitones high and fall into the note within about {d['ms']} ms. That's a pitch envelope: on "
                   f"your 808, set the pitch envelope (or pitch mod) to +{start} or more with a {d['ms']} ms decay, "
                   "and adjust by ear.")
    if c["fade_db_per_s"] is not None:
        fade = -c["fade_db_per_s"]
        if fade < 4:
            out.append("Tail: the long notes hold their level: a long sustain, no fade.")
        else:
            out.append(f"Tail: the long notes fade about {fade:.0f} dB a second"
                       + (": a long, ringing 808." if fade < 12 else ": a short, punchy decay."))
    return out  # the glide time is in the 808's playing tips


def synths(stem: np.ndarray, sr: int, notes) -> dict | None:
    """Clues about the melodic stem: brightness, width and note shape."""
    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0).astype(np.float32)
    if float(np.sqrt(np.mean(mono ** 2))) < 1e-4:
        return None
    centroid = librosa.feature.spectral_centroid(y=mono, sr=sr, hop_length=1024)[0]
    rms = librosa.feature.rms(y=mono, hop_length=1024)[0]
    n = min(len(centroid), len(rms))
    loud = rms[:n] > 0.1 * np.max(rms[:n])
    brightness = float(np.median(centroid[:n][loud])) if np.any(loud) else float(np.median(centroid))
    width = _width(x) if x.shape[0] == 2 else 0.0
    lengths = [nt.end - nt.start for nt in notes]
    clues = {
        "brightness_hz": round(brightness),
        "width": round(width, 3),
        "median_note_s": round(float(np.median(lengths)), 2) if lengths else None,
    }
    tone = "dark" if brightness < 1200 else "warm" if brightness < 2500 else "bright"
    shape = None
    fading = pluck(x, sr, notes) if notes else None
    clues["pluck"] = fading
    spread = detune(x, sr, notes) if notes else None
    clues["detune"] = spread
    if fading and fading["plucky"]:
        shape = (f"plucks: each note fades about {fading['fade_db_s']:.0f} dB a second while it's held"
                 + (f" and darkens by {fading['darkens_oct']:.1f} octave as it goes" if fading["darkens_oct"] >= 0.2
                    else ""))
    elif clues["median_note_s"] is not None:
        shape = ("short notes that hold their level: a lead played fast, not a pluck"
                 if clues["median_note_s"] < 0.3 and fading
                 else "held notes and pads (a slow attack or long release)" if clues["median_note_s"] > 1.0
                 else "a mix of short and held notes")
    clues["notes"] = [
        f"Tone: {tone} (the energy centres around {brightness / 1000:.1f} kHz)."
        + (" Roll the filter down, or pick darker sounds: bells, keys, soft pads." if tone == "dark"
           else " Open the filter up, or use brighter saws and plucks." if tone == "bright" else ""),
        f"Width: {mix.width_word(width)}"
        + (": try chorus, unison detune or a stereo widener." if width >= 0.12 else "."),
    ] + ([f"Shape: {shape}."] if shape else []) + ([
        f"Detune: a supersaw: every note is a stack of voices spread about {spread['cents']:.0f} cents around it. "
        "Use 7 unison voices."
        if spread["supersaw"] else
        f"Detune: a little (its voices spread about {spread['cents']:.0f} cents): 2 or 3 unison voices."
        if spread["cents"] >= 3 else "Detune: none: one voice."] if spread else [])
    return clues


# Pads: how a chord part swells in, holds and fades -------------------------------------

HOP = 0.005          # seconds between loudness readings
TOGETHER = 0.04      # notes starting this close together are one chord
TAIL = 30.0          # dB a release is measured down to
CUT_SHORT = 0.4      # seconds: a gap shorter than this was cut short by the next chord


def _times(n) -> tuple[float, float]:
    return (n["start"], n["end"]) if isinstance(n, dict) else (n.start, n.end)


def chords_played(notes) -> list[tuple[float, float]]:
    """(start, end) of each chord: the notes that start together, held as long as the longest."""
    spans = sorted(_times(n) for n in notes)
    groups: list[list[float]] = []
    for s, e in spans:
        if groups and s - groups[-1][0] <= TOGETHER:
            groups[-1][1] = max(groups[-1][1], e)
        else:
            groups.append([s, e])
    return [(s, e) for s, e in groups if e - s >= 0.15]


def pad(stem: np.ndarray, sr: int, notes) -> dict | None:
    """How the chord part's sound moves, from its stem (channels, frames) and its notes:
    attack (seconds to 90% of its loudest), sustain (the level it holds, 0 to 1, against
    its loudest), release (seconds to fade 60 dB once let go) and tilt (how fast its
    overtones fall, in dB an octave: a saw is about -6, a soft pad -12 or lower).
    Each is the median over the chords, so a stray hit doesn't move it."""
    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0)
    chords = chords_played(notes)
    if not chords or float(np.sqrt(np.mean(mono ** 2))) < 1e-4:
        return None
    hop = max(1, int(HOP * sr))
    frame = 4 * hop
    env = np.sqrt(np.convolve(mono ** 2, np.ones(frame) / frame, mode="same")[::hop]) + 1e-9
    at = lambda t: int(round(t / HOP))   # noqa: E731

    attacks, sustains, releases = [], [], []
    starts = [s for s, _ in chords]
    for i, (s, e) in enumerate(chords):
        held = env[at(s):at(e)]
        if len(held) < 4:
            continue
        top = int(np.argmax(held))
        attacks.append(int(np.argmax(held >= 0.9 * held[top])) * HOP)
        if e - s >= 0.4:   # long enough to hear what it holds at
            sustains.append(float(np.median(held[int(len(held) * 0.7):])) / held[top])
        nxt = starts[i + 1] if i + 1 < len(starts) else len(mono) / sr
        tail = env[at(e):at(min(nxt - 0.01, e + 3.0))]
        if len(tail) * HOP >= 0.12 and tail[0] > 1e-4:   # a gap long enough to hear it fade
            db = 20 * np.log10(tail / tail[0])
            gone = np.nonzero(db <= -TAIL)[0]
            if len(gone):
                releases.append(gone[0] * HOP * 60 / TAIL)
            elif nxt - e < CUT_SHORT:   # the next chord came first: carry on at the rate it was falling
                t = np.arange(len(db)) * HOP
                rate = -np.polyfit(t, db, 1)[0]
                if rate > 1:
                    releases.append(60 / rate)
            # a longer gap that never fades: something else is playing there, so it says nothing
    if not attacks:
        return None

    # Tilt: energy in third-octave bands over the chords. A harmonic series puts twice as
    # many overtones in each octave up, so the bands fall slower than the overtones: 3 dB an
    # octave for one note, about 5 for a chord's notes together (measured on test pads).
    spans = np.concatenate([mono[int(s * sr):int(e * sr)] for s, e in chords])[: sr * 60]
    spec = np.abs(np.fft.rfft(spans * np.hanning(len(spans)))) ** 2
    freqs = np.fft.rfftfreq(len(spans), 1 / sr)
    pitches = [n["pitch"] if isinstance(n, dict) else n.pitch for n in notes]
    low = 440 * 2 ** ((float(np.percentile(pitches, 10)) - 69) / 12) if pitches else 150.0
    centres = low * 2 ** (np.arange(0, 4 * 3 + 0.5) / 3)   # from the low notes up four octaves
    centres = centres[centres < sr / 2 * 0.8]
    bands = [spec[(freqs >= c / 2 ** (1 / 6)) & (freqs < c * 2 ** (1 / 6))].sum() for c in centres]
    usable = np.array(bands) > 0
    tilt = None
    if usable.sum() >= 6:
        slope = np.polyfit(np.log2(centres[usable]), 10 * np.log10(np.array(bands)[usable]), 1)[0]
        tilt = round(float(np.clip(slope - 5.0, -24.0, 0.0)), 1)

    return {
        "attack_s": round(float(np.median(attacks)), 3),
        "sustain": round(float(np.clip(np.median(sustains), 0, 1)), 2) if sustains else None,
        "release_s": round(float(np.clip(np.median(releases), 0.02, 10)), 2) if releases else None,
        "tilt_db_oct": tilt,
        "chords": len(chords),
    }


# Plucks: notes that fade away while they're held, and darken as they go ----------------

PLUCK_WINDOW = 0.3   # seconds after a note's peak that its fade is read over
PLUCKY = 15.0        # dB a second: a part whose notes fade at least this fast is a pluck
FEW_PLUCKS = 5       # notes it needs to tell


def pluck(stem: np.ndarray, sr: int, notes) -> dict | None:
    """How a part's notes fade while held: {"fade_db_s" (median, positive is fading),
    "darkens_oct" (how far the brightness falls from a note's start to where it's read
    to), "notes" (how many were read), "plucky"}. None if too few notes to tell.
    Whatever was already sounding just before a note (a pad under it, the last note's
    tail) is taken away first, so only the note's own fade is read."""
    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0).astype(np.float32)
    hop = max(1, int(HOP * sr))
    power = librosa.feature.rms(y=mono, frame_length=4 * hop, hop_length=hop)[0].astype(np.float64) ** 2
    centroid = librosa.feature.spectral_centroid(y=mono, sr=sr, n_fft=2048, hop_length=hop)[0]
    starts = sorted(_times(n)[0] for n in notes)
    fades, darker = [], []
    for n in notes:
        s, e = _times(n)
        later = [t for t in starts if t > s + TOGETHER]
        stop = min(e, s + PLUCK_WINDOW, later[0] if later else e)
        a, b = int(s / HOP), min(int(stop / HOP), len(power))
        if stop - s < 0.15 or a < 10:
            continue
        peak = a + int(np.argmax(power[a:a + 8]))
        own = power[peak:b] - float(np.median(power[a - 10:a - 1]))
        if len(own) < 20 or own[0] <= 0:
            continue
        keep = own > 0.03 * own[0]          # down to 15 dB under the hit, above what was there
        if keep.sum() < 15:
            continue
        t = np.arange(len(own)) * HOP
        fades.append(-float(np.polyfit(t[keep], 10 * np.log10(own[keep]), 1)[0]))
        darker.append(float(np.log2(np.median(centroid[peak:peak + 8]) / np.median(centroid[b - 8:b]))))
    if len(fades) < FEW_PLUCKS:
        return None
    fade = float(np.median(fades))
    return {"fade_db_s": round(fade, 1), "darkens_oct": round(float(np.median(darker)), 2),
            "notes": len(fades), "plucky": fade >= PLUCKY}


# Supersaws: how far apart a note's unison voices are tuned --------------------------

DETUNE_BAND = 60.0   # cents either side of an overtone that its voices are looked for in, at most
ROOM = 30.0          # cents kept clear of the next overtone (this note's or another's), for its voices
WIDE = 18.0          # cents: a spread this wide may run past DETUNE_BAND (Vital at detune 30 and
WIDE_BAND = 150.0    # up reads 23-26 in it), so it's read again in this band, with WIDE_ROOM
WIDE_ROOM = 90.0     # kept clear: only low overtones have that much room
ABOVE = 100.0        # an overtone must stand this many times (20 dB) over the hiss around it
SUPERSAW = 12.0      # cents of spread (std) and up: a supersaw (a plain saw reads 0, two
                     # voices 7 cents apart 7 (10 under bells), a 7-voice saw detuned +-25 cents 17)
FEW_OVERTONES = 4    # one held chord gives 5 to 10


def _pitch(n) -> float:
    return n["pitch"] if isinstance(n, dict) else n.pitch


def _spread(power: np.ndarray, hz: np.ndarray, at: float, band: float) -> float | None:
    """The power-weighted spread (cents, as a variance) of what's within `band` cents of `at` Hz."""
    inside = (hz > at * 2 ** (-band / 1200)) & (hz < at * 2 ** (band / 1200))
    p = power[inside]
    if p.sum() <= 0:
        return None
    c = 1200 * np.log2(hz[inside] / at)
    mid = (p * c).sum() / p.sum()
    return float((p * (c - mid) ** 2).sum() / p.sum())


def _spreads(mono: np.ndarray, sr: int, notes, around, widest: float, room: float) -> list[float]:
    """The spread (variance, cents) of each clean overtone of each held note, read within
    `widest` cents of it and keeping `room` cents clear of the nearest other overtone."""
    at = lambda p: 440.0 * 2 ** ((p - 69) / 12)   # noqa: E731
    found = []
    for n in notes:
        start, end = _times(n)
        a, b = start + 0.08, end - 0.02
        if b - a < 0.25:
            continue
        size = int(min(b - a, 1.0) * sr)
        first = int((a + b) / 2 * sr) - size // 2
        piece = mono[first:first + size]
        if len(piece) < size or not np.any(piece):
            continue
        nfft = 1 << int(np.ceil(np.log2(size * 8)))
        window = np.hanning(size)
        power = np.abs(np.fft.rfft(piece * window, nfft)) ** 2
        own = np.abs(np.fft.rfft(window, nfft)) ** 2       # what a pure tone looks like through it
        hz = np.fft.rfftfreq(nfft, 1 / sr)
        f0 = at(_pitch(n))
        near = [j * at(_pitch(o)) for o in [*notes, *around] if o is not n and _times(o)[0] < end and _times(o)[1] > start
                for j in range(1, int(7000 / at(_pitch(o))) + 2)]
        for k in range(1, 60):
            fk = k * f0
            if fk < 700 or fk > 6000:
                continue
            gap = min([abs(1200 * np.log2(h / fk)) for h in near]
                      + [1200 * np.log2((k + 1) / k)] + ([1200 * np.log2(k / (k - 1))] if k > 1 else []))
            band = min(widest, gap - room)
            if band < widest / 2:
                continue
            ring = (hz > fk * 2 ** (-2 * widest / 1200)) & (hz < fk * 2 ** (2 * widest / 1200))
            hiss = float(np.percentile(power[ring], 20))
            inside = (hz > fk * 2 ** (-band / 1200)) & (hz < fk * 2 ** (band / 1200))
            if power[inside].max() < ABOVE * hiss:
                continue
            here = _spread(np.clip(power - hiss, 0, None), hz, fk, band)
            # The window's own smear at this overtone: its spectrum moved up to fk.
            smear = _spread(np.interp(np.abs(hz - fk), hz, own, right=0), hz, fk, band)
            if here is not None and smear is not None:
                found.append(max(here - smear, 0.0))
    return found


def detune(stem: np.ndarray, sr: int, notes, around=()) -> dict | None:
    """How far apart the synth's unison voices are tuned, from the held notes: each
    overtone of a detuned saw is a cluster of voices, as wide in cents as the detune.
    The cluster's spread is read from overtones between 0.7 and 6 kHz (low enough
    to stand above the hiss, high enough for a long window to separate the voices),
    each in the room it has before the next overtone, with the hiss under it and what
    the window itself smears taken away; a wide one is read again from the overtones
    with room for it. {"cents": the spread as a standard deviation, "overtones": how
    many were read, "supersaw": cents >= SUPERSAW}, or None. `around`: the notes of
    other parts in the stem (the pad under a lead), only so that an overtone near one
    of theirs is skipped."""
    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0)
    found = _spreads(mono, sr, notes, around, DETUNE_BAND, ROOM)
    if len(found) < FEW_OVERTONES:
        return None
    cents = float(np.sqrt(np.median(found)))
    if cents >= WIDE:
        wide = _spreads(mono, sr, notes, around, WIDE_BAND, WIDE_ROOM)
        if len(wide) >= FEW_OVERTONES:
            found = wide
            cents = max(cents, float(np.sqrt(np.median(wide))))
    return {"cents": round(cents, 1), "overtones": len(found), "supersaw": cents >= SUPERSAW}

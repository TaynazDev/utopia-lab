"""Vital presets for a track's parts, built from what its stems measure (vital.py writes them).

The chord part becomes a pad: a wave with the part's overtone tilt, unison and chorus
as wide as the stem, a filter at its brightness, and its attack and release.

The 808 comes two ways:
- synth: a wave built from the 808's own overtones (so its distortion is in
  the wave), a pitch drop from an envelope where the hits drop, a fade matched
  to the stem's, and mono with glide, so overlapping notes slide;
- sampler: the cleanest real 808 hit from the bass stem in Vital's sample
  oscillator, tuned to the cent and played across the keyboard.
"""
from __future__ import annotations

import numpy as np

from . import vital

HARMONICS = 16
FADE = 42.0      # Vital's decay of D seconds fades about FADE / D dB a second (measured, D >= 5)
LONGEST = 2.0    # seconds of a hit the sampler keeps
STRONG = 3.0     # dB under the hardest hit that still counts as a strong one


def overtones(y: np.ndarray, sr: int, notes: list[dict], count: int = HARMONICS,
              shortest: float = 0.3, at: float = 0.05, until: float = 0.4) -> np.ndarray:
    """Median level of each overtone against the fundamental, over the long notes,
    read from `at` to `until` seconds into each note."""
    rows = []
    for n in notes:
        if n["end"] - n["start"] < shortest:
            continue
        a, b = int((n["start"] + at) * sr), int(min(n["end"], n["start"] + until) * sr)
        if b - a < int(min(0.1, 0.8 * (until - at)) * sr):
            continue
        f0 = 440 * 2 ** ((n["pitch"] + (n.get("cents") or 0) / 100 - 69) / 12)
        seg = y[a:b] * np.hanning(b - a)
        spec = np.abs(np.fft.rfft(seg, 1 << 16))
        freqs = np.fft.rfftfreq(1 << 16, 1 / sr)
        amps = []
        for k in range(1, count + 1):
            band = (freqs > k * f0 * 0.97) & (freqs < k * f0 * 1.03)
            amps.append(float(spec[band].max()) if band.any() and k * f0 < sr / 2 else 0.0)
        if amps[0] > 0:
            rows.append(np.array(amps) / amps[0])
    if not rows:
        return np.eye(1, count)[0]
    return np.median(rows, axis=0)


def clean_hit(y: np.ndarray, sr: int, notes: list[dict]) -> dict | None:
    """The 808 note to sample and rebuild from: the first one without a slide, held at
    least 0.4 s, that hits about as hard as the hardest (a quiet hit has more of everything
    else on top; the first is the clearest, before the rest of the song piles in)."""
    plain = [n for n in notes if not n.get("slides") and n["end"] - n["start"] >= 0.4]
    if not plain:
        return None

    def attack(n):
        a = int(n["start"] * sr)
        return float(np.max(np.abs(y[a:a + int(0.1 * sr)]), initial=0.0))

    hardest = max(attack(n) for n in plain)
    strong = [n for n in plain if attack(n) >= hardest * 10 ** (-STRONG / 20)]
    return min(strong, key=lambda n: n["start"])


# Building from one moment: a stem holds more than one sound (the pad under the lead, a
# second synth, bleed), and a median over every note blends them into one that isn't in
# the song. So each preset is built from the one note (or chord) where its sound is
# clearest, like the 808 hit, and says which.

LOUD_ENOUGH = 6.0   # dB under the loudest note that still counts (a quiet note is mostly the rest)


def _span(n) -> tuple[float, float]:
    return (n["start"], n["end"]) if isinstance(n, dict) else (n.start, n.end)


def _alone(start: float, end: float, others) -> float:
    """The share (0-1) of start..end with none of `others` sounding."""
    busy = sum(max(0.0, min(end, _span(o)[1]) - max(start, _span(o)[0])) for o in others)
    return max(0.0, 1.0 - busy / max(end - start, 1e-9))


def _groups(notes) -> list[list]:
    """The notes that start together (a chord, or a single note), in time order."""
    from .sound import TOGETHER

    out: list[list] = []
    for n in sorted(notes, key=lambda n: _span(n)[0]):
        if out and _span(n)[0] - _span(out[-1][0])[0] <= TOGETHER:
            out[-1].append(n)
        else:
            out.append([n])
    return out


def cleanest(stem: np.ndarray, sr: int, notes, around=(), shortest: float = 0.3,
             longest: float = 1.5) -> list:
    """The one note, or chord (notes that start together), to build a preset from: the
    first one held at least `shortest` seconds and within LOUD_ENOUGH dB of the loudest.
    A song's first notes are its clearest, before the other parts pile in (utopia.wav's
    rule). [] if none is long enough. (`around` and `longest` are kept for callers.)"""
    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0)
    groups = [g for g in _groups(notes) if max(_span(n)[1] for n in g) - _span(g[0])[0] >= shortest]
    if not groups:
        return []

    def loud(g):
        a, b = _span(g[0])[0], max(_span(n)[1] for n in g)
        piece = mono[int(a * sr):int(b * sr)]
        return float(np.sqrt(np.mean(piece ** 2))) if len(piece) else 0.0

    top = max(loud(g) for g in groups)
    return next(g for g in groups if loud(g) >= top * 10 ** (-LOUD_ENOUGH / 20))


def where(group) -> str:
    """'C#4 at 0:16.6': which moment a preset was built from."""
    import librosa

    start = _span(group[0])[0]
    names = " ".join(librosa.midi_to_note(int(round(n["pitch"] if isinstance(n, dict) else n.pitch)),
                                          unicode=False).replace("#", "♯") for n in group)
    return f"{names} at {int(start // 60)}:{start % 60:04.1f}"


def purity(y: np.ndarray, sr: int, n: dict) -> float | None:
    """How much of a note's sound (below 1 kHz, its first 0.4 s) sits on its own overtones:
    low when something else plays over it. None for a note too short to read."""
    a, b = int((n["start"] + 0.03) * sr), int(min(n["end"], n["start"] + 0.4) * sr)
    if b - a < int(0.1 * sr):
        return None
    spec = np.abs(np.fft.rfft(y[a:b] * np.hanning(b - a), 1 << 16)) ** 2
    f = np.fft.rfftfreq(1 << 16, 1 / sr)
    hz = 440 * 2 ** ((n["pitch"] + (n.get("cents") or 0) / 100 - 69) / 12)
    keep = (f > 20) & (f < 1000)
    on = np.zeros(len(f), bool)
    for k in range(1, int(1000 / hz) + 1):
        on |= np.abs(f - k * hz) < hz * 0.03 * max(1.0, k ** 0.5)
    total = float(spec[keep].sum())
    return float(spec[keep & on].sum()) / total if total > 0 else None


def cleanest_hit(y: np.ndarray, sr: int, notes: list[dict]) -> dict | None:
    """The 808 hit with the least else over it (purity()), for a bass stem another synth
    shares (ETHANOL's super synth sits there too): among the hits whose pitch drops, on
    the pitch most of them have. On ETHANOL the first plain hit was 96% super synth; this
    one is 6%."""
    from collections import Counter

    dropping = [n for n in notes if n.get("drop") and n["end"] - n["start"] >= 0.3]
    if not dropping:
        return clean_hit(y, sr, notes)
    usual = Counter(n["pitch"] for n in dropping).most_common(1)[0][0]
    scored = [(purity(y, sr, n), n) for n in dropping if n["pitch"] == usual]
    scored = [(p, n) for p, n in scored if p is not None]
    return max(scored, key=lambda pn: pn[0])[1] if scored else clean_hit(y, sr, notes)


def eight08(y: np.ndarray, sr: int, notes: list[dict], clues: dict | None, name: str,
            crowded: bool = False) -> tuple:
    """(synth preset, sampler preset or None) for the 808 in mono stem `y`. `crowded`:
    another synth shares the stem, so the hit is the cleanest one, not the first."""
    clues = clues or {}
    hit = cleanest_hit(y, sr, notes) if crowded else clean_hit(y, sr, notes)
    about = ("Rebuilt by utopia.lab from the 808 stem"
             + (f": the tone of its {'cleanest' if crowded else 'first clean'} hit ({where([hit])})." if hit else "."))
    synth = vital.Preset(f"{name} 808", about)
    synth.oscillator(1, vital.from_harmonics(overtones(y, sr, [hit] if hit else notes)), level=0.7, spread=0.0)
    fade = -(clues.get("fade_db_per_s") or 0)
    decay = float(np.clip(FADE / fade, 0.5, 30)) if fade > 0.5 else 8.0
    synth.envelope(0.002, decay, 0.0, 0.06)
    drop = clues.get("pitch_drop")
    if drop:
        synth.envelope(0.0, 1.5 * drop["ms"] / 1000, 0.0, 0.01, n=2)
        synth.modulate("env_2", "osc_1_transpose", max(1.0, float(drop["semitones"])))
    glide = clues.get("glide_ms")
    synth.mono(glide=(glide or 60) / 1000, legato=False)  # each note restarts its envelope, like a hit

    if hit is None:
        return synth, None
    _layer(synth, y, sr, hit, drop)
    a = max(0, int((hit["start"] - 0.003) * sr))
    b = min(len(y), int(min(hit["end"], hit["start"] + LONGEST) * sr))
    cut = y[a:b].copy()
    fade_out = min(len(cut), int(0.03 * sr))
    cut[-fade_out:] *= np.linspace(1, 0, fade_out)
    sampler = sampled(cut, sr, f"{name} 808 hit", hit["pitch"] + (hit.get("cents") or 0) / 100,
                      about=f"A real 808 hit from the stem ({hit.get('note', '')} at {hit['start']:.2f} s), "
                            "played across the keyboard. To pick another: utopia sample.",
                      glide=(glide or 60) / 1000)
    return synth, sampler


ATTACK_SHORTEST, ATTACK_LONGEST = 0.05, 0.15   # seconds of the real hit layered over the rebuilt body
HANDOVER = 0.02   # seconds the real hit and the body cross-fade over
SAMPLER_QUIETER = 2.9   # dB Vital's sampler plays under an oscillator at the same level (ETHANOL's 808:
                        # predicted from the two sounds -2.3 dB, rendered -5.2)


def _layer(synth: vital.Preset, y: np.ndarray, sr: int, hit: dict, drop: dict | None) -> None:
    """Layer the 808's real attack over its rebuilt body: Vital's sampler plays the first
    moment of the real hit (its click and the pitch falling into place, which a rebuilt
    wave doesn't have) and fades out, while envelope 3 fades the body in over the same
    moment, so they hand over instead of stacking (two lows at once can cancel)."""
    attack = float(np.clip(1.5 * drop["ms"] / 1000 if drop else ATTACK_SHORTEST, ATTACK_SHORTEST, ATTACK_LONGEST))
    a = max(0, int((hit["start"] - 0.003) * sr))
    cut = np.asarray(y[a:a + int((attack + HANDOVER) * sr)], dtype=np.float64).copy()
    tail = min(len(cut), int(HANDOVER * sr))
    cut[-tail:] *= np.linspace(1, 0, tail)
    pitch = hit["pitch"] + (hit.get("cents") or 0) / 100
    note = int(round(pitch))
    # As loud as the body it hands over to: the hit's level (normalised to its peak, as
    # the sampler stores it) against the body's wave, plus the sampler's own drop.
    import base64

    peak = float(np.max(np.abs(cut))) or 1.0
    held = cut[int(HANDOVER * sr):int(attack * sr)] / peak
    wave = np.frombuffer(base64.b64decode(synth.s["wavetables"][0]["groups"][0]["components"][0]
                                          ["keyframes"][0]["wave_data"]), "<f4")
    gap = 20 * np.log10(np.sqrt(np.mean(held ** 2)) / max(np.sqrt(np.mean(wave ** 2)), 1e-9) + 1e-12) - SAMPLER_QUIETER
    lift = 10 ** (-gap / 20)
    body_level = synth.s["osc_1_level"] ** 2       # stored as the square root
    hit_level = body_level * lift
    if hit_level > 1.0:                            # can't go louder: take the body down instead
        body_level, hit_level = body_level / hit_level, 1.0
    synth.sample(cut, sr, f"{synth.data['preset_name']} attack", transpose=60 - note,
                 cents=-(pitch - note) * 100, level=hit_level)
    body = body_level ** 0.5
    synth.s["osc_1_level"] = 0.0
    synth.envelope(attack, 1.0, 1.0, 0.06, n=3)
    synth.modulate("env_3", "osc_1_level", body)
    synth.data["comments"] += (f" Its first {attack * 1000:.0f} ms are the real hit, in Vital's sampler; "
                               "the rebuilt body takes over from there.")


def sampled(piece: np.ndarray, sr: int, title: str, pitch: float | None, about: str = "",
            mono: bool = True, glide: float = 0.06) -> vital.Preset:
    """A sampler preset holding `piece`. With its `pitch` (a MIDI note, cents as the
    fraction) it's tuned to play in key on every note; without one (a drum) it plays
    as recorded on every key."""
    preset = vital.Preset(title, about)
    preset.set(osc_1_on=0.0)
    if pitch is None:
        preset.sample(piece, sr, title, keytrack=False, level=0.7)
    else:
        note = int(round(pitch))
        preset.sample(piece, sr, title, transpose=60 - note, cents=-(pitch - note) * 100, level=0.7)
    preset.envelope(0.001, 30, 1.0, 0.06)
    if mono:
        # Every note restarts the hit (legato off): in legato a run of touching notes
        # never restarts it, and the recording runs out after the first.
        preset.mono(glide=glide, legato=False)
    return preset


PAD_HARMONICS = 64

# The brightness (spectral centroid, Hz) Vital gives a C#m chord around C#4 through this
# pad, for each overtone tilt (dB an octave) and filter cutoff (MIDI note): measured.
PAD_CUTOFFS = (52, 60, 68, 76, 84, 92, 100, 110, 120)
PAD_BRIGHTNESS = {
    -1.5: (755, 799, 954, 1245, 1675, 2282, 3103, 4437, 6183),
    -4.0: (539, 569, 667, 857, 1156, 1578, 2163, 3172, 4479),
    -8.0: (399, 424, 474, 574, 723, 923, 1196, 1631, 2154),
    -12.0: (357, 374, 404, 457, 534, 626, 726, 857, 988),
}


def pad_cutoff(brightness_hz: float, tilt: float) -> float:
    """The filter cutoff (Hz) that gives the pad the stem's brightness, from PAD_BRIGHTNESS."""
    tilts = sorted(PAD_BRIGHTNESS)
    t = float(np.clip(tilt, tilts[0], tilts[-1]))
    curve = np.array([np.interp(t, tilts, [np.log(PAD_BRIGHTNESS[k][i]) for k in tilts])
                      for i in range(len(PAD_CUTOFFS))])
    note = float(np.interp(np.log(max(brightness_hz, 1.0)), curve, PAD_CUTOFFS))
    return 440.0 * 2 ** ((note - 69) / 12)


def reverb_decay(rt60: float) -> float:
    """Vital's stored reverb_decay_time for a tail that fades 60 dB in rt60 seconds
    (measured: 0.38, 0.88, 1.46, 2.51, 4.96 and 10.2 s for -2 to 3)."""
    return float((np.log2(rt60) - 0.48) / 0.93)


# The spread (cents, sound.detune's standard deviation) Vital's unison gives a saw for
# each detune setting with 7 voices, and how much wider fewer or more voices of the same
# setting read: measured in Vital on a held C4 saw.
DETUNE_SETTINGS = (0, 5, 10, 15, 20, 25, 30, 40, 50, 70)
DETUNE_CENTS = (0.0, 5.3, 10.6, 15.9, 21.2, 26.6, 31.7, 41.6, 52.7, 73.7)
VOICE_WIDTH = {2: 1.89, 3: 1.155, 5: 1.063, 7: 1.0, 9: 0.965, 16: 1.013}   # detune 30


def unison(spread: dict | None, width: float, voices_if_unknown: int, detune_if_unknown: float) -> dict:
    """Vital's unison (voices, detune setting, stereo spread) for a measured detune
    (sound.detune): 7 voices for a supersaw, 3 for a gentler detune, 1 for none, with
    the detune setting that gives the measured spread. Without a reading, the guess
    the preset made from the stem's width."""
    stereo = float(np.clip(width * 3, 0, 1))
    if not spread:
        return {"voices": voices_if_unknown, "detune": detune_if_unknown, "spread": stereo}
    cents = float(spread["cents"])
    if cents < 3.0:
        return {"voices": 1, "detune": 0.0, "spread": stereo}
    voices = 7 if spread.get("supersaw") else 3
    per_voice = np.asarray(DETUNE_CENTS) * VOICE_WIDTH.get(voices, 1.0)
    setting = float(np.interp(cents, per_voice, DETUNE_SETTINGS))
    return {"voices": voices, "detune": setting, "spread": max(stereo, 0.5) if voices == 7 else stereo}


def pad(shape: dict | None, clues: dict | None, name: str,
        spread: dict | None = None, source: str = "") -> vital.Preset:
    """A polyphonic Vital preset for the chord part, from how it moves (sound.pad: attack,
    sustain, release, tilt) and how it sounds (sound.synths: brightness, width)."""
    shape, clues = shape or {}, clues or {}
    tilt = shape.get("tilt_db_oct")
    tilt = -6.0 if tilt is None else tilt                       # a saw when it couldn't tell
    width = clues.get("width") or 0.0
    bright = clues.get("brightness_hz") or 2000
    attack = shape.get("attack_s") or 0.01
    sustain = shape.get("sustain")
    release = shape.get("release_s") or 0.3
    slow = attack >= 0.2 or release >= 1.0                      # a pad that swells and rings

    about = (f"Rebuilt by utopia.lab from the chord part{f' ({source})' if source else ''}: "
             f"attack {attack:.2f} s, release {release:.2f} s, overtones {tilt:+.0f} dB an octave, "
             f"width {width:.2f}, brightness {bright / 1000:.1f} kHz.")
    supersaw = bool(spread and spread.get("supersaw"))
    if spread:
        about += f" Its voices spread {spread['cents']:.0f} cents" + (": a supersaw." if supersaw else ".")
    preset = vital.Preset(f"{name} {'supersaw' if supersaw else 'pad'}", about)
    levels = np.arange(1, PAD_HARMONICS + 1, dtype=float) ** (tilt / 6.02)
    u = unison(spread, width, 1 if width < 0.04 else int(np.clip(round(3 + width * 16), 3, 9)),
               float(np.clip(10 + width * 80, 5, 60)))
    preset.oscillator(1, vital.from_harmonics(levels), level=0.6, voices=u["voices"], detune=u["detune"],
                      spread=u["spread"])
    preset.filter(pad_cutoff(bright, tilt), resonance=0.1)
    # Vital reaches 90% at about 0.9 of its attack time, and a release of R seconds
    # fades about 42 / R dB a second, so 60 dB takes about 1.43 R (both measured).
    preset.envelope(attack / 0.9, max(0.3, attack * 2), 1.0 if sustain is None else sustain, release / 1.43)
    preset.set(polyphony=8.0, legato=0.0)
    if width >= 0.12:
        preset.set(chorus_on=1.0, chorus_dry_wet=float(np.clip(width, 0.1, 0.4)))
    room = float(np.clip(release * 1.5, 1.0, 6.0)) if slow else 1.2
    preset.set(reverb_on=1.0, reverb_dry_wet=0.3 if slow else 0.12, reverb_decay_time=reverb_decay(room))
    return preset


def chord_part(stem: np.ndarray, sr: int, notes, around, clues: dict | None, name: str) -> vital.Preset | None:
    """The pad (or supersaw) for the chord part, built from its one clearest chord
    (cleanest(): least of the melody over it, rests around it): how that chord swells,
    holds and fades, its overtone tilt, brightness, width and detune. None if no chord
    is held long enough to read."""
    from types import SimpleNamespace

    from . import sound

    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    one = cleanest(x, sr, notes, around, shortest=0.4, longest=3.0)
    if not one:
        return None
    a, b = _span(one[0])[0], max(_span(n)[1] for n in one)
    chord = [SimpleNamespace(start=a, end=b, pitch=n["pitch"] if isinstance(n, dict) else n.pitch) for n in one]
    shape = sound.pad(x, sr, chord)
    if shape is None:
        return None
    others = [n for n in [*notes, *around] if not any(n is m for m in one)]
    measured = dict(clues or {})
    measured["brightness_hz"] = _stem_brightness(x.mean(axis=0), sr, [{"start": a, "end": b}]) \
        or measured.get("brightness_hz")
    if x.shape[0] == 2:
        measured["width"] = sound._width(x[:, int(a * sr):int(b * sr)])
    spread = sound.detune(x, sr, one, around=others)
    return pad(shape, measured, name, spread, source=f"its first chord, {where(one)}")


LEAD_HARMONICS = 32
PLUCK_FADE = 34.0  # a short Vital decay of D fades about this / D dB a second, with the wave
                   # sweeping under it (measured on the example's bells: D 0.93 s read 36.4 dB/s)
REST = 0.15       # seconds of gap before a note that shows how the lead starts and ends
FEW_RESTS = 4     # fewer notes after a rest than this: the envelope can't be seen
LEAD_LIFT = 1.33  # Vital plays the lead this much brighter than its wavetable alone (unison and
                  # chorus add top; measured on ETHANOL: 705 Hz -> ~900, 1130 Hz -> 1524)


def _brightness(levels: np.ndarray, pitches) -> float:
    """The spectral centroid (Hz) a wavetable with these overtone levels has, over these
    notes (median): what librosa reads from the render, worked out without one."""
    k = np.arange(1, len(levels) + 1)
    return float(np.median([np.sum(k * 440 * 2 ** ((p - 69) / 12) * levels) / np.sum(levels)
                            for p in pitches]))


def _stem_brightness(mono: np.ndarray, sr: int, notes: list[dict]) -> float | None:
    """The stem's spectral centroid (Hz) inside the notes, past their first 30 ms."""
    import librosa

    hop = 512
    c = librosa.feature.spectral_centroid(y=mono.astype(np.float32), sr=sr, hop_length=hop)[0]
    t = np.arange(len(c)) * hop / sr
    inside = np.zeros(len(c), bool)
    for n in notes:
        inside |= (t >= n["start"] + 0.03) & (t < n["end"])
    return float(np.median(c[inside])) if inside.any() else None


def tilt_to(levels: np.ndarray, pitches, target_hz: float) -> np.ndarray:
    """The overtones tilted (dB an octave, -12 to +12) so their brightness is target_hz."""
    k = np.arange(1, len(levels) + 1)
    tilts = np.linspace(-12, 12, 241)
    got = [_brightness(levels * k ** (t / 6.02), pitches) for t in tilts]
    best = tilts[int(np.argmin(np.abs(np.log(np.array(got) / target_hz))))]
    return levels * k ** (best / 6.02)


def lead(stem: np.ndarray, sr: int, notes: list[dict], clues: dict | None, name: str,
         spread: dict | None = None, around=()) -> vital.Preset:
    """A mono Vital lead for the melody, built from its one clearest note (cleanest():
    least else playing over it, rests around it): that note's overtones (distortion and
    all), tilted to its brightness; its attack and release when it has rests around it
    (a quick, clean default when every note runs into the next); its unison from how
    far apart its voices are tuned (sound.detune), or its width when that can't be read.
    Wide detune makes it a supersaw lead. `around`: the other parts' notes in the stem."""
    from types import SimpleNamespace

    from . import sound

    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0)
    clues = clues or {}
    one = cleanest(x, sr, notes, around, shortest=0.2)
    use = one or notes
    a, b = (_span(use[0])[0], max(_span(n)[1] for n in use)) if one else (0.0, x.shape[1] / sr)
    pitches = [n["pitch"] for n in use]
    levels = overtones(mono, sr, use, count=LEAD_HARMONICS, shortest=0.15, until=min(0.4, b - a))
    target = _stem_brightness(mono, sr, use)
    if target:
        levels = tilt_to(levels, pitches, target / LEAD_LIFT)

    others = [n for n in [*notes, *around] if not any(n is m for m in use)]
    length = x.shape[1] / sr     # the song's start counts as a rest once there's room to hear the note begin
    before = bool(one) and a >= 0.05 and _alone(max(0.0, a - REST), a, others) == 1.0
    after = bool(one) and b + REST <= length and _alone(b, b + REST, others) == 1.0
    shape = sound.pad(x, sr, [SimpleNamespace(start=a, end=b, pitch=pitches[0])]) if one else None
    typical = b - a
    attack = (shape or {}).get("attack_s") if before else None
    release = (shape or {}).get("release_s") if after else None
    if attack is None or attack > 0.5 * typical:          # slower than half the note: not heard
        attack = 0.005
    if release is None or release > 2.0:                  # rings on into the next sound: not heard
        release = 0.12
    measured = (attack, release) != (0.005, 0.12)
    sustain = (shape or {}).get("sustain")
    if spread is None and one:
        spread = sound.detune(x, sr, one, around=others)
    width = sound._width(x[:, int(a * sr):int(b * sr)]) if one and x.shape[0] == 2 else (clues.get("width") or 0.0)

    about = (f"Rebuilt by utopia.lab from the melody's first note ({where(one)}): " if one else
             "Rebuilt by utopia.lab from the melody: ") + (
             f"its overtones (brightness {target or 0:.0f} Hz), "
             + (f"attack {attack:.2f} s, release {release:.2f} s" if measured else
                "a quick attack and release (it runs into the next note, so they can't be measured)")
             + f", width {width:.2f}.")
    supersaw = bool(spread and spread.get("supersaw"))
    if spread:
        about += f" Its voices spread {spread['cents']:.0f} cents" + (": a supersaw." if supersaw else ".")
    preset = vital.Preset(f"{name} {'supersaw lead' if supersaw else 'lead'}", about)
    u = unison(spread, width, 1 if width < 0.04 else int(np.clip(round(2 + width * 10), 2, 5)),
               float(np.clip(8 + width * 50, 5, 40)))
    preset.oscillator(1, vital.from_harmonics(levels), level=0.6, voices=u["voices"], detune=u["detune"],
                      spread=u["spread"])
    # Same timing rules as the pad (measured in Vital): 90% at 0.9 of the attack, 60 dB in 1.43 R.
    preset.envelope(attack / 0.9, max(0.2, attack * 2), 1.0 if sustain is None else sustain, release / 1.43)
    preset.mono(glide=0.0, legato=True)   # a run of touching notes doesn't restart the envelope
    if width >= 0.12:
        preset.set(chorus_on=1.0, chorus_dry_wet=float(np.clip(width * 0.8, 0.1, 0.3)))
    preset.set(reverb_on=1.0, reverb_dry_wet=0.1, reverb_decay_time=reverb_decay(1.2))
    return preset


def pluck(stem: np.ndarray, sr: int, notes: list[dict], fading: dict, clues: dict | None,
          name: str) -> vital.Preset:
    """A Vital pluck from how its notes fade (sound.pluck): two wavetable frames, the
    overtones in a note's first 60 ms and once it has faded (0.15-0.3 s in), with an
    envelope sweeping from the first to the second, so it darkens as it was measured to;
    the volume falls to silence at the measured speed, held or not."""
    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    mono = x.mean(axis=0)
    clues = clues or {}
    width = clues.get("width") or 0.0
    early = overtones(mono, sr, notes, count=LEAD_HARMONICS, shortest=0.15, at=0.005, until=0.065)
    late = overtones(mono, sr, notes, count=LEAD_HARMONICS, shortest=0.3, at=0.15, until=0.3)
    fade = max(float(fading.get("fade_db_s") or 30.0), 3.0)
    decay = float(np.clip(PLUCK_FADE / fade, 0.05, 10.0))

    preset = vital.Preset(f"{name} pluck", "Rebuilt by utopia.lab from the plucks: each note fades "
                          f"{fade:.0f} dB a second and darkens {fading.get('darkens_oct') or 0:.1f} octave, width {width:.2f}.")
    voices = 1 if width < 0.04 else int(np.clip(round(2 + width * 10), 2, 5))
    preset.oscillator(1, [vital.from_harmonics(early), vital.from_harmonics(late)], level=0.6, voices=voices,
                      detune=float(np.clip(8 + width * 50, 5, 40)), spread=float(np.clip(width * 3, 0, 1)))
    preset.envelope(0.002, decay, 0.0, decay)            # fades the same, held or let go
    # Envelope 2 holds the wave on the bright frame at the hit and lets it slide to the
    # faded one over the first 0.3 s, where the darkening was read.
    preset.set(osc_1_wave_frame=256.0)
    preset.envelope(0.0, 0.3, 0.0, 0.3, n=2)
    preset.modulate("env_2", "osc_1_wave_frame", -256.0)
    preset.set(polyphony=8.0, legato=0.0)
    if width >= 0.12:
        preset.set(chorus_on=1.0, chorus_dry_wet=float(np.clip(width * 0.8, 0.1, 0.3)))
    preset.set(reverb_on=1.0, reverb_dry_wet=0.12, reverb_decay_time=reverb_decay(1.5))
    return preset


# One super synth for a stack of layers playing the same notes -------------------

HELD_FOR = 4.0     # seconds a sound stays the same to count as held under the tune (a drone or long pad note)
CHANGE = 3.0       # a step in sound this many times the usual one starts a new section
STEP = 2.0         # seconds per step when looking for where the sound changes
BODY = 4           # overtones 1-4 are the solid middle; the rest are the wide top
SUB_FROM = -20.0   # dB under the note: an octave below this loud gets a sub layer
MID_SPREAD = 1.9   # Vital's stereo spread for a middle this wide (ETHANOL's organ: full spread read 0.53)
TOP_WIDEST = 0.43  # the top's width at full spread, 7 voices (measured in Vital)


def layers(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """(held, moving): the stem split into what stays the same for HELD_FOR seconds
    (each frequency's 30th percentile over that long) and what's left, the notes that move.
    On ETHANOL this pulls Glidey's long held note away from the organ playing over it."""
    import librosa
    from scipy.ndimage import percentile_filter

    x = np.atleast_2d(np.asarray(x, dtype=np.float32))
    held, moving = np.zeros_like(x), np.zeros_like(x)
    hop = 1024
    for c in range(x.shape[0]):
        s = librosa.stft(x[c], n_fft=4096, hop_length=hop)
        mag, phase = np.abs(s), np.exp(1j * np.angle(s))
        floor = np.minimum(percentile_filter(mag, 30, size=(1, max(3, int(HELD_FOR * sr / hop)))), mag)
        held[c] = librosa.istft(floor * phase, hop_length=hop, length=x.shape[1])
        moving[c] = librosa.istft((mag - floor) * phase, hop_length=hop, length=x.shape[1])
    return held, moving


def sections(mono: np.ndarray, sr: int) -> list[tuple[float, float]]:
    """Stretches where the sound stays the same: cut wherever the timbre (MFCCs, every
    STEP seconds) jumps CHANGE times the usual step, or the part goes quiet. On ETHANOL:
    the intro lead (0:00-0:08), the organ stack (0:08-0:40) and what comes after."""
    import librosa

    w = int(STEP * sr)
    rows = []
    for i in range(len(mono) // w):
        seg = np.asarray(mono[i * w:(i + 1) * w], dtype=np.float32)
        loud = np.sqrt(np.mean(seg ** 2)) >= 1e-3
        rows.append(librosa.feature.mfcc(y=seg, sr=sr, n_mfcc=13)[1:].mean(axis=1) if loud else None)
    steps = [float(np.linalg.norm(rows[i] - rows[i - 1])) for i in range(1, len(rows))
             if rows[i] is not None and rows[i - 1] is not None]
    usual = float(np.median(steps)) if steps else 0.0
    out, start = [], None
    for i, r in enumerate(rows):
        jump = (i > 0 and r is not None and rows[i - 1] is not None
                and np.linalg.norm(r - rows[i - 1]) > CHANGE * usual)
        if start is not None and (r is None or jump):
            out.append((start * STEP, i * STEP))
            start = None
        if r is not None and start is None:
            start = i
    if start is not None:
        out.append((start * STEP, len(rows) * STEP))
    return out


def _band(x: np.ndarray, sr: int, low: float | None, high: float | None) -> np.ndarray:
    from scipy.signal import butter, sosfiltfilt

    if low and high:
        sos = butter(4, [low, high], "band", fs=sr, output="sos")
    elif low:
        sos = butter(4, low, "high", fs=sr, output="sos")
    else:
        sos = butter(4, high, "low", fs=sr, output="sos")
    return sosfiltfilt(sos, x, axis=-1)


def _octave_below(mono: np.ndarray, sr: int, note: dict) -> float:
    """dB of the octave below the note against the note itself."""
    a, b = int((note["start"] + 0.05) * sr), int(min(note["end"], note["start"] + 0.5) * sr)
    seg = mono[a:b] * np.hanning(b - a)
    spec = np.abs(np.fft.rfft(seg, 1 << 16))
    f = np.fft.rfftfreq(1 << 16, 1 / sr)
    hz = 440 * 2 ** ((note["pitch"] - 69) / 12)
    peak = lambda h: float(spec[(f > h * 0.97) & (f < h * 1.03)].max())   # noqa: E731
    return 20 * np.log10(peak(hz / 2) / max(peak(hz), 1e-12) + 1e-12)


def stacked(tune, under) -> bool:
    """True when the notes under the tune are mostly the tune again (octaves stacked under
    it, as on ETHANOL), not chords of their own: most of their time is under a tune note."""
    from . import sound

    total = shared = 0.0
    for n in under:
        a, b = sound._times(n)
        total += b - a
        for m in tune:
            c, d = sound._times(m)
            shared += max(0.0, min(b, d) - max(a, c))
    return total > 0 and shared / total >= 0.8


def low_note(y: np.ndarray, sr: int, notes: list[dict], within: tuple[float, float]) -> dict | None:
    """A held synth note in the bass stem, not an 808 hit: no pitch drop or slide, held
    0.3 s or more, inside `within`, mostly its own sound (purity 0.6 or more); the cleanest.
    On ETHANOL: B1 at 0:10.2, the super synth layered in octaves low under everything."""
    found = [(purity(y, sr, n), n) for n in notes
             if not n.get("drop") and not n.get("slides") and n["end"] - n["start"] >= 0.3
             and within[0] <= n["start"] < within[1]]
    found = [(p, n) for p, n in found if p is not None and p >= 0.6]
    return max(found, key=lambda pn: pn[0])[1] if found else None


def super_synth(stem: np.ndarray, sr: int, tune, clues: dict | None, name: str,
                split=None, low=None) -> vital.Preset | None:
    """One wide Vital synth for a stack of layers that play the same notes: built from the
    first clear note of the longest section (sections()) of the moving layer (layers()).
    Oscillator 1 is the solid middle (overtones 1-BODY, narrow); oscillator 3 the rest of
    the same overtones, wide with unison; oscillator 2 a sine an octave down when the
    song has one under the note. Together they make the note's measured overtones."""
    from types import SimpleNamespace

    from . import sound

    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    held, moving = split if split is not None else layers(x, sr)
    mono = moving.mean(axis=0)
    parts = sections(x.mean(axis=0), sr)   # the whole stem: the moving layer alone hides a change of sound
    if not parts:
        return None
    a0, b0 = max(parts, key=lambda p: p[1] - p[0])
    source = "the synth stem"
    note = None
    if low is not None:   # (bass stem, its notes): a stack played low lands with the 808
        bass_x, bass_notes = low
        bass_x = np.atleast_2d(np.asarray(bass_x, dtype=np.float64))
        note = low_note(bass_x.mean(axis=0), sr, bass_notes, (a0, b0))
        if note is not None:
            # The splitter keeps a low synth's bottom in the bass stem and sends its top to the
            # synth stem: its overtones are read from both together (on ETHANOL, harmonics 7-12
            # came within 3 dB of the real track; from the bass stem alone, up to 9 dB short).
            # Brightness and width come from the bass stem: the synth stem holds other parts too.
            top_from = moving[:, :bass_x.shape[1]] if moving.shape[0] == bass_x.shape[0] else moving.mean(axis=0)
            mono = (bass_x[:, :top_from.shape[-1]] + top_from).mean(axis=0)
            x, moving, source = bass_x, bass_x, "the bass stem, where it plays low"
    if note is None:
        inside = [n for n in tune if a0 <= sound._times(n)[0] < b0]
        one = cleanest(moving, sr, inside, shortest=0.2) if inside else None
        if not one:
            return None
        note = one[0] if isinstance(one[0], dict) else {"start": one[0].start, "end": one[0].end, "pitch": one[0].pitch}
    note = {"start": note["start"], "end": note["end"], "pitch": note["pitch"], "cents": note.get("cents")}
    a, b = _span(note)
    pitches = [note["pitch"]]
    levels = overtones(mono, sr, [note], count=LEAD_HARMONICS, shortest=0.15, until=min(0.4, b - a))
    low_stack = source != "the synth stem"
    target = None if low_stack else _stem_brightness(mono, sr, [note])
    if target:
        levels = tilt_to(levels, pitches, target)
    body, top = levels.copy(), levels.copy()
    body[BODY:], top[:BODY] = 0.0, 0.0
    seg = x[:, int(a * sr):int(b * sr)]
    wide = x.shape[0] == 2
    mid_w = sound._width(_band(seg, sr, 250, 3000)) if wide else 0.0
    top_w = sound._width(_band(seg, sr, 3000, None)) if wide else 0.0
    if low_stack:
        top_w = mid_w   # its top went to the synth stem with the other parts: as wide as its middle
    spread = sound.detune(moving, sr, [note])
    under = _octave_below(mono, sr, note)

    gain = lambda v: float(np.sqrt(np.sum(v ** 2)))   # noqa: E731
    loudest = max(gain(body), gain(top), 1e-9)
    where_ = where([SimpleNamespace(start=a, end=b, pitch=note["pitch"])])
    about = (f"Rebuilt by utopia.lab as one synth for the layers that play the melody together, from "
             f"{where_} in {source}: the middle (its first {BODY} overtones, width {mid_w:.2f}), the top (the rest, "
             f"width {top_w:.2f})" + (", and a sub an octave down" if under > SUB_FROM else "")
             + (f"; brightness {target:.0f} Hz." if target else "."))
    if spread:
        about += f" Its voices spread {spread['cents']:.0f} cents."
    preset = vital.Preset(f"{name} super synth", about)
    u = unison(spread, mid_w, 3, 15.0)
    preset.oscillator(1, vital.from_harmonics(body), level=0.6 * gain(body) / loudest, voices=u["voices"],
                      detune=u["detune"], spread=float(np.clip(mid_w * MID_SPREAD, 0, 1)))
    if gain(top) > 0.05 * loudest:
        preset.oscillator(3, vital.from_harmonics(top), level=0.6 * gain(top) / loudest, voices=7,
                          detune=max(u["detune"], 20.0), spread=float(np.clip(top_w / TOP_WIDEST, 0, 1)))
    if under > SUB_FROM:
        preset.oscillator(2, "sine", level=0.6 * 10 ** (under / 20), voices=1, transpose=-12)
    preset.envelope(0.005 / 0.9, 0.3, 1.0, 0.12 / 1.43)
    preset.set(polyphony=8.0, legato=0.0)
    preset.set(chorus_on=1.0, chorus_dry_wet=float(np.clip(top_w * 0.8, 0.1, 0.3)))
    preset.set(reverb_on=1.0, reverb_dry_wet=0.1, reverb_decay_time=reverb_decay(1.2))
    return preset


GLIDE = 0.2   # seconds of portamento between held notes: a smooth default (one note a clip can't show it)
SWOOP_FROM = 3.0    # semitones under the held note: lower than this at a note's start is a swoop up into it
SWOOP_HIDDEN = 2.0  # the stem shows the last half of a swoop: the note before still rings over its start
                    # (ETHANOL's Glidey: read 5 semitones over 0.16 s; its own track, about 10 over 0.3 s)
SWOOP_DECAY = 1.3   # Vital's envelope-2 decay for a swoop taking this many times as long (its curve settles late)


def swoop(mono: np.ndarray, sr: int, pitch: int) -> tuple[float, float] | None:
    """(semitones, seconds) of the swoop up into a held note, when its notes start low
    and rise into it (ETHANOL's Glidey: about 10 semitones over 0.3 s), read where the
    stem's pitch sits under the note and then reaches it; the median over every swoop."""
    import librosa

    hop = 256
    f0, _, _ = librosa.pyin(np.asarray(mono, dtype=np.float32), fmin=50, fmax=1000, sr=sr,
                            frame_length=2048, hop_length=hop)
    rel = librosa.hz_to_midi(f0) - pitch
    found, i = [], 0
    while i < len(rel):
        if not np.isnan(rel[i]) and -14 < rel[i] < -SWOOP_FROM:
            j = i
            while j < len(rel) and j - i < int(0.8 * sr / hop) and not (abs(np.nan_to_num(rel[j], nan=-99)) < 0.5):
                j += 1
            if j < len(rel) and j - i >= 3 and abs(rel[j]) < 0.5 and np.nanmin(rel[i:j]) >= -14:
                found.append((-float(np.nanmin(rel[max(0, i - 2):j])), (j - i) * hop / sr))
            i = j + 1
        else:
            i += 1
    if len(found) < 2:
        return None
    depth = min(12.0, SWOOP_HIDDEN * float(np.median([d for d, _ in found])))
    return depth, SWOOP_HIDDEN * float(np.median([s for _, s in found]))


def held_part(stem: np.ndarray, sr: int, clues: dict | None, name: str, split=None) -> vital.Preset | None:
    """A Vital preset for a note held under the tune for seconds (ETHANOL's Glidey):
    the held layer (layers()) where it's loudest for HELD_FOR seconds, its note found
    from its spectrum, its overtones, swell and width; mono with a smooth glide.
    None when nothing is held that long."""
    import librosa

    from . import sound

    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    held, moving = split if split is not None else layers(x, sr)
    mono = held.mean(axis=0)
    w = int(HELD_FOR * sr)
    if len(mono) < w:
        return None
    energy = np.convolve(mono ** 2, np.ones(sr // 10), "valid")[:: sr // 10]
    win = int(HELD_FOR * 10)
    if len(energy) <= win:
        return None
    sums = np.convolve(energy, np.ones(win), "valid")
    i = int(np.argmax(sums))
    a, b = i / 10, i / 10 + HELD_FOR
    if 10 * np.log10(sums[i] / max(float(np.sum(moving.mean(axis=0)[int(a * sr):int(b * sr)] ** 2)), 1e-12)
                     + 1e-12) < -6:
        return None   # what's held is quiet next to what moves: no held part
    seg = mono[int(a * sr):int(b * sr)].astype(np.float32)
    f0 = librosa.yin(seg, fmin=50, fmax=1200, sr=sr, frame_length=4096)
    pitch = int(round(float(np.median(librosa.hz_to_midi(f0)))))
    note = {"start": a, "end": b, "pitch": pitch}
    levels = overtones(mono, sr, [note], count=LEAD_HARMONICS, shortest=1.0, at=0.5, until=HELD_FOR - 0.5)
    width = sound._width(held[:, int(a * sr):int(b * sr)]) if held.shape[0] == 2 else 0.0
    from types import SimpleNamespace
    note_text = where([SimpleNamespace(start=a, end=b, pitch=pitch)])
    preset = vital.Preset(f"{name} held", (
        f"Rebuilt by utopia.lab from the note held under the melody ({note_text}): its overtones and "
        f"width {width:.2f}; mono, gliding {GLIDE:.1f} s into the next note. A fade drawn in your DAW "
        "(volume automation) isn't in the preset: draw it on the track."))
    preset.oscillator(1, vital.from_harmonics(levels), level=0.6, voices=3 if width >= 0.04 else 1,
                      detune=10.0, spread=float(np.clip(width * 2, 0, 1)))
    preset.envelope(0.1, 0.5, 1.0, 0.8)
    preset.mono(glide=GLIDE, legato=True)
    on = np.where(energy >= energy.max() * 10 ** -1.2)[0]     # where the held note plays (12 dB)
    first, last = int(max(0, on[0] / 10 - 0.5) * sr), int((on[-1] / 10 + 1.0) * sr)
    scoop = swoop(x.mean(axis=0)[first:last], sr, pitch)
    if scoop:
        depth, seconds = scoop
        # Envelope 2 starts the note `depth` semitones low and lets it rise into place; Vital's
        # decay curve rises fast then settles, as the song's swoop does.
        preset.envelope(0.0, seconds * SWOOP_DECAY, 0.0, 0.01, n=2)
        preset.modulate("env_2", "osc_1_transpose", -depth)
        preset.data["comments"] += f" Each note swoops up {depth:.0f} semitones into place over {seconds:.2f} s."
    preset.set(reverb_on=1.0, reverb_dry_wet=0.2, reverb_decay_time=reverb_decay(2.5))
    return preset


def intro_synth(stem: np.ndarray, sr: int, tune, clues: dict | None, name: str) -> vital.Preset | None:
    """The intro's own synth, when the song opens on a different sound from its main one
    (ETHANOL's Dubstep Lead, 0:00-0:08): a lead (lead()) from the first section's notes,
    when that section isn't the longest one. None when the song opens on its main sound."""
    from . import sound

    x = np.atleast_2d(np.asarray(stem, dtype=np.float64))
    parts = sections(x.mean(axis=0), sr)
    if len(parts) < 2:
        return None
    first, main = parts[0], max(parts, key=lambda p: p[1] - p[0])
    if first == main:
        return None
    inside = [n for n in tune if first[0] <= sound._times(n)[0] < first[1]]
    if len(inside) < 2:
        return None
    end = int(first[1] * sr)
    preset = lead(x[:, :end], sr, inside, clues, name)
    preset.data["preset_name"] = f"{name} intro synth"
    preset.data["comments"] = preset.data["comments"].replace("from the melody's", "from the intro's", 1)
    return preset

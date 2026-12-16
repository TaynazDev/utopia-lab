"""utopia.lab's own little sounds for the terminal.

Made here in code (soft FM bells and a key click, in C♯ minor), written once to
WAV files, and played with macOS's built-in `afplay` without waiting for them.
Nothing is downloaded. Sounds only play in a terminal, and never when
UTOPIA_SOUNDS=off.

    open   when `utopia` shows its home screen: four rising bell chords,
           C♯m → A → E → B, about 2 seconds each, twice round, then a quieter
           round with the pad swelling in on top
    tick   when a step finishes: a quiet key click
    done   when a track is ready: a quick bright arpeggio
    error  when something fails: two falling notes
    home   then the home screen's music: the same four chords as an airy
           stereo pad (detuned voices, shimmer, air and a long reverb), looped
           quietly (homeloop.py plays both, and stops them the moment
           anything else runs in the Terminal)
    screech1-4  now and then over the pad: a distant bowed-metal screech
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
VERSION = 8  # bump when a sound changes, so the saved WAVs are made again


def enabled(stream=None) -> bool:
    stream = stream or sys.stderr
    if os.environ.get("UTOPIA_SOUNDS", "").lower() in ("off", "0", "no", "false"):
        return False
    return shutil.which("afplay") is not None and hasattr(stream, "isatty") and stream.isatty()


def play(name: str, stream=None) -> None:
    """Play one of the sounds without waiting for it to finish. Never raises."""
    if not enabled(stream):
        return
    try:
        path = _file(name)
        subprocess.Popen(["afplay", str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except (OSError, ValueError):
        pass


def home(stream=None) -> None:
    """Start the home screen's music: the bell, then the pad loop, until anything
    else runs in this Terminal. Returns at once. Never raises."""
    if not enabled(stream):
        return
    try:
        tty = os.ttyname((stream or sys.stdout).fileno())
        subprocess.Popen([sys.executable, "-m", "utopialab.homeloop", tty, str(os.getppid()),
                          str(_file("open")), str(_file("home")), str(folder() / "home.playing"),
                          *(str(_file(f"screech{n}")) for n in range(1, len(SCREECHES) + 1))],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, ValueError):
        pass


def folder() -> Path:
    base = os.environ.get("UTOPIA_MODELS")
    root = Path(base).expanduser().parent if base else Path.home() / "Library" / "Application Support" / "utopia.lab"
    return root / "sounds"


def _file(name: str) -> Path:
    path = folder() / f"{name}-v{VERSION}.wav"
    if not path.is_file():
        y = MAKERS[name]() * LEVEL.get(name, 1.0)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        with wave.open(str(part), "wb") as w:
            w.setnchannels(1 if y.ndim == 1 else y.shape[1])
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
        part.replace(path)
    return path


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _bell(midi: float, length: float, decay: float, brightness: float = 2.0) -> np.ndarray:
    """A soft FM bell: a sine whose tone starts bright and mellows as it fades."""
    t = np.arange(int(length * SR)) / SR
    f = _hz(midi)
    index = brightness * np.exp(-t / (decay * 0.35))
    y = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * 2 * f * t))
    attack = np.minimum(1.0, t / 0.004)
    return y * attack * np.exp(-t / decay)


def _place(total: float, parts: list[tuple[float, np.ndarray, float]]) -> np.ndarray:
    out = np.zeros(int(total * SR))
    for at, y, gain in parts:
        s = int(at * SR)
        n = min(len(y), len(out) - s)
        out[s:s + n] += gain * y[:n]
    fade = int(0.02 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


# The home screen's chords, C♯ minor i → VI → III → VII: C♯m, A, E, B. Voiced
# close together around the original bell so each moves only a little, each
# with its root low underneath; the third, E, lifts above the first.
HOME_CHORDS = [
    ([61, 68, 73, 76], 37),  # C♯m: C♯4 G♯4 C♯5 E5, over C♯2
    ([61, 64, 69, 73], 33),  # A:   C♯4 E4 A4 C♯5, over A1
    ([64, 71, 76, 80], 40),  # E:   E4 B4 E5 G♯5, over E2: a lift, its top above the first chord's
    ([59, 63, 66, 71], 35),  # B:   B3 D♯4 F♯4 B4, over B1
]
HOME_STEP = 2.0  # seconds per chord, for the bells and the pad
BELL_ROUNDS = 2  # the bells go round the four chords this many times, then a quieter round under the pad
LAST_ROUND_GAIN = (0.5, 0.18)  # the quieter round fades from this to this while the pad swells in


def _bell_chord(notes: list[int], low: int) -> list[tuple[float, np.ndarray, float]]:
    """One rising bell chord over a quiet low swell, starting at 0."""
    parts = [(i * 0.075, _bell(m, 1.3, 0.55, 1.6), 0.16) for i, m in enumerate(notes)]
    t = np.arange(int(1.4 * SR)) / SR
    swell = np.sin(2 * np.pi * _hz(low) * t) * np.minimum(1, t / 0.25) * np.exp(-t / 0.6)
    return parts + [(0.0, swell, 0.18)]


def _open() -> np.ndarray:
    """The home screen's opening, in stereo: the four chords as rising bells,
    BELL_ROUNDS times, then once more quieter while the pad swells in on top.
    It ends exactly where the pad loop starts, on the first chord, so the loop
    (`home`) carries straight on."""
    loop_len = HOME_STEP * len(HOME_CHORDS)
    total = loop_len * (BELL_ROUNDS + 1)
    parts = []
    for r in range(BELL_ROUNDS + 1):
        for i, (notes, low) in enumerate(HOME_CHORDS):
            at = r * loop_len + i * HOME_STEP
            if r < BELL_ROUNDS:
                gain = 1.0
            else:  # the last round fades back as the pad comes up
                start, end = LAST_ROUND_GAIN
                gain = start + (end - start) * i / (len(HOME_CHORDS) - 1)
            parts += [(at + t, y, g * gain) for t, y, g in _bell_chord(notes, low)]
    bells = _place(total, parts)
    out = np.stack([bells, bells], axis=1)
    pad = _home() * (LEVEL["home"] / LEVEL["open"])  # at the loop's own level once this file is scaled
    n = len(pad)
    swell = np.sin(np.linspace(0, np.pi / 2, n)) ** 2  # a smooth swell from silence to full
    out[-n:] += pad * swell[:, None]
    return out


def _tick() -> np.ndarray:
    t = np.arange(int(0.05 * SR)) / SR
    click = np.sin(2 * np.pi * 1760 * t) * np.exp(-t / 0.008) + 0.4 * np.sin(2 * np.pi * 3520 * t) * np.exp(-t / 0.003)
    return _place(0.06, [(0.0, click * np.minimum(1, t / 0.0008), 0.12)])


def _done() -> np.ndarray:
    # E5 G♯5 B5 E6: bright and quick.
    notes = [76, 80, 83, 88]
    return _place(1.2, [(i * 0.06, _bell(m, 1.0, 0.35, 2.4), 0.17) for i, m in enumerate(notes)])


def _error() -> np.ndarray:
    # E4 then C4: soft and low, a little hollow (odd harmonics only).
    def hollow(midi: float, length: float) -> np.ndarray:
        t = np.arange(int(length * SR)) / SR
        f = _hz(midi)
        y = sum(np.sin(2 * np.pi * k * f * t) / k for k in (1, 3, 5))
        return y * np.minimum(1, t / 0.006) * np.exp(-t / 0.18)

    return _place(0.6, [(0.0, hollow(64, 0.3), 0.2), (0.14, hollow(60, 0.45), 0.22)])


def _pad_note(midi: float, length: float, rng: np.random.Generator) -> np.ndarray:
    """One airy pad note in stereo: seven voices detuned a few cents apart and
    spread across left and right, mostly sine with a breath of its octave,
    swelling in slowly and fading out long."""
    t = np.arange(int(length * SR)) / SR
    f = _hz(midi)
    out = np.zeros((len(t), 2))
    for k, cents in enumerate((-9, -6, -3, 0, 3, 6, 9)):
        fk = f * 2 ** (cents / 1200)
        phase = rng.uniform(0, 2 * np.pi)
        y = np.sin(2 * np.pi * fk * t + phase) + 0.18 * np.sin(2 * np.pi * 2 * fk * t + phase)
        pan = k / 6  # 0 = left, 1 = right
        out[:, 0] += y * np.cos(pan * np.pi / 2)
        out[:, 1] += y * np.sin(pan * np.pi / 2)
    attack, release = 0.9, 1.4
    env = np.clip(np.minimum(t / attack, (length - t) / release), 0, 1) ** 2
    return out * env[:, None] / 7


def _air(period: float, repeats: int, rng: np.random.Generator) -> np.ndarray:
    """A soft breath of high noise (around 5-9 kHz), the "air" over a pad. It
    repeats exactly every `period` seconds, so the loop has no seam."""
    from scipy.signal import butter, sosfilt

    one = rng.standard_normal((int(period * SR), 2))
    sos = butter(2, [5000, 9000], btype="bandpass", fs=SR, output="sos")
    return sosfilt(sos, np.tile(one, (repeats + 1, 1)), axis=0)[len(one):]  # the first round warms the filter


def _hall(y: np.ndarray, seconds: float, rng: np.random.Generator) -> np.ndarray:
    """A long, soft reverb: the sound convolved with fading noise, darker as it
    fades, different on each side so it opens out wide."""
    from scipy.signal import butter, fftconvolve, sosfilt

    n = int(seconds * SR)
    t = np.arange(n) / SR
    tail = rng.standard_normal((n, 2)) * np.exp(-t / (seconds / 5))[:, None]
    tail = sosfilt(butter(1, 3500, fs=SR, output="sos"), tail, axis=0)  # a soft, dark hall
    tail /= np.sqrt(np.sum(tail ** 2, axis=0))
    return np.stack([fftconvolve(y[:, c], tail[:, c]) for c in range(2)], axis=1)


def _home() -> np.ndarray:
    """The same four chords as an airy pad in stereo, looping without a seam.

    It's made twice over and the second time round is kept: by then the pad
    and its reverb are ringing over from the first, the way they will when the
    file plays again."""
    loop_len = HOME_STEP * len(HOME_CHORDS)
    overlap = 1.2  # each chord swells in under the last one's fade
    dry = np.zeros((int((2 * loop_len + overlap) * SR), 2))
    for i, (notes, low) in enumerate(HOME_CHORDS * 2):
        rng = np.random.default_rng(7 + i % len(HOME_CHORDS))  # a chord sounds the same each time round
        voice = sum(_pad_note(m, HOME_STEP + overlap, rng) for m in notes)
        voice = voice + 0.35 * sum(_pad_note(m + 12, HOME_STEP + overlap, rng) for m in notes[-2:])  # shimmer
        voice = voice + 0.6 * _pad_note(low + 12, HOME_STEP + overlap, rng)  # the root, soft underneath
        s = int(i * HOME_STEP * SR)
        dry[s:s + len(voice)] += voice
    rng = np.random.default_rng(99)
    air = _air(loop_len, 3, rng)[:len(dry)]
    dry += 0.012 * air * (0.6 + 0.4 * np.sin(2 * np.pi * np.arange(len(dry)) / SR / loop_len))[:, None]
    wet = _hall(dry, 4.0, rng)[:len(dry)]
    mixed = 0.55 * dry + 0.9 * wet
    n = int(loop_len * SR)
    loop = mixed[n:2 * n]
    return 0.16 * loop / np.max(np.abs(loop))


# The distant metal screeches that now and then drift over the pad: a bow on a
# metal plate far away in a huge space. Each is (base note, glide in semitones,
# seconds, seed): high notes from C♯ minor so they sit with the pad, each sliding
# a little, two up and two down.
SCREECHES = [(80, 0.6, 5.0, 1), (85, -0.8, 4.0, 2), (76, 1.0, 6.0, 3), (88, -0.5, 3.5, 4)]
PLATE = (1.0, 1.593, 2.135, 2.296, 2.653, 3.156)  # a metal plate's out-of-tune overtones


def _screech(midi: float, glide: float, length: float, seed: int) -> np.ndarray:
    """A bowed-metal screech, far away: the plate's overtones, roughened by the
    bow's grain, sliding slowly, swelling and fading, mostly reverb."""
    from scipy.signal import butter, sosfilt

    rng = np.random.default_rng(seed)
    t = np.arange(int(length * SR)) / SR
    slide = 2 ** (glide * (t / length) ** 1.5 / 12)  # starts steady, then bends
    wobble = 1 + 0.004 * np.sin(2 * np.pi * rng.uniform(4.5, 6.5) * t)  # the bow's unsteady hand
    grain = sosfilt(butter(2, 40, fs=SR, output="sos"), rng.standard_normal(len(t)))
    grain = 1 + 2.5 * grain / np.max(np.abs(grain))  # the bow sticking and slipping
    y = np.zeros(len(t))
    for k, ratio in enumerate(PLATE):
        f = _hz(midi) * ratio * slide * wobble
        weight = rng.uniform(0.3, 1.0) / (1 + 0.5 * k)
        y += weight * np.sin(2 * np.pi * np.cumsum(f) / SR + rng.uniform(0, 2 * np.pi))
    rasp = sosfilt(butter(2, [_hz(midi) * 0.8, _hz(midi) * 3.5], btype="bandpass", fs=SR, output="sos"),
                   rng.standard_normal(len(t)))
    y = y * np.clip(grain, 0, None) + 0.8 * rasp / np.max(np.abs(rasp))
    swell = np.clip(np.minimum(t / (0.45 * length), (length - t) / (0.35 * length)), 0, 1) ** 1.5
    y *= swell
    far = sosfilt(butter(2, [250, 5000], btype="bandpass", fs=SR, output="sos"), y)  # distance takes the edges off
    dry = np.stack([far, far], axis=1)
    pad = np.zeros((int(0.12 * SR), 2))  # a gap before the reverb: a big space
    wet = _hall(np.concatenate([pad, dry, np.zeros((int(7 * SR), 2))]), 7.0, rng)
    wet = wet[:len(dry) + len(pad) + int(7 * SR)]
    out = 0.12 * np.concatenate([dry, np.zeros((len(wet) - len(dry), 2))]) + wet
    target = 10 ** (-41 / 20)  # quieter than the pad (about -36 dB): in the distance
    active = out[: int((length + 2) * SR)]
    return out * target / np.sqrt(np.mean(active ** 2))


LEVEL = {"open": 0.55, "done": 0.55, "error": 0.8, "home": 0.5}  # notification sounds sit politely under music
MAKERS = {"open": _open, "tick": _tick, "done": _done, "error": _error, "home": _home}
for _n, _args in enumerate(SCREECHES, 1):
    MAKERS[f"screech{_n}"] = (lambda a=_args: _screech(*a))

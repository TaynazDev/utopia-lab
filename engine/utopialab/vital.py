"""Vital presets, written from code.

A .vital preset is JSON: Vital's default patch (presets/vital_init.json, saved
from Vital 1.5) with the settings we measure changed. Vital stores most
settings in its own scales, taken from its source (src/common/synth_parameters.cpp):

- envelope times: the fourth root of the seconds (quartic)
- filter cutoff: a MIDI note number (semitones), 8 to 136
- oscillator and sample levels: the square root of the gain (quadratic)
- unison detune: the square root of Vital's 0-100 % (quadratic)
- glide (portamento) time: log2 of the seconds (exponential)

A wavetable frame is 2048 float32 samples, base64. The sample oscillator's
sound is stored in the preset itself (16-bit mono, base64), so a sampler
preset carries its own hit.

render() plays notes through the real Vital (the Audio Unit, through Spotify's
pedalboard), for tests and for checking a preset against its stem. It's
optional: writing presets needs neither.
"""
from __future__ import annotations

import base64
import copy
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

TEMPLATE = Path(__file__).resolve().parent / "presets" / "vital_init.json"
FRAME = 2048
DESTINATIONS = {"filter 1": 0, "filter 2": 1, "filter 1+2": 2, "effects": 3, "direct out": 4}
FILTER_MODELS = {"analog": 0, "dirty": 1, "ladder": 2, "digital": 3, "diode": 4}
DISTORTIONS = {"soft clip": 0, "hard clip": 1, "linear fold": 2, "sine fold": 3, "bit crush": 4, "down sample": 5}
# Ranges of the settings modulate() can reach, from Vital's source (an oscillator's
# setting is named without its osc_N_ prefix).
RANGES = {"transpose": (-48.0, 48.0), "sample_transpose": (-48.0, 48.0), "filter_1_cutoff": (8.0, 136.0),
          "filter_2_cutoff": (8.0, 136.0), "level": (0.0, 1.0), "wave_frame": (0.0, 256.0)}
AU = Path("/Library/Audio/Plug-Ins/Components/Vital.component")


@lru_cache(maxsize=1)
def _template() -> dict:
    return json.loads(TEMPLATE.read_text(encoding="utf-8"))


def _seconds(s: float) -> float:
    """Seconds as Vital stores an envelope time."""
    return float(np.clip(s, 0.0, 32.0)) ** 0.25


def _note(hz: float) -> float:
    return float(np.clip(69 + 12 * np.log2(max(hz, 1e-3) / 440), 8, 136))


def shape(name: str) -> np.ndarray:
    """One cycle of a basic wave: sine, triangle, saw or square."""
    phase = np.arange(FRAME) / FRAME
    waves = {
        "sine": np.sin(2 * np.pi * phase),
        "triangle": 1 - 4 * np.abs(phase - 0.5),
        "saw": 1 - 2 * phase,
        "square": np.where(phase < 0.5, 1.0, -1.0),
    }
    return waves[name].astype(np.float32)


def from_harmonics(levels) -> np.ndarray:
    """One cycle built from overtone levels (levels[0] is the fundamental), in sine phase."""
    phase = 2 * np.pi * np.arange(FRAME) / FRAME
    wave = sum(a * np.sin((k + 1) * phase) for k, a in enumerate(levels))
    peak = float(np.max(np.abs(wave))) or 1.0
    return (wave / peak).astype(np.float32)


class Preset:
    """A Vital patch: start from Vital's default, change what we measured, write it."""

    def __init__(self, name: str, comments: str = ""):
        self.data = copy.deepcopy(_template())
        self.data.update(preset_name=name, author="utopia.lab", comments=comments, preset_style="")
        self.s = self.data["settings"]

    # Sources --------------------------------------------------------------

    def oscillator(self, n: int = 1, wave=None, *, level: float = 0.5, voices: int = 1, detune: float = 20.0,
                   spread: float = 1.0, transpose: int = 0, destination: str = "filter 1") -> "Preset":
        """Turn on oscillator n (1-3). `wave`: a shape name or one 2048-sample cycle.
        `level` is gain (0-1); `detune` is Vital's unison detune, 0-100 %."""
        p = f"osc_{n}_"
        self.s[p + "on"] = 1.0
        self.s[p + "level"] = float(np.clip(level, 0, 1)) ** 0.5
        self.s[p + "unison_voices"] = float(np.clip(int(voices), 1, 16))
        self.s[p + "unison_detune"] = float(np.clip(detune, 0, 100)) ** 0.5
        self.s[p + "stereo_spread"] = float(np.clip(spread, 0, 1))
        self.s[p + "transpose"] = float(np.clip(transpose, -48, 48))
        self.s[p + "destination"] = float(DESTINATIONS[destination])
        if wave is not None:
            self.wavetable(n, shape(wave) if isinstance(wave, str) else wave)
        return self

    def wavetable(self, n: int, cycle, name: str = "utopia.lab") -> "Preset":
        """Oscillator n's wavetable: one cycle of FRAME samples, or a list of cycles spread
        evenly over Vital's frames 0-256 (it blends between them as wave_frame moves)."""
        cycles = cycle if isinstance(cycle, (list, tuple)) else [cycle]
        frames = []
        for i, c in enumerate(cycles):
            c = np.asarray(c, dtype="<f4")
            if len(c) != FRAME:
                c = np.interp(np.arange(FRAME) / FRAME, np.arange(len(c)) / len(c), c).astype("<f4")
            position = round(256 * i / (len(cycles) - 1)) if len(cycles) > 1 else 0
            frames.append({"position": position, "wave_data": base64.b64encode(c.tobytes()).decode()})
        table = copy.deepcopy(self.s["wavetables"][n - 1])
        table["name"] = name
        table["groups"] = [{"components": [{
            "type": "Wave Source", "interpolation": 1, "interpolation_style": 1, "keyframes": frames,
        }]}]
        self.s["wavetables"][n - 1] = table
        self.s[f"osc_{n}_wave_frame"] = 0.0
        return self

    def sample(self, y: np.ndarray, sr: int, name: str, *, keytrack: bool = True, loop: bool = False,
               level: float = 0.5, transpose: int = 0, cents: float = 0.0,
               destination: str = "filter 1") -> "Preset":
        """Put a real recording in Vital's sample oscillator (mono, stored in the preset).
        With keytrack on, it plays at its recorded pitch on C4 (note 60): set `transpose`
        (semitones) and `cents` so its own pitch lands there."""
        y = np.asarray(y, dtype=np.float64)
        if y.ndim > 1:
            y = y.mean(axis=0 if y.shape[0] < y.shape[1] else 1)
        peak = float(np.max(np.abs(y))) or 1.0
        pcm = np.round(y / peak * 32767 * 0.98).astype("<i2")
        self.s["sample"] = {"name": name, "length": int(len(pcm)), "sample_rate": int(sr),
                            "samples": base64.b64encode(pcm.tobytes()).decode()}
        self.s["sample_on"] = 1.0
        self.s["sample_keytrack"] = 1.0 if keytrack else 0.0
        self.s["sample_loop"] = 1.0 if loop else 0.0
        self.s["sample_level"] = float(np.clip(level, 0, 1)) ** 0.5
        self.s["sample_transpose"] = float(np.clip(transpose, -48, 48))
        self.s["sample_tune"] = float(np.clip(cents / 100, -1, 1))
        self.s["sample_destination"] = float(DESTINATIONS[destination])
        self.s["sample_random_phase"] = 0.0
        return self

    # Shaping --------------------------------------------------------------

    def envelope(self, attack: float, decay: float, sustain: float, release: float, n: int = 1) -> "Preset":
        """Envelope n (1 is the volume), times in seconds, sustain 0-1."""
        p = f"env_{n}_"
        self.s[p + "attack"] = _seconds(attack)
        self.s[p + "decay"] = _seconds(decay)
        self.s[p + "sustain"] = float(np.clip(sustain, 0, 1))
        self.s[p + "release"] = _seconds(release)
        return self

    def filter(self, cutoff_hz: float, resonance: float = 0.2, model: str = "analog", n: int = 1) -> "Preset":
        """A low-pass filter at cutoff_hz; resonance 0-1."""
        p = f"filter_{n}_"
        self.s[p + "on"] = 1.0
        self.s[p + "cutoff"] = _note(cutoff_hz)
        self.s[p + "resonance"] = float(np.clip(resonance, 0, 1))
        self.s[p + "model"] = float(FILTER_MODELS[model])
        self.s[p + "style"] = 0.0
        self.s[p + "blend"] = 0.0   # 0 is low-pass
        return self

    def distortion(self, drive_db: float, kind: str = "soft clip", mix: float = 1.0) -> "Preset":
        """The distortion effect; drive 0-20 dB as Vital shows it."""
        self.s["distortion_on"] = 1.0
        self.s["distortion_drive"] = float(np.clip(drive_db, -30, 30))
        self.s["distortion_type"] = float(DISTORTIONS[kind])
        self.s["distortion_mix"] = float(np.clip(mix, 0, 1))
        return self

    def mono(self, glide: float = 0.0, legato: bool = True) -> "Preset":
        """One note at a time (an 808 or a lead), gliding `glide` seconds between notes."""
        self.s["polyphony"] = 1.0
        self.s["legato"] = 1.0 if legato else 0.0
        self.s["portamento_time"] = float(np.clip(np.log2(glide), -10, 4)) if glide > 0 else -10.0
        return self

    def modulate(self, source: str, destination: str, amount: float) -> "Preset":
        """Route `source` (env_2, lfo_1 ...) to `destination` by `amount` in the destination's
        own units at full swing (semitones for a transpose). Vital stores the amount as a
        share of the destination's range: 0.125 of a transpose's 96 semitones is 12."""
        low, high = RANGES[destination.split("_", 2)[-1] if destination.startswith("osc_") else destination]
        slot = next(i for i, m in enumerate(self.s["modulations"]) if not m.get("source"))
        self.s["modulations"][slot] = {"source": source, "destination": destination}
        self.s[f"modulation_{slot + 1}_amount"] = float(np.clip(amount / (high - low), -1, 1))
        return self

    def set(self, **settings: float) -> "Preset":
        """Any other setting, in Vital's own stored scale."""
        for key, value in settings.items():
            if key not in self.s:
                raise KeyError(f"Vital has no setting called {key}")
            self.s[key] = float(value)
        return self

    # Output ---------------------------------------------------------------

    def json(self) -> str:
        return json.dumps(self.data)

    def write(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.json(), encoding="utf-8")
        return path


# Hearing a preset -------------------------------------------------------------

def available() -> bool:
    """Whether render() can run: Vital's Audio Unit and pedalboard are installed."""
    if not AU.exists():
        return False
    try:
        import pedalboard  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache(maxsize=1)
def _plugin():
    import plistlib

    import pedalboard

    plugin = pedalboard.load_plugin(str(AU))
    return plugin, plistlib.loads(plugin.raw_state)


def render(preset: Preset | str, notes, seconds: float, sr: int = 44100) -> np.ndarray:
    """Stereo audio (2, n) of Vital playing `notes` [(start, end, pitch[, velocity])] with `preset`."""
    import plistlib

    import mido

    plugin, wrapper = _plugin()
    state = dict(wrapper)
    state["jucePluginState"] = (preset.json() if isinstance(preset, Preset) else preset).encode()
    plugin.raw_state = plistlib.dumps(state, fmt=plistlib.FMT_BINARY)
    plugin.reset()
    events = []
    for n in notes:
        start, end, pitch = n[:3]
        velocity = int(n[3]) if len(n) > 3 else 100
        events.append((float(start), 1, mido.Message("note_on", note=int(pitch), velocity=velocity)))
        events.append((float(end), 0, mido.Message("note_off", note=int(pitch), velocity=0)))
    # At the same moment a note ends before the next starts, as a DAW sends them.
    messages = [m.copy(time=t) for t, _, m in sorted(events, key=lambda e: (e[0], e[1]))]
    return plugin(messages, duration=seconds, sample_rate=sr, num_channels=2)

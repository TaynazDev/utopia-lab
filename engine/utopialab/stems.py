"""Stem separation: a song into drums, bass, other and vocals, plus guitar and piano when they play.

The default is Demucs (MIT licence, from Meta AI). BS-Roformer SW (see
nets/run.py, --model bs-roformer-sw) beat it on every stem of a clean test song,
but on ETHANOL it filed the distorted kick with the 808, so Demucs stays the
default until a wider comparison picks the best model for each stem.

On Apple Silicon both run on the GPU through PyTorch's MPS backend. Each model
downloads once; after that everything runs offline.
"""

from __future__ import annotations

import os
import random
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from .audio import Audio, load, save_wav

NAMES = ("drums", "bass", "other", "vocals")
EXTRA = ("guitar", "piano")  # BS-Roformer SW's extra stems: kept when they hold a part, else folded into other
DEFAULT_MODEL = "htdemucs"
FALLBACK_MODEL = "htdemucs"
# How many times the track is split, each time nudged a little in time, and the
# results averaged. Measured on the test tracks: 2 or more finds more hi-hats and
# fewer fake hits than 1. 4 takes about 1.3 minutes for a 5-minute song.
PASSES = 4


def pick_device(choice: str = "auto") -> str:
    import torch

    if choice != "auto":
        return choice
    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


def is_net(model: str) -> bool:
    """Whether `model` is one of ours (nets/run.py) rather than a Demucs model."""
    from .nets import run

    return model in run.MODELS


def downloaded(model: str) -> bool:
    if is_net(model):
        from .nets import run

        return run.downloaded(model)
    return _downloaded(model)


def _downloaded(model: str) -> bool:
    """Whether every file of the Demucs model is already in the Hugging Face cache."""
    try:
        import yaml
        from demucs.hf import DEFAULT_NAMESPACE, hf_repo_name
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return False
    namespace, name = model.split("/", 1) if "/" in model else (DEFAULT_NAMESPACE, model)
    repo = f"{namespace}/{hf_repo_name(name)}"
    bag = try_to_load_from_cache(repo, f"{name}.yaml")
    if not isinstance(bag, str):
        return False
    with open(bag) as file:
        signatures = (yaml.safe_load(file) or {}).get("models") or []
    return bool(signatures) and all(
        isinstance(try_to_load_from_cache(repo, f"{sig}.safetensors"), str) for sig in signatures
    )


@contextmanager
def _offline(on: bool):
    """Keep the Hugging Face hub off the network. Without this it asks online
    for a newer copy of the model on every run, even when one is saved."""
    if not on:
        yield
        return
    from huggingface_hub import constants

    before = constants.HF_HUB_OFFLINE
    constants.HF_HUB_OFFLINE = True
    try:
        yield
    finally:
        constants.HF_HUB_OFFLINE = before


def _split(separator, wav, sr: int) -> dict:
    """Demucs nudges the audio by a random amount (up to half a second) before
    splitting. Fixing that amount makes a track split the same way every time."""
    state = random.getstate()
    random.seed(0)
    try:
        return separator.separate_tensor(wav, sr)[1]
    finally:
        random.setstate(state)


def separate(
    audio: Audio,
    model: str = DEFAULT_MODEL,
    device: str = "auto",
    progress: bool = True,
    passes: int = PASSES,
) -> dict[str, Audio]:
    """Split `audio` into stems. Returns {name: Audio} at the model's sample rate."""
    if is_net(model):
        return _separate_net(audio, model, pick_device(device))
    # A few operations aren't on Apple's GPU yet; let PyTorch run those on the CPU.
    os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
    import torch
    from demucs.api import Separator

    chosen = pick_device(device)
    with _offline(_downloaded(model)):
        separator = Separator(model=model, device=chosen, progress=progress, shifts=max(1, passes))
    samples = audio.samples
    if samples.shape[0] == 1:
        samples = np.repeat(samples, 2, axis=0)  # Demucs only takes stereo
    elif samples.shape[0] > 2:
        samples = samples[:2]  # surround files: the front left and right
    wav = torch.from_numpy(np.ascontiguousarray(samples, dtype=np.float32))
    try:
        parts = _split(separator, wav, audio.sr)
    except (RuntimeError, NotImplementedError):
        if chosen == "cpu":
            raise
        separator.update_parameter(device="cpu")
        parts = _split(separator, wav, audio.sr)
    return {
        name: Audio(part.detach().cpu().numpy().astype(np.float32), separator.samplerate)
        for name, part in parts.items()
    }


def _separate_net(audio: Audio, model: str, device: str) -> dict[str, Audio]:
    from .nets import run

    samples = audio.samples
    if samples.shape[0] == 1:
        samples = np.repeat(samples, 2, axis=0)
    elif samples.shape[0] > 2:
        samples = samples[:2]
    if audio.sr != run.SR:
        import librosa

        samples = librosa.resample(samples, orig_sr=audio.sr, target_sr=run.SR, axis=1)
    net = run.load(model, device)
    raw = run.separate(net, model, samples, device)
    parts = {name: Audio(y.astype(np.float32), run.SR) for name, y in raw.items()}
    # Guitar and piano get stems of their own only when they really play; otherwise
    # what little they caught belongs with the rest of the music.
    share = energy_share(parts)
    for name in EXTRA:
        if name in parts and share.get(name, 0.0) < LEAK:
            parts["other"] = Audio(parts["other"].samples + parts.pop(name).samples, run.SR)
    return parts


SYNTH_MODEL = "bs-roformer-sw"  # splits synths from a distorted 808 far more cleanly than Demucs
SYNTH_PARTS = ("other", *EXTRA)


def with_cleaner_synths(parts: dict[str, Audio], audio: Audio, device: str = "auto") -> dict[str, Audio]:
    """Demucs's drums, bass and vocals with BS-Roformer SW's synths (other), guitar and piano.

    Each model is used where it's strongest. On ETHANOL, Demucs keeps the
    distorted kick with the drums (SW put it in the bass), but leaves so much of
    the distorted 808 in "other" that a note reader there hears the 808, not the
    synth. SW's "other" holds the synth alone."""
    sw = _separate_net(audio, SYNTH_MODEL, pick_device(device))
    sr = parts["drums"].sr
    length = parts["drums"].samples.shape[1]
    out = {name: a for name, a in parts.items() if name not in SYNTH_PARTS}
    for name in SYNTH_PARTS:
        if name not in sw:
            continue
        y = sw[name].samples
        if sw[name].sr != sr:
            import librosa

            y = librosa.resample(y, orig_sr=sw[name].sr, target_sr=sr, axis=1)
        y = y[:, :length] if y.shape[1] >= length else np.pad(y, ((0, 0), (0, length - y.shape[1])))
        out[name] = Audio(np.ascontiguousarray(y, dtype=np.float32), sr)
    return out


def music(parts: dict[str, Audio], sr: int | None = None) -> np.ndarray:
    """All the pitched music that isn't bass or vocals, mixed to mono: other, guitar and piano."""
    return sum(parts[name].mono(sr) for name in ("other", *EXTRA) if name in parts)


def save(stems: dict[str, Audio], folder: Path) -> float:
    """Write each stem as a 24-bit WAV.

    If any stem would clip, every stem is turned down by the same amount, so they
    still add up to the original mix. Returns that gain in dB (0 if none).
    """
    peak = max(float(np.abs(a.samples).max()) for a in stems.values())
    gain = 1.0 if peak <= 0.999 else 0.999 / peak
    for name, a in stems.items():
        save_wav(folder / f"{name}.wav", a.samples * gain, a.sr)
    for name in EXTRA:  # left from an earlier split where that part played
        if name not in stems and (folder / f"{name}.wav").exists():
            (folder / f"{name}.wav").unlink()
    return float(20 * np.log10(gain))


def load_saved(folder: Path) -> dict[str, Audio] | None:
    """Stems written by an earlier run, or None if any are missing."""
    paths = {name: folder / f"{name}.wav" for name in NAMES}
    if not all(p.is_file() for p in paths.values()):
        return None
    paths |= {name: folder / f"{name}.wav" for name in EXTRA if (folder / f"{name}.wav").is_file()}
    return {name: load(p) for name, p in paths.items()}


def energy_share(stems: dict[str, Audio]) -> dict[str, float]:
    """How much of the track's energy is in each stem, as fractions that add to 1."""
    energy = {name: float(np.mean(np.square(a.samples, dtype=np.float64))) for name, a in stems.items()}
    total = sum(energy.values()) or 1.0
    return {name: energy[name] / total for name in (*NAMES, *EXTRA) if name in energy}


# A stem with less of the track's energy than this holds only leakage from the
# other parts. Leaks measure under 1%; real parts about 2% or more, even drums
# under heavily distorted synths.
LEAK = 0.015


def present(stems: dict[str, Audio]) -> set[str]:
    """The stems that hold a real part, not just leakage from the others."""
    return {name for name, share in energy_share(stems).items() if share >= LEAK}

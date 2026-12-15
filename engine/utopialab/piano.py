"""The piano stem's notes, read with Transkun 2.0 (Yan and Duan, MIT licence).

Transkun is trained on real piano recordings and comes with its weights, so it
works offline from the start. On test piano stems (a sampled grand playing
chords and a tune, with drum and 808 bleed), notes right of 1.00:
Basic Pitch 0.67, Transkun 0.99. It's for piano only: on synths and voices it
finds next to nothing.
"""

from __future__ import annotations

from importlib import resources

import numpy as np

from .harmony import Note

_model = None


def _load():
    global _model
    if _model is None:
        import moduleconf
        import torch

        folder = resources.files("transkun") / "pretrained"
        conf = moduleconf.parseFromFile(str(folder / "2.0.conf"))
        model = conf["Model"].module.TransKun(conf=conf["Model"].config)
        state = torch.load(str(folder / "2.0.pt"), map_location="cpu", weights_only=False)
        model.load_state_dict(state.get("best_state_dict", state.get("state_dict")), strict=False)
        _model = model.eval()
    return _model


def available() -> bool:
    try:
        import moduleconf  # noqa: F401
        import transkun  # noqa: F401
    except ImportError:
        return False
    return True


def notes(y: np.ndarray, sr: int) -> list[Note]:
    """Every note in a mono piano signal (pedal moves are left out)."""
    import torch

    model = _load()
    y = np.asarray(y, dtype=np.float32)
    if sr != model.fs:
        import librosa

        y = librosa.resample(y, orig_sr=sr, target_sr=model.fs)
    x = torch.from_numpy(np.stack([y, y], axis=1))  # (samples, channels), like a stereo file
    with torch.no_grad():
        found = model.transcribe(x, discardSecondHalf=False)
    return sorted((Note(float(n.start), float(n.end), int(n.pitch), int(n.velocity))
                   for n in found if n.pitch > 0), key=lambda n: (n.start, n.pitch))

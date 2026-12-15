"""Download, load and run the separation networks, in chunks, on any length of audio.

Two models, picked by testing on beats where the true parts were known:

- "bs-roformer-sw": a whole song into vocals, drums, bass, guitar, piano, other.
  On our trap test song it beat Demucs on every stem (drums 21.4 vs 17.2 dB,
  808 34.0 vs 31.3, music 15.8 vs 11.8).
- "drumsep": a drum stem into kick, snare, toms, hi-hat, ride, crash
  (MDX23C DrumSep by aufr33 and jarredou). On beats built from Logic's
  drum kits it beat our own drum splitter on kick and hats every time.

The weights are downloaded once (with resume, since they're big) and then
everything runs offline.
"""

from __future__ import annotations

import inspect
import os
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

import numpy as np

SR = 44100
BASE_URL = "https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs"

# BS-Roformer SW's frequency bands, as its config lists them.
SW_BANDS = (2,) * 24 + (4,) * 12 + (12,) * 8 + (24,) * 8 + (48,) * 8 + (128, 129)


@dataclass(frozen=True)
class Model:
    name: str
    file: str
    size: int  # bytes, to know the download finished
    kind: str  # "roformer" or "mdxc"
    stems: tuple[str, ...]
    config: dict
    chunk: int  # samples per chunk
    overlap: int  # how many chunks cover each sample


MODELS = {
    "bs-roformer-sw": Model(
        name="bs-roformer-sw",
        file="BS-Roformer-SW.ckpt",
        size=699412152,
        kind="roformer",
        stems=("bass", "drums", "other", "vocals", "guitar", "piano"),
        config=dict(
            dim=256, depth=12, stereo=True, num_stems=6, time_transformer_depth=1, freq_transformer_depth=1,
            linear_transformer_depth=0, freqs_per_bands=SW_BANDS, dim_head=64, heads=8, attn_dropout=0.1,
            ff_dropout=0.1, flash_attn=True, dim_freqs_in=1025, stft_n_fft=2048, stft_hop_length=512,
            stft_win_length=2048, stft_normalized=False, mask_estimator_depth=2, mlp_expansion_factor=4,
            use_torch_checkpoint=False, skip_connection=False,
        ),
        chunk=512 * 800,  # stft hop x (dim_t 801 - 1)
        overlap=2,
    ),
    "drumsep": Model(
        name="drumsep",
        file="MDX23C-DrumSep-aufr33-jarredou.ckpt",
        size=437652699,
        kind="mdxc",
        stems=("kick", "snare", "toms", "hh", "ride", "crash"),
        config=dict(
            audio=dict(chunk_size=130560, dim_f=1024, dim_t=256, hop_length=512, n_fft=2048, num_channels=2,
                       sample_rate=SR),
            model=dict(act="gelu", bottleneck_factor=4, growth=128, norm="InstanceNorm", num_blocks_per_scale=2,
                       num_channels=128, num_scales=5, num_subbands=4, scale=[2, 2]),
            training=dict(instruments=["kick", "snare", "toms", "hh", "ride", "crash"], target_instrument=None),
        ),
        chunk=512 * 255,  # hop x (dim_t 256 - 1)
        overlap=4,
    ),
}


def folder() -> Path:
    """Where the weights live."""
    if os.environ.get("UTOPIA_MODELS"):
        return Path(os.environ["UTOPIA_MODELS"]).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "utopia.lab" / "models"
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "utopia.lab" / "models"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "utopia.lab" / "models"


def path(name: str) -> Path:
    return folder() / MODELS[name].file


def downloaded(name: str) -> bool:
    p = path(name)
    return p.is_file() and p.stat().st_size == MODELS[name].size


def download(name: str, progress: Callable[[int, int], None] | None = None) -> Path:
    """Fetch the weights once. An interrupted download carries on where it stopped."""
    m = MODELS[name]
    target = path(name)
    if downloaded(name):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    request = urllib.request.Request(f"{BASE_URL}/{m.file}", headers={"Range": f"bytes={have}-"} if have else {})
    with urllib.request.urlopen(request, timeout=60) as response:
        if have and response.status != 206:  # the server ignored the resume: start again
            have = 0
        with open(part, "ab" if have else "wb") as out:
            while chunk := response.read(1 << 20):
                out.write(chunk)
                have += len(chunk)
                if progress:
                    progress(have, m.size)
    if part.stat().st_size != m.size:
        raise OSError(f"{m.file} downloaded {part.stat().st_size} of {m.size} bytes; run it again to finish")
    part.rename(target)
    return target


def _namespace(d):
    return SimpleNamespace(**{k: _namespace(v) if isinstance(v, dict) else v for k, v in d.items()})


def load(name: str, device: str):
    """The network with its weights, ready to run on `device`."""
    import torch

    m = MODELS[name]
    if m.kind == "roformer":
        from .bs_roformer import BSRoformer

        accepted = inspect.signature(BSRoformer.__init__).parameters
        net = BSRoformer(**{k: v for k, v in m.config.items() if k in accepted})
    else:
        from .tfc_tdf_v3 import TFC_TDF_net

        net = TFC_TDF_net(_namespace(m.config), device=torch.device(device))
    net.load_state_dict(torch.load(path(name), map_location="cpu", weights_only=True))
    return net.to(device).eval()


def separate(net, name: str, audio: np.ndarray, device: str,
             progress: Callable[[int, int], None] | None = None) -> dict[str, np.ndarray]:
    """Split `audio` (2 channels x samples, at 44.1 kHz) into the model's stems."""
    import torch

    m = MODELS[name]
    mix = torch.tensor(np.ascontiguousarray(audio, dtype=np.float32))
    n = mix.shape[1]
    C, step = m.chunk, m.chunk // m.overlap
    with torch.no_grad():
        if m.kind == "roformer":
            # Overlapping chunks, blended with a Hamming window.
            from scipy.signal.windows import hamming

            window = torch.tensor(hamming(C), dtype=torch.float32)
            out = torch.zeros((len(m.stems), 2, n))
            weight = torch.zeros(n)
            starts = list(range(0, max(n - C, 0), step)) + [max(n - C, 0)]
            for i, s in enumerate(starts):
                part = mix[:, s:s + C]
                y = net(part.unsqueeze(0).to(device))[0].float().cpu()
                L = min(part.shape[1], y.shape[-1])
                out[..., s:s + L] += y[..., :L] * window[:L]
                weight[s:s + L] += window[:L]
                if progress:
                    progress(i + 1, len(starts))
            out /= weight.clamp(min=1e-10)
        else:
            # Evenly overlapping chunks, averaged, with silence padded at both ends.
            pad = step - (n - C) % step
            padded = torch.cat([torch.zeros(2, C - step), mix, torch.zeros(2, pad + C - step)], 1)
            chunks = padded.unfold(1, C, step).transpose(0, 1)
            out = torch.zeros((len(m.stems), *padded.shape))
            for i, chunk in enumerate(chunks):
                y = net(chunk.unsqueeze(0).to(device))[0].float().cpu()
                out[..., i * step:i * step + C] += y
                if progress:
                    progress(i + 1, len(chunks))
            out = out[..., C - step:C - step + n] / m.overlap
    return {stem: out[i].numpy() for i, stem in enumerate(m.stems)}

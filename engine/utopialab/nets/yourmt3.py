"""YourMT3+: notes of every instrument in a stem (Chang et al., 2024).

utopia.lab reads chords and pads with it. On test stems with drum and 808 bleed
it beat Basic Pitch on pads (notes right 0.49 vs 0.19) and supersaws (0.40 vs
0.20), and it writes about the right number of notes where Basic Pitch writes
four to six times too many.

It listens in 2.048 s chunks, and a note that runs past the end of a chunk is
often lost after it. So every stem is read twice, the second time with the
chunks moved half a chunk later, and the two are joined: a note cut at one
run's chunk edge sits in the middle of the other's chunk (notes right 0.60 to
0.72, lengths 0.44 to 0.49).

The model code is YourMT3's (github.com/mimbres/YourMT3, GPL-3.0), in
vendor/yourmt3. The weights are YPTF.MoE+Multi (noPS), downloaded once to the
models folder. It runs in a process of its own (python -m utopialab.nets.yourmt3)
so its 2 GB of memory is given back as soon as it's done.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np

NAME = "mc13_256_g4_all_v7_mt3f_sqr_rms_moe_wf4_n8k2_silu_rope_rp_b36_nops"
URL = f"https://huggingface.co/spaces/mimbres/YourMT3/resolve/main/amt/logs/2024/{NAME}/checkpoints/last.ckpt"
FILE = "YourMT3-YPTF-MoE-Multi.ckpt"
SIZE = 561544628
SEG = 2.048        # seconds the model hears at once
NEAR = 0.06        # two runs heard the same note if they agree on pitch and start this closely
EDGE = 0.03        # an end this close to a chunk edge was cut there
ARGS = [NAME, "-p", "2024", "-tk", "mc13_full_plus_256", "-dec", "multi-t5", "-nl", "26",
        "-enc", "perceiver-tf", "-sqr", "1", "-ff", "moe", "-wf", "4", "-nmoe", "8", "-kmoe", "2",
        "-act", "silu", "-epe", "rope", "-rp", "1", "-ac", "spec", "-hop", "300", "-atc", "1",
        "-pr", "32", "-w", "0"]
VENDOR = Path(__file__).resolve().parent.parent / "vendor" / "yourmt3"


def path() -> Path:
    from .run import folder

    return folder() / FILE


def downloaded() -> bool:
    p = path()
    return p.is_file() and p.stat().st_size == SIZE


def download() -> Path:
    """Fetch the weights (picking up where an interrupted download stopped)."""
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    part = p.with_suffix(".part")
    have = part.stat().st_size if part.exists() else 0
    request = urllib.request.Request(URL, headers={"Range": f"bytes={have}-"} if have else {})
    with urllib.request.urlopen(request, timeout=60) as response, open(part, "ab" if have else "wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
    if part.stat().st_size != SIZE:
        raise OSError(f"the download of {FILE} stopped early")
    part.rename(p)
    return p


def notes(y: np.ndarray, sr: int, timeout: float = 900) -> list:
    """harmony.Notes of mono audio `y` (drums left out). Raises RuntimeError if it fails."""
    import soundfile as sf

    from ..harmony import Note

    with tempfile.TemporaryDirectory() as tmp:
        wav, out = Path(tmp) / "stem.wav", Path(tmp) / "notes.json"
        sf.write(wav, np.asarray(y, dtype=np.float32), sr)
        done = subprocess.run([sys.executable, "-m", "utopialab.nets.yourmt3", str(wav), str(out)],
                              capture_output=True, text=True, timeout=timeout)
        if done.returncode != 0 or not out.exists():
            raise RuntimeError((done.stderr or "YourMT3+ stopped").strip().splitlines()[-1])
        found = json.loads(out.read_text())
    return [Note(s, e, p, v) for s, e, p, v in found]


# Joining the two runs -------------------------------------------------------

def _cut(t: float, shift: float) -> bool:
    """Whether time t falls on a chunk edge of the run whose chunks start `shift` late."""
    x = (t + shift) % SEG
    return min(x, SEG - x) < EDGE


def join(a: list, b: list, shift: float = SEG / 2) -> list:
    """One list from run a (chunks at 0, 2.048 ...) and run b (chunks `shift` later).

    Notes both runs heard are one note; where one run's copy ends on its own
    chunk edge, the other's end is used, else the two ends are averaged. A note
    only one run heard that starts on its own chunk edge is usually the rest of
    a held note, so it's joined onto that note. Each item is [start, end, pitch, velocity]."""
    a, b = sorted(map(list, a)), sorted(map(list, b))
    used: set[int] = set()
    out = []
    for s, e, p, v in a:
        j = next((j for j, n in enumerate(b) if j not in used and n[2] == p and abs(n[0] - s) <= NEAR), None)
        if j is None:
            out.append([s, e, p, v, 0.0])
            continue
        used.add(j)
        s2, e2, _, v2 = b[j]
        cut_a, cut_b = _cut(e, 0), _cut(e2, shift)
        end = e2 if cut_a and not cut_b else e if cut_b and not cut_a else (e + e2) / 2
        out.append([min(s, s2), end, p, max(v, v2), None])
    out += [[s, e, p, v, shift] for j, (s, e, p, v) in enumerate(b) if j not in used]
    out.sort()
    kept: list = []
    for s, e, p, v, own in out:
        if own is not None and _cut(s, own):
            before = next((n for n in reversed(kept) if n[2] == p and n[0] < s <= n[1] + NEAR), None)
            if before is not None:
                before[1] = max(before[1], e)
                continue
        kept.append([s, e, p, v])
    return _one_at_a_time(kept)


def _one_at_a_time(found: list) -> list:
    """One note per pitch at a time: overlapping copies of a pitch become one."""
    out: list = []
    for s, e, p, v in sorted(found, key=lambda n: (n[2], n[0])):
        if out and out[-1][2] == p and s < out[-1][1] - 0.02:
            out[-1][1] = max(out[-1][1], e)
            out[-1][3] = max(out[-1][3], v)
        else:
            out.append([s, e, p, v])
    return sorted(out)


# The separate process ---------------------------------------------------------

def _stand_in_for(nothing):
    def lookup(attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        return nothing
    return lookup


def _load():
    """The model, built the way YourMT3's own helper builds it, minus its training set-up."""
    import copy
    import types

    sys.path.insert(0, str(VENDOR))
    # Only used to log and score training runs; never called when reading notes.
    class Nothing:
        """Takes any arguments and does nothing."""
        def __init__(self, *args, **kwargs):
            pass

        def __call__(self, *args, **kwargs):
            return self

        def __getattr__(self, _):
            return self

    for name in ("wandb", "utils.metrics"):
        stand_in = types.ModuleType(name)
        stand_in.__getattr__ = _stand_in_for(Nothing)
        sys.modules[name] = stand_in

    import torch

    import model_helper
    from config.config import shared_cfg

    def no_trainer(args, stage):
        return None, None, {"lightning_dir": None, "last_ckpt_path": str(path())}, copy.deepcopy(shared_cfg)

    model_helper.initialize_trainer = no_trainer
    torch.set_num_threads(max(1, min(8, (__import__("os").cpu_count() or 4))))
    return model_helper.load_model_checkpoint(args=ARGS, device="cpu")


def _read(model, audio, shift: float) -> list:
    """[start, end, pitch, velocity] of every pitched note, chunks starting `shift` s late."""
    import torch
    from utils.audio import slice_padded_array
    from utils.event2note import merge_zipped_note_events_and_ties_to_notes
    from utils.note2event import mix_notes

    rate, frames = model.audio_cfg["sample_rate"], model.audio_cfg["input_frames"]
    audio = torch.nn.functional.pad(audio, (int(shift * rate), 0))
    segs = torch.from_numpy(slice_padded_array(audio.numpy(), frames, frames).astype("float32")).unsqueeze(1)
    with torch.no_grad():
        tokens, _ = model.inference_file(bsz=8, audio_segments=segs)
    starts = [frames * i / rate for i in range(segs.shape[0])]
    channels = []
    for ch in range(model.task_manager.num_decoding_channels):
        zipped, _, _ = model.task_manager.detokenize_list_batches([t[:, ch, :] for t in tokens], starts,
                                                                   return_events=True)
        channels.append(merge_zipped_note_events_and_ties_to_notes(zipped)[0])
    found = []
    for n in mix_notes(channels):
        s, e = float(n.onset) - shift, float(n.offset) - shift
        if not n.is_drum and e > 0:
            found.append([max(s, 0.0), e, int(n.pitch), 100])  # it hears notes on or off, not how hard
    return found


def _main(wav: str, out: str) -> None:
    import soundfile as sf
    import torch
    import torchaudio

    model = _load()
    y, sr = sf.read(wav, dtype="float32", always_2d=True)
    audio = torch.from_numpy(y.mean(1)).unsqueeze(0)
    audio = torchaudio.functional.resample(audio, sr, model.audio_cfg["sample_rate"])
    found = join(_read(model, audio, 0.0), _read(model, audio, SEG / 2))
    Path(out).write_text(json.dumps([[round(s, 4), round(e, 4), p, v] for s, e, p, v in found if e > s]))


if __name__ == "__main__":
    _main(sys.argv[1], sys.argv[2])

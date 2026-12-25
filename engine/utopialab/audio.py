"""Reading and writing audio files."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np


class AudioError(Exception):
    """An audio file couldn't be read or written."""


@dataclass
class Audio:
    """Samples shaped (channels, frames), as float32 between -1 and 1."""

    samples: np.ndarray
    sr: int

    @property
    def channels(self) -> int:
        return int(self.samples.shape[0])

    @property
    def duration(self) -> float:
        return self.samples.shape[1] / self.sr

    def mono(self, sr: int | None = None) -> np.ndarray:
        """Mixed down to one channel, and resampled to `sr` if given."""
        y = self.samples.mean(axis=0)
        if sr is not None and sr != self.sr:
            import librosa

            y = librosa.resample(y, orig_sr=self.sr, target_sr=sr)
        return np.ascontiguousarray(y, dtype=np.float32)


def load(path: str | Path) -> Audio:
    """Read an audio file.

    WAV, MP3, FLAC, AIFF and OGG work out of the box. Anything else is tried
    through FFmpeg, if it's installed (`brew install ffmpeg`).

    soundfile goes first because it decodes MP3s gaplessly: it reads the
    encoder's header and drops the ~25 ms of silence MP3 encoding adds at the
    start, as DAWs and music apps do. Without that, every time in the report
    (and the MIDI) would sit 25 ms late against the song in your DAW.
    """
    path = Path(path).expanduser()
    if not path.is_file():
        raise AudioError(f"Can't find the file {path}")
    problems = []
    try:
        import soundfile as sf

        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        if data.size == 0:
            raise ValueError("the file has no audio in it")
        return Audio(np.ascontiguousarray(data.T), int(sr))
    except Exception as err:  # noqa: BLE001 - fall through to the next reader
        problems.append(f"soundfile: {err}")
    try:
        import sphn

        data, sr = sphn.read(str(path))
        if data.size == 0:
            raise ValueError("the file has no audio in it")
        return Audio(np.ascontiguousarray(data, dtype=np.float32), int(sr))
    except Exception as err:  # noqa: BLE001
        problems.append(f"sphn: {err}")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        problems.append("ffmpeg: not installed (installing it adds more formats)")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "decoded.wav"
            done = subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-i", str(path), "-c:a", "pcm_f32le", str(wav)],
                capture_output=True,
                text=True,
            )
            if done.returncode == 0:
                import soundfile as sf

                data, sr = sf.read(str(wav), dtype="float32", always_2d=True)
                return Audio(np.ascontiguousarray(data.T), int(sr))
            problems.append(f"ffmpeg: {done.stderr.strip()}")
    # the plain sentence goes last: the apps show the last line
    raise AudioError(f"Couldn't read {path.name}.\n  " + "\n  ".join(problems)
                     + "\nIt isn't a song this can open, or the file is damaged. Try saving it again as a WAV.")


def save_wav(path: Path, samples: np.ndarray, sr: int) -> None:
    """Write (channels, frames) samples as a 24-bit WAV."""
    import soundfile as sf

    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.asarray(samples, dtype=np.float32).T, sr, subtype="PCM_24")


def fingerprint(path: Path) -> str:
    """A SHA-1 of the file's bytes, so saved results can be matched to the file."""
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()

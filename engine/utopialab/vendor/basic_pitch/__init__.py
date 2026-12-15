"""Basic Pitch: polyphonic note transcription, adapted from Spotify's basic-pitch 0.4.0.

Copyright 2022 Spotify AB. Licensed under the Apache License, Version 2.0; see
LICENSE and NOTICE in this folder. You may not use this file except in
compliance with the License.

Changes from the original, made for utopia.lab:
- Only the ONNX model is used (through onnxruntime), so TensorFlow isn't needed.
- Audio comes in as an array rather than a file path.
- Note decoding keeps the original algorithm (onset peaks, frame tracking and
  the "melodia trick") but leaves out pitch bends and MIDI writing.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import scipy.signal

MODEL = Path(__file__).with_name("nmp.onnx")
SR = 22050
FFT_HOP = 256
AUDIO_N_SAMPLES = SR * 2 - FFT_HOP
ANNOTATIONS_FPS = SR // FFT_HOP
ANNOT_N_FRAMES = ANNOTATIONS_FPS * 2
OVERLAP_FRAMES = 30
MIDI_OFFSET = 21
MAX_FREQ_IDX = 87

_session = None


def _model():
    global _session
    if _session is None:
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.log_severity_level = 3
        _session = ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])
    return _session


def activations(y: np.ndarray) -> dict[str, np.ndarray]:
    """The model's note, onset and contour activations for mono audio at 22050 Hz:
    one row per frame (about 86 a second), one column per piano key."""
    overlap = OVERLAP_FRAMES * FFT_HOP
    hop = AUDIO_N_SAMPLES - overlap
    audio = np.concatenate([np.zeros(overlap // 2, np.float32), np.asarray(y, np.float32)])
    session = _model()
    names = ["StatefulPartitionedCall:1", "StatefulPartitionedCall:2", "StatefulPartitionedCall:0"]
    out: dict[str, list] = {"note": [], "onset": [], "contour": []}
    for i in range(0, len(audio), hop):
        window = audio[i:i + AUDIO_N_SAMPLES]
        if len(window) < AUDIO_N_SAMPLES:
            window = np.pad(window, (0, AUDIO_N_SAMPLES - len(window)))
        result = session.run(names, {"serving_default_input_2:0": window[None, :, None]})
        for name, value in zip(("note", "onset", "contour"), result):
            out[name].append(value)
    frames = int(np.floor(len(y) * (ANNOTATIONS_FPS / SR)))
    trim = OVERLAP_FRAMES // 2
    unwrapped = {}
    for name, parts in out.items():
        stacked = np.concatenate(parts)[:, trim:-trim, :]
        unwrapped[name] = stacked.reshape(-1, stacked.shape[2])[:frames]
    return unwrapped


def frame_times(n_frames: int) -> np.ndarray:
    """Seconds for each activation frame (the original's alignment, magic number included)."""
    times = np.arange(n_frames) * FFT_HOP / SR
    window_numbers = np.floor(np.arange(n_frames) / ANNOT_N_FRAMES)
    window_offset = (FFT_HOP / SR) * (ANNOT_N_FRAMES - AUDIO_N_SAMPLES / FFT_HOP) + 0.0018
    return times - window_offset * window_numbers


def notes(
    y: np.ndarray,
    *,
    onset_threshold: float = 0.5,
    frame_threshold: float = 0.3,
    minimum_note_ms: float = 127.7,
    min_hz: float | None = None,
    max_hz: float | None = None,
    melodia_trick: bool = True,
) -> list[tuple[float, float, int, float]]:
    """Transcribe mono audio at 22050 Hz: [(start s, end s, MIDI pitch, amplitude 0-1)]."""
    act = activations(y)
    min_len = int(np.round(minimum_note_ms / 1000 * (SR / FFT_HOP)))
    events = _decode(act["note"], act["onset"], onset_threshold, frame_threshold, min_len,
                     max_hz, min_hz, melodia_trick)
    times = frame_times(act["note"].shape[0])
    return sorted((float(times[a]), float(times[min(b, len(times) - 1)]), int(p), float(amp))
                  for a, b, p, amp in events)


def _inferred_onsets(onsets: np.ndarray, frames: np.ndarray, n_diff: int = 2) -> np.ndarray:
    diffs = []
    for n in range(1, n_diff + 1):
        padded = np.concatenate([np.zeros((n, frames.shape[1])), frames])
        diffs.append(padded[n:, :] - padded[:-n, :])
    frame_diff = np.min(diffs, axis=0)
    frame_diff[frame_diff < 0] = 0
    frame_diff[:n_diff, :] = 0
    if np.max(frame_diff) > 0:
        frame_diff = np.max(onsets) * frame_diff / np.max(frame_diff)
    return np.max([onsets, frame_diff], axis=0)


def _hz_to_index(hz: float) -> int:
    return int(np.round(12 * np.log2(hz / 440.0) + 69 - MIDI_OFFSET))


def _decode(frames, onsets, onset_thresh, frame_thresh, min_note_len, max_freq, min_freq,
            melodia_trick, energy_tol: int = 11):
    """The original output_to_notes_polyphonic: [(start frame, end frame, pitch, amplitude)]."""
    frames, onsets = frames.copy(), onsets.copy()
    n_frames = frames.shape[0]
    if max_freq is not None:
        onsets[:, _hz_to_index(max_freq):] = 0
        frames[:, _hz_to_index(max_freq):] = 0
    if min_freq is not None:
        onsets[:, :_hz_to_index(min_freq)] = 0
        frames[:, :_hz_to_index(min_freq)] = 0
    onsets = _inferred_onsets(onsets, frames)

    peak_thresh = np.zeros(onsets.shape)
    peaks = scipy.signal.argrelmax(onsets, axis=0)
    peak_thresh[peaks] = onsets[peaks]
    onset_idx = np.where(peak_thresh >= onset_thresh)
    remaining = frames.copy()
    events = []
    for start, freq in zip(onset_idx[0][::-1], onset_idx[1][::-1]):  # backwards in time
        if start >= n_frames - 1:
            continue
        i, k = start + 1, 0
        while i < n_frames - 1 and k < energy_tol:
            k = k + 1 if remaining[i, freq] < frame_thresh else 0
            i += 1
        i -= k
        if i - start <= min_note_len:
            continue
        remaining[start:i, max(0, freq - 1):min(MAX_FREQ_IDX, freq + 1) + 1] = 0
        events.append((start, i, freq + MIDI_OFFSET, float(np.mean(frames[start:i, freq]))))

    if melodia_trick:
        while np.max(remaining) > frame_thresh:
            mid, freq = np.unravel_index(np.argmax(remaining), remaining.shape)
            remaining[mid, freq] = 0
            lo, hi = max(0, freq - 1), min(MAX_FREQ_IDX, freq + 1) + 1
            i, k = mid + 1, 0
            while i < n_frames - 1 and k < energy_tol:
                k = k + 1 if remaining[i, freq] < frame_thresh else 0
                remaining[i, lo:hi] = 0
                i += 1
            end = i - 1 - k
            i, k = mid - 1, 0
            while i > 0 and k < energy_tol:
                k = k + 1 if remaining[i, freq] < frame_thresh else 0
                remaining[i, lo:hi] = 0
                i -= 1
            start = i + 1 + k
            if end - start <= min_note_len:
                continue
            events.append((start, end, freq + MIDI_OFFSET, float(np.mean(frames[start:end, freq]))))
    return events

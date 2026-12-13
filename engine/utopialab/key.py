"""Key detection.

utopia.lab builds a pitch-class profile (how much of each of the 12 notes is in
the music) from the melodic stems, then compares it with the Krumhansl-Kessler
profiles for all 24 major and minor keys. When the two best answers are relative
keys, which share the same notes (F minor and A♭ major, say), the 808 line breaks
the tie, because the bass keeps coming back to the home note.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import librosa
import numpy as np

from . import music

SR = 22050

# Krumhansl & Kessler (1982): how well each note fits a key, from listening tests.
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

LEAN = 0.05  # how close two relative keys' scores must be for a genre's lean to pick between them


@dataclass
class Key:
    pc: int  # pitch class of the home note, 0 = C
    mode: str  # "major" or "minor"
    confidence: float  # 0 to 1
    tuning_cents: float  # how far the track sits from A = 440 Hz tuning
    ranking: list = field(default_factory=list)  # [(key name, score)], best first
    leaned_from: str | None = None  # the key it read before a genre's lean settled a near-tie

    @property
    def name(self) -> str:
        return music.key_name(self.pc, self.mode)

    @property
    def flats(self) -> bool:
        return music.uses_flats(self.pc, self.mode)

    @property
    def camelot(self) -> str:
        return music.camelot(self.pc, self.mode)

    @property
    def relative(self) -> str:
        return music.key_name(*music.relative_key(self.pc, self.mode))

    @property
    def strength(self) -> str:
        if self.confidence >= 0.6:
            return "strong"
        return "fair" if self.confidence >= 0.3 else "weak"


def detect(y: np.ndarray, *, bass_weights: np.ndarray | None = None, lean: str | None = None) -> Key:
    """Find the key of mono audio at SR.

    `bass_weights` (seconds the bass spends on each pitch class) settles ties
    between relative major and minor. `lean` ("minor" or "major", from the
    genre) settles the ones that are closer still, unless the bass disagrees.
    """
    y = np.asarray(y, dtype=np.float32)
    if not np.any(y):
        return Key(0, "major", 0.0, 0.0)
    tuning = float(librosa.estimate_tuning(y=y, sr=SR))
    chroma = librosa.feature.chroma_cqt(
        y=y, sr=SR, hop_length=2048, norm=None, tuning=tuning,
        fmin=librosa.note_to_hz("C1"), n_octaves=7,
    )
    energy = chroma.sum(axis=0)
    keep = energy > energy.max() * 1e-3
    # Every moment counts, louder moments a bit more.
    profile = (chroma[:, keep] / energy[keep]) @ np.sqrt(energy[keep])

    scores = []
    for mode, template in (("major", MAJOR), ("minor", MINOR)):
        for pc in range(12):
            scores.append((float(np.corrcoef(profile, np.roll(template, pc))[0, 1]), pc, mode))
    scores.sort(key=lambda s: s[0], reverse=True)
    best, second = scores[0], scores[1]
    relatives = (second[1], second[2]) == music.relative_key(best[1], best[2])
    bass = bass_weights is not None and bass_weights.sum() > 0
    if relatives and best[0] - second[0] < 0.1 and bass and bass_weights[second[1]] > 1.25 * bass_weights[best[1]]:
        best, second = second, best
    leaned_from = None
    if (lean and relatives and best[2] != lean and abs(best[0] - second[0]) < LEAN
            and not (bass and bass_weights[best[1]] > 1.25 * bass_weights[second[1]])):
        leaned_from = music.key_name(best[1], best[2])
        best, second = second, best
    margin = abs(best[0] - second[0])
    confidence = 0.5 * min(1.0, margin / 0.1) + 0.5 * float(np.clip((best[0] - 0.5) / 0.4, 0, 1))
    ranking = [(music.key_name(pc, mode), round(r, 3)) for r, pc, mode in scores[:5]]
    return Key(best[1], best[2], round(confidence, 2), round(tuning * 100, 1), ranking, leaned_from)

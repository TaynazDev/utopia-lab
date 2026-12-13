"""Small music-theory helpers: note names, keys and the Camelot wheel."""

from __future__ import annotations

SHARP_NAMES = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
FLAT_NAMES = ["C", "D♭", "D", "E♭", "E", "F", "G♭", "G", "A♭", "A", "B♭", "B"]

# How each key's home note is usually spelled.
MAJOR_TONICS = ["C", "D♭", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"]
MINOR_TONICS = ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "G♯", "A", "B♭", "B"]

# Keys whose signatures use flats. Every other key is spelled with sharps.
_FLAT_MAJORS = {1, 3, 5, 8, 10}  # D♭ E♭ F A♭ B♭
_FLAT_MINORS = {0, 2, 3, 5, 7, 10}  # C D E♭ F G B♭

SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
}

PITCH_CLASSES = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6,
    "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}


def uses_flats(pc: int, mode: str) -> bool:
    return pc % 12 in (_FLAT_MINORS if mode == "minor" else _FLAT_MAJORS)


def note_name(midi: int, flats: bool = False) -> str:
    """A MIDI note number as a name like F1, counting middle C (MIDI 60) as C4."""
    names = FLAT_NAMES if flats else SHARP_NAMES
    return f"{names[midi % 12]}{midi // 12 - 1}"


def hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69) / 12)


def key_name(pc: int, mode: str) -> str:
    tonics = MINOR_TONICS if mode == "minor" else MAJOR_TONICS
    return f"{tonics[pc % 12]} {mode}"


def relative_key(pc: int, mode: str) -> tuple[int, str]:
    """The key with the same notes and a different home note (F minor <-> A♭ major)."""
    if mode == "minor":
        return (pc + 3) % 12, "major"
    return (pc + 9) % 12, "minor"


def in_key(midi: int, pc: int, mode: str) -> bool:
    return (midi - pc) % 12 in SCALES[mode]


def camelot(pc: int, mode: str) -> str:
    """The key's spot on the Camelot wheel DJs use, e.g. F minor is 4A."""
    if mode == "minor":
        fifths = (7 * (pc - 9)) % 12  # fifths away from A minor, which is 8A
        return f"{(7 + fifths) % 12 + 1}A"
    fifths = (7 * pc) % 12  # fifths away from C major, which is 8B
    return f"{(7 + fifths) % 12 + 1}B"


_QUARTERS = {0: "", 1: "¼", 2: "½", 3: "¾"}


def beats_text(beats: float) -> str:
    """A length in beats, to the nearest sixteenth note: '¼ beat', '1½ beats'."""
    quarters = max(1, round(beats * 4))
    whole, part = divmod(quarters, 4)
    number = (str(whole) if whole else "") + _QUARTERS[part]
    return f"{number} beat" if quarters <= 4 else f"{number} beats"


def clock(seconds: float) -> str:
    """Seconds as m:ss."""
    seconds = max(0, int(round(seconds)))
    return f"{seconds // 60}:{seconds % 60:02d}"

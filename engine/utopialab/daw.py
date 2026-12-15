"""Where things go when an analyzed track is rebuilt in a DAW.

Shared by the REAPER project and the FL Studio folder. The song's bar 1 lands
on a bar line: if it isn't at 0 s in the file (or a part starts earlier), the
project gets whole bars of lead-in so nothing starts before the project does.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Layout:
    bpm: float
    beats_per_bar: int
    origin: float  # song time of the song's bar 1, in seconds
    lead: int  # whole bars of lead-in before the song's bar 1
    midi_bar: int  # the song bar that the MIDI files' first bar matches

    @property
    def beat(self) -> float:
        return 60.0 / self.bpm

    @property
    def bar(self) -> float:
        return self.beat * self.beats_per_bar

    @property
    def shift(self) -> float:
        """Seconds added to song time to get project time."""
        return self.lead * self.bar - self.origin

    @property
    def midi_start(self) -> float:
        """Song time of the MIDI files' first tick."""
        return self.origin + (self.midi_bar - 1) * self.bar

    def at(self, song_time: float) -> float:
        """Project time of a moment in the song."""
        return max(0.0, song_time + self.shift)

    def bar_at(self, song_bar: float) -> float:
        """Project time of the start of a song bar."""
        return self.at(self.origin + (song_bar - 1) * self.bar)


def layout(data: dict) -> Layout:
    tempo = data["tempo"]
    bpm = float(tempo["bpm"])
    beats_per_bar = int(tempo.get("beats_per_bar") or 4)
    origin = float(tempo.get("bar_one") or 0.0)
    midi_bar = (data.get("bass") or {}).get("midi_starts_at_bar")
    midi_bar = 1 if midi_bar is None else int(midi_bar)  # 0 or less when there's a pickup
    bar = 60.0 / bpm * beats_per_bar
    earliest = min(0.0, origin + (midi_bar - 1) * bar)
    lead = max(0, math.ceil((origin - earliest) / bar - 1e-6))
    return Layout(bpm, beats_per_bar, origin, lead, midi_bar)

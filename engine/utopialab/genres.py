"""Genres: tell utopia.lab what kind of track it is, and it reads it with that in mind.

Pick a genre, a sub-genre and any styles, for example Hip-hop/Rap › Drill,
distorted. That changes a few things, a little:

- Tempo: a beat can be counted at half or double speed (70 or 140 BPM). The
  sub-genre's usual range settles which one to show.
- Key: some styles are nearly always in a minor key. When a minor key and its
  relative major (the same notes, a different home note) are almost tied, the
  minor key wins.
- Drums: distortion bleeds into the drum stem, so for distorted tracks the
  drum pattern is marked as one to check by ear.
- The recipe: tips for making that sound, and your own tutorials that match it.

Anything not in the lists can still be typed in. It's saved with the track but
changes nothing.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Sub:
    tempo: tuple[int, int]  # the usual range, counted the way producers count it
    minor: bool  # nearly always in a minor key
    tips: tuple[str, ...]


GENRES: dict[str, dict[str, Sub]] = {
    "Hip-hop/Rap": {
        "Trap": Sub((130, 170), True, (
            "Trap is counted in double time, usually 130–170 BPM, with the snare or clap on beat 3 of every bar.",
            "The hi-hats drive it: steady 8ths or 16ths, with triplet and 32nd-note rolls into the snare "
            "or the next bar.",
            "Long 808s carry the bass line, often gliding between notes. The kick lands with the 808 or just before it.",
            "Melodies are short minor-key loops, 2 or 4 bars long, on bells, plucks, pianos, flutes or choirs.",
        )),
        "Drill": Sub((135, 150), True, (
            "Drill sits around 140 BPM (UK drill is usually 138–146) with a half-time feel: the main snare "
            "lands on beat 3.",
            "Extra snares land off the beat and change from bar to bar.",
            "The hi-hats swing or move in triplets, with rolls and gaps rather than a steady line.",
            "Sliding 808s are the signature: the notes glide up and down into each other, so set the 808 to "
            "mono with glide on.",
            "Melodies are dark and sparse: piano, strings, choirs or bells in a minor key.",
        )),
        "Rage": Sub((140, 170), False, (
            "Rage beats are fast, about 140–170 BPM, built around a huge, buzzing synth lead (stacked, "
            "detuned supersaws) with lots of reverb.",
            "The 808s are loud and distorted, and the drums stay simple and hard so the lead has room.",
        )),
        "Phonk": Sub((120, 160), True, (
            "Phonk comes from 90s Memphis rap: dark loops, chopped and pitched vocal samples, and heavy, "
            "distorted 808s.",
            "Drift phonk is built on a fast cowbell melody over distorted 808s, with a gritty, loud mix.",
        )),
        "Boom bap": Sub((80, 100), False, (
            "Boom bap is slower, about 80–100 BPM, with a hard kick and the snare on beats 2 and 4.",
            "The drums swing (an MPC-style shuffle of about 55–65%) so they feel laid back.",
            "The music is usually a chopped sample (soul, jazz or funk) or a short loop, with dusty, "
            "saturated drums.",
        )),
        "Lo-fi": Sub((60, 95), False, (
            "Lo-fi hip-hop sits around 70–90 BPM with lazy, swung drums.",
            "Jazzy chords (7ths and 9ths) on keys or guitar, softened with a low-pass filter.",
            "Add texture: vinyl crackle, tape wobble and saturation.",
        )),
        "Jersey club": Sub((130, 150), False, (
            "Jersey club is fast, about 130–145 BPM, with bouncy kick patterns that bunch up in quick bursts.",
            "Chopped vocal samples and the bed-squeak sound are its signatures.",
        )),
    },
    "Electronic": {
        "House": Sub((115, 130), False, (
            "Four-on-the-floor: a kick on every beat, claps on beats 2 and 4 and open hats on the off-beats.",
            "The bass and chords are often sidechained to the kick, so they duck and pump.",
        )),
        "Techno": Sub((120, 150), False, (
            "A four-on-the-floor kick, driving percussion and hypnotic loops that change slowly.",
        )),
        "Dubstep": Sub((135, 150), True, (
            "Dubstep is about 140 BPM with a half-time feel: kick on beat 1, snare on beat 3.",
            "Wobble and growl basses come from an LFO moving a filter or wavetable in time with the beat, "
            "over a clean sub.",
        )),
        "Drum & bass": Sub((160, 185), False, (
            "Drum & bass runs at about 170–176 BPM, with fast breakbeats (snare on beats 2 and 4), often "
            "chopped from classic breaks.",
            "The bass is a deep sub or a Reese bass (detuned saws).",
        )),
        "UK garage": Sub((125, 140), False, (
            "UK garage is about 130–135 BPM with 2-step drums: the kick skips beats instead of hitting all "
            "four, and the hats swing.",
            "Chopped, pitched vocal samples and warm organ or chord stabs.",
        )),
    },
}


@dataclass(frozen=True)
class Style:
    minor: bool
    tips: tuple[str, ...]
    caution: str | None = None  # how the style can trip up the analysis


STYLES: dict[str, Style] = {
    "distorted": Style(False, (
        "Distort in stages: a little saturation on most sounds, then heavier distortion or clipping on the "
        "808 and the lead.",
        "Keep the low end solid: put a clean, mono sub under the distorted 808, or distort a copy and blend it in.",
        "Distortion makes sounds louder and harsher: turn each one down after distorting it, and tame the "
        "highs with an EQ.",
    ), caution="Distortion bleeds into the drum stem: distorted notes start with clicks that read as drum "
               "hits, and they can hide real snares. Check the drum pattern by ear."),
    "dark": Style(True, (
        "Use a minor key (Phrygian, with its flat 2nd, sounds darker still), low melodies and eerie sounds: "
        "choirs, strings, bells, detuned pianos.",
        "Leave space: fewer notes, more reverb.",
    )),
    "melodic": Style(False, (
        "Write one catchy main melody, then answer it with a counter-melody on a second sound.",
        "Use richer chords (add 7ths and 9ths) and keep the 808 on the chord roots.",
    )),
    "bouncy": Style(False, (
        "Swing the hats a little and push some kicks off the beat so it bounces.",
        "Short, plucky sounds and a busier 808 rhythm.",
    )),
    "atmospheric": Style(False, (
        "Long reverbs and delays, with wide pads and textures under the melody.",
        "Slowly open and close filters over each section so it keeps moving.",
    )),
    "lo-fi": Style(False, (
        "Low-pass the melody, add vinyl crackle and tape wobble, and saturate the drums.",
    )),
    "hard": Style(False, (
        "Loud, punchy drums and 808 with simple melodies. Clip the drums and the 808 for impact.",
    )),
}

# Other ways of writing the names, after _plain(): lower case, letters and digits only.
ALIASES = {
    "hiphop": "Hip-hop/Rap", "rap": "Hip-hop/Rap", "hiphoprap": "Hip-hop/Rap", "raphiphop": "Hip-hop/Rap",
    "edm": "Electronic", "dance": "Electronic", "electronica": "Electronic",
    "ukdrill": "Drill", "nydrill": "Drill", "brooklyndrill": "Drill",
    "driftphonk": "Phonk", "boombap": "Boom bap", "lofi": "Lo-fi", "lofihiphop": "Lo-fi",
    "jersey": "Jersey club", "dnb": "Drum & bass", "drumandbass": "Drum & bass", "jungle": "Drum & bass",
    "ukg": "UK garage", "garage": "UK garage", "2step": "UK garage",
    "distortion": "distorted", "ambient": "atmospheric", "aggressive": "hard",
}


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _lookup(text: str, names) -> str | None:
    wanted = _plain(text)
    wanted = _plain(ALIASES.get(wanted, wanted))
    return next((name for name in names if _plain(name) == wanted), None)


@dataclass
class Choice:
    genre: str | None = None
    sub: str | None = None
    styles: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.genre or self.sub or self.styles)

    @property
    def known(self) -> Sub | None:
        return GENRES.get(self.genre or "", {}).get(self.sub or "")

    @property
    def tempo(self) -> tuple[int, int] | None:
        return self.known.tempo if self.known else None

    @property
    def minor_because(self) -> str | None:
        """What makes it nearly always minor (the sub-genre or a style), if anything does."""
        if self.known and self.known.minor:
            return self.sub
        return next((f"a {s} style" for s in self.styles if s in STYLES and STYLES[s].minor), None)

    def label(self) -> str:
        head = " › ".join(x for x in (self.genre, self.sub) if x)
        return " · ".join(x for x in (head, ", ".join(self.styles)) if x) or "none"

    def tips(self) -> list[str]:
        out = list(self.known.tips) if self.known else []
        for s in self.styles:
            out += list(STYLES[s].tips) if s in STYLES else []
        return out

    def cautions(self) -> list[str]:
        return [STYLES[s].caution for s in self.styles if s in STYLES and STYLES[s].caution]

    def words(self) -> list[str]:
        """The names a tutorial can match: the sub-genre and the styles."""
        return [w for w in (self.sub, *self.styles) if w]

    def to_json(self) -> dict:
        return {"genre": self.genre, "sub": self.sub, "styles": list(self.styles)}

    @classmethod
    def from_json(cls, data: dict | None) -> Choice | None:
        if not isinstance(data, dict):
            return None
        return cls(data.get("genre"), data.get("sub"), list(data.get("styles") or []))


def parse(genre: str | None = None, sub: str | None = None, styles: str | list[str] | None = None) -> Choice:
    """A choice from typed names. Known names are matched loosely ("hiphop",
    "uk drill", "dnb"); anything else is kept as typed. "none" clears it."""
    if genre and _plain(genre) == "none":
        return Choice()
    found_genre = _lookup(genre, GENRES) if genre else None
    found_sub = None
    if sub:
        homes = [found_genre] if found_genre else list(GENRES)
        for home in homes:
            found_sub = _lookup(sub, GENRES[home])
            if found_sub:
                found_genre = home
                break
    if isinstance(styles, str):
        styles = [s for s in re.split(r"[,+/]", styles) if s.strip()]
    picked = []
    for s in styles or []:
        name = _lookup(s, STYLES) or s.strip().lower()
        if name not in picked:
            picked.append(name)
    return Choice(found_genre or (genre.strip() if genre else None),
                  found_sub or (sub.strip() if sub else None), picked)


def ask(read=input, write=None) -> Choice:
    """Ask for the genre, sub-genre and style in the terminal. Enter skips.

    The questions go to stderr, so `--json` output stays clean."""
    if write is None:
        def write(text: str, end: str = "\n") -> None:
            print(text, end=end, file=sys.stderr, flush=True)

    def answer() -> str:
        write("> ", end="")
        try:
            return read().strip()
        except EOFError:
            return ""

    def pick(text: str, names: list[str]) -> str | None:
        if text.isdigit() and 1 <= int(text) <= len(names):
            return names[int(text) - 1]
        return text or None

    write("\nWhat kind of track is it? It helps read the tempo and key, and shapes the recipe. "
          "Press Enter to skip.\n\nGenre:")
    genres = list(GENRES)
    for i, name in enumerate(genres, 1):
        write(f"  {i}  {name}")
    write("  or type another")
    genre = pick(answer(), genres)
    sub = None
    if genre and _lookup(genre, GENRES):
        names = list(GENRES[_lookup(genre, GENRES)])
        write("\nSub-genre:")
        for i, name in enumerate(names, 1):
            lo, hi = GENRES[_lookup(genre, GENRES)][name].tempo
            write(f"  {i}  {name:13} {lo}–{hi} BPM")
        write("  or type another")
        sub = pick(answer(), names)
    elif genre:
        write("\nSub-genre (type it, or Enter to skip):")
        sub = answer() or None
    names = list(STYLES)
    write("\nStyle (any number, like 1,2):")
    write("  " + "   ".join(f"{i} {name}" for i, name in enumerate(names, 1)))
    styles = [pick(part.strip(), names) for part in re.split(r"[,\s]+", answer()) if part.strip()]
    choice = parse(genre, sub, [s for s in styles if s])
    write(f"\nGenre: {choice.label()}\n")
    return choice


def listing() -> str:
    """Every genre, sub-genre and style, for `utopia genres`."""
    out = []
    for genre, subs in GENRES.items():
        out.append(genre)
        for name, sub in subs.items():
            lo, hi = sub.tempo
            out.append(f"  {name:13} {lo}–{hi} BPM" + ("   usually minor" if sub.minor else ""))
        out.append("")
    out.append("Styles: " + ", ".join(STYLES))
    out += ["", "Use them with:  utopia analyze TRACK --genre hiphop --sub-genre drill --style distorted,dark",
            "Anything else can be typed in too: it's saved with the track, but only these change the analysis."]
    return "\n".join(out)

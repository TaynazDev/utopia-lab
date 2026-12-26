"""The whole analysis, from an audio file to a report."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
from scipy import signal

from . import (bass, drumparts, drums, genres, harmony, lead, piano, key as keys, midi, mix, recipe, report, sound,
               stems as stem_split, tempo)
from .audio import fingerprint, load

RESULTS = Path.home() / "Music" / "utopia.lab"
# Saved stems are reused only if they were made the same way. Version 2: MP3s
# are decoded gaplessly, so older stems of MP3s sit 25 ms late. Version 3: the
# drum stem is split into kit pieces too. Version 4: with Demucs, the synths
# (other), guitar and piano come from BS-Roformer SW (stems.with_cleaner_synths).
STEMS_VERSION = 4
# Read each drum's hits from its own piece of the drum stem (drumparts.read).
# On clean beats with known hits it's far better for hats and snares. On ETHANOL
# a piece's track can hold a steady hum or another sound's wash; drumparts only
# counts a hit that jumps out of the sound before it, which took ETHANOL from
# ~900 made-up snares, toms and cymbals to ~50 while keeping every kick and hat.
HITS_FROM_PIECES = True
# Read chords and pads with YourMT3+ (nets/yourmt3.py) rather than Basic Pitch.
# UTOPIA_YOURMT3=off turns it off (Basic Pitch alone, the way it was before).
USE_YOURMT3 = os.environ.get("UTOPIA_YOURMT3", "on").lower() not in ("off", "0", "no")


def results_folder(track: Path) -> Path:
    """Where a track's results go by default: ~/Music/utopia.lab/<track name>."""
    name = "".join(c if c.isalnum() or c in " -_." else "_" for c in track.stem).strip()
    return RESULTS / (name or "track")


def analyze(
    track: str | Path,
    out: str | Path | None = None,
    *,
    use_stems: bool = True,
    fresh: bool = False,
    model: str = stem_split.DEFAULT_MODEL,
    device: str = "auto",
    passes: int = stem_split.PASSES,
    genre: genres.Choice | None = None,
    say=print,
) -> tuple[dict, str, Path]:
    """Analyse `track` and write the results. Returns (report, text, folder).

    `genre` (see genres.py) tunes the tempo and key readings a little and adds
    style tips to the recipe."""
    track = Path(track).expanduser().resolve()
    folder = Path(out).expanduser() if out else results_folder(track)
    say(f"reading {track.name}")
    audio = load(track)
    sha = fingerprint(track)
    folder.mkdir(parents=True, exist_ok=True)

    parts = None
    stems_info = None
    reused = False
    if use_stems:
        if stem_split.is_net(model):
            passes = 1  # our models split once; Demucs averages several nudged passes
        parts = None if fresh else _saved_stems(folder, sha, model, passes)
        reused = parts is not None
        if parts is not None:
            say("splitting stems: using the ones saved last time")
            gain_db = 0.0
        else:
            model = _ready(model, say)
            if not stem_split.is_net(model):
                times = f", {passes} passes" if passes > 1 else ""
                if stem_split._downloaded(model):
                    say(f"splitting stems with Demucs ({model}{times})")
                else:
                    say(f"splitting stems with Demucs ({model}{times}). Downloading the model first "
                        "(about 80 MB, once).")
            else:
                say(f"splitting stems with {model}")
            started = time.time()
            parts = stem_split.separate(audio, model=model, device=device, passes=passes)
            if not stem_split.is_net(model) and _ready(stem_split.SYNTH_MODEL, say) == stem_split.SYNTH_MODEL:
                say(f"splitting the synths out cleanly with {stem_split.SYNTH_MODEL}")
                parts = stem_split.with_cleaner_synths(parts, audio, device)
            gain_db = stem_split.save(parts, folder / "stems")
            say(f"stems done in {time.time() - started:.0f} s")
        stems_info = {
            "model": model,
            "passes": passes,
            "version": STEMS_VERSION,
            "files": {name: f"stems/{name}.wav" for name in parts},
            "share": {name: round(v, 3) for name, v in stem_split.energy_share(parts).items()},
            "gain_db": round(gain_db, 2),
        }
        if not stem_split.is_net(model) and "other" in parts and _synths_model(folder, reused, parts):
            stems_info["synths_model"] = stem_split.SYNTH_MODEL

    whole = audio.mono(tempo.SR)
    if parts is not None:
        rhythm = parts["drums"].mono(tempo.SR)
        if _rms(rhythm) < 0.05 * _rms(whole):  # hardly any drums: read the beat from everything
            rhythm = whole
        harmonic = stem_split.music(parts, tempo.SR)
        low_end = parts["bass"].mono(bass.SR)
        melodic = harmonic + parts["bass"].mono(keys.SR)
        drum_signal = parts["drums"].mono(drums.SR)
    else:
        import librosa

        harmonic, rhythm = librosa.effects.hpss(whole)
        # Without a bass stem, listen only below 150 Hz, where 808s live.
        lowpass = signal.butter(4, 150, btype="lowpass", fs=tempo.SR, output="sos")
        low_end = librosa.resample(signal.sosfilt(lowpass, whole).astype(np.float32),
                                   orig_sr=tempo.SR, target_sr=bass.SR)
        melodic = harmonic
        drum_signal = rhythm

    # A stem holding only leakage from the others has no part of its own to read.
    playing = stem_split.present(parts) if parts is not None else set(stem_split.NAMES)
    say("tracing the 808 line")
    if "bass" not in playing:
        notes = []
    elif parts is not None:
        notes = bass.trace(low_end, bass.SR)
    else:
        notes = bass.trace(low_end, bass.SR, fmax=200.0)
    say("reading the tempo and bars")
    grid = tempo.estimate(rhythm, bass_notes=[(n.start, n.length) for n in notes], harmony=harmonic,
                          prefer=genre.tempo if genre else None)
    say("finding the key")
    key = keys.detect(melodic, bass_weights=bass.pitch_class_weights(notes),
                      lean="minor" if genre and genre.minor_because else None)
    say("finding the drum hits")
    pieces = _drum_pieces(parts, folder, device, fresh=not reused, say=say) \
        if parts is not None and "drums" in playing else {}
    if pieces:
        stems_info["drum_pieces"] = {"model": "drumsep",
                                     "files": {name: f"stems/drums/{name}.wav" for name in pieces}}
    if pieces and HITS_FROM_PIECES:
        pieces, hits = drumparts.read(pieces)
    else:
        hits = drums.find(drum_signal, drums.SR, mixed=parts is None) if "drums" in playing else []
    placed = drums.placed(hits, grid)
    # Each part's notes come from its own stem only: the synths from the synth
    # stem ("other"), guitar from the guitar stem, and so on.
    say("reading the synth notes")
    synth_signal = parts["other"].mono(tempo.SR) if parts is not None else harmonic
    if "other" in playing or any(n in playing for n in stem_split.EXTRA):
        _have_yourmt3(say)
    tune, played, heard = _stem_notes(synth_signal, notes, say) if "other" in playing else ([], [], [])
    others = {}  # file name: notes, for the parts that have stems of their own
    if parts is not None:
        for name in stem_split.EXTRA:
            if name in parts and name in playing:
                say(f"reading the {name} notes")
                if name == "piano" and piano.available():
                    others["piano.mid"] = piano.notes(parts["piano"].mono(tempo.SR), tempo.SR)
                else:
                    line, every, _ = _stem_notes(parts[name].mono(tempo.SR), notes, say)
                    others[f"{name}.mid"] = every
        if "vocals" in playing:
            _have_rmvpe(say)
            say("reading the vocal melody")
            others["vocals.mid"] = lead.voice(parts["vocals"].mono(tempo.SR), tempo.SR)
    # Chords are read from every pitched part's notes together, with the 808 as the root.
    # From everything Basic Pitch heard in the synth stem, not keys.mid's tidied list:
    # a chord's root and fifth sit on the 808's overtones, and the tidy-up drops those.
    chord_list = harmony.chords(heard + [n for f, ns in others.items() if f != "vocals.mid" for n in ns],
                                notes, grid, audio.duration)
    say("measuring the mix and the sounds")
    mix_info = mix.measure(audio.samples, audio.sr)
    sound_info = {}
    if parts is not None:
        sound_info["808"] = sound.eight08(parts["bass"].samples, parts["bass"].sr, notes)
        music_part = parts["other"].samples + sum(parts[n].samples for n in stem_split.EXTRA if n in parts)
        sound_info["synths"] = sound.synths(music_part, parts["other"].sr, played)
    arrangement = recipe.sections(parts, grid, audio.duration) if parts is not None else []

    # Every MIDI file starts on the same bar, so they line up when dropped in together.
    tracks = {
        "808.mid": [("808", midi.SYNTH_BASS, midi.bass_events(notes))],
        "drums.mid": [("drums", None, drums.midi_events(hits))],
        "chords.mid": [("chords", midi.PAD, harmony.chord_events(chord_list))],
        "melody.mid": [("melody", midi.LEAD, [(n.start, n.end, n.pitch, n.velocity) for n in tune])],
        "keys.mid": [("synth notes", 0, [(n.start, n.end, n.pitch, n.velocity) for n in played])],
        **{file: [(file[:-4], PROGRAMS[file], [(n.start, n.end, n.pitch, n.velocity) for n in ns])]
           for file, ns in others.items()},
    }
    starts = [e[0] for parts_ in tracks.values() for _, _, events in parts_ for e in events]
    earliest = min(starts) if starts else None
    midi_files, midi_bar = [], None
    for name, content in tracks.items():
        if content[0][2]:
            first = midi.write(folder / name, grid, content, earliest, snap=grid.fit >= midi.SNAP_FIT)
            midi_bar = first if midi_bar is None else midi_bar
            midi_files.append(name)
        elif (folder / name).exists():
            (folder / name).unlink()  # left from an earlier run

    tips = bass.how_to_play(notes, grid.period, key)
    if parts is None and notes:
        tips.insert(0, "Stems were skipped, so this line is rough: kick drums can show up as "
                       "extra notes. Run it again without --no-stems for a clean line.")
    flats = key.flats
    by_bar = harmony.by_bar(chord_list, grid, int(np.ceil(float(grid.beats(audio.duration)) / 4)))
    loop = harmony.loop_length(by_bar)
    with_chords = [(bar, cs) for bar, cs in by_bar if cs]
    shown = with_chords[: loop or 4]
    extra = {
        "drums": {
            "midi": "drums.mid" if hits else None,
            "rough": parts is None,  # without a drum stem, other instruments' attacks count as hits
            "check": genre.cautions() if genre else [],  # what the style can trip up
            "counts": drums.counts(hits),
            "swing": drums.swing(placed),
            "rolls": drums.rolls(placed),
            "patterns": [{"rows": rows, "bars": used} for rows, used in drums.main_patterns(placed)],
            "hits": placed,
        },
        "chords": {
            "midi": "chords.mid" if chord_list else None,
            "chords": [{"start": round(c.start, 3), "end": round(c.end, 3), "where": grid.where(c.start),
                        "name": c.name(flats), "roman": harmony.roman(c, key.pc, key.mode)}
                       for c in chord_list],
            "progression": [{"bar": bar, "name": " / ".join(c.name(flats) for c in cs),
                             "roman": " / ".join(harmony.roman(c, key.pc, key.mode) for c in cs)}
                            for bar, cs in shown],
            "loop_bars": loop,
            # Under half the time with 3+ notes together: single-note lines outline these chords.
            "outlined": harmony.stacked(heard) < 0.5,
        },
        "melody": {"midi": "melody.mid" if tune else None,
                   "notes": [report.plain_note(n, grid, flats) for n in tune]},
        "keys": {"midi": "keys.mid" if played else None, "count": len(played)},
        "parts": {file[:-4]: {"midi": file, "stem": f"stems/{file[:-4]}.wav", "count": len(ns)}
                  for file, ns in others.items() if ns},
        "mix": mix_info,
        "sound": sound_info,
        "arrangement": arrangement,
        "midi_files": midi_files,
        "genre": _genre_info(genre, grid, key),
    }
    data = report.build(track=track, sha=sha, audio=audio, stems=stems_info, grid=grid,
                        key=key, notes=notes, tips=tips, midi_bar=midi_bar, extra=extra)
    data["bass"]["midi"] = "808.mid" if notes else None
    if parts is not None:
        say("making the Vital presets")
        data["vital"] = _presets(folder, parts, data, played)
    data = _finite(data)
    text = report.render(data, folder)
    (folder / "report.json").write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    (folder / "report.txt").write_text(report.render(data, folder, full=True), encoding="utf-8")
    (folder / "recipe.md").write_text(recipe.write(data), encoding="utf-8")
    return data, text, folder


PROGRAMS = {"guitar.mid": 27, "piano.mid": 0, "vocals.mid": 53}  # General MIDI: clean guitar, piano, voice


def _stem_notes(y: np.ndarray, bass_notes, say=None) -> tuple[list[harmony.Note], list[harmony.Note], list[harmony.Note]]:
    """(the top line, every note, everything Basic Pitch heard) of one stem.

    A part playing one note at a time (most synth leads) is read by its pitch
    (lead.py): Basic Pitch alone turns its overtones into stacks of extra notes.
    The notes under the line come from YourMT3+, which hears far fewer overtones
    (ETHANOL: 5 against Basic Pitch's 60). A part that's only just one line
    (under CLOSE_CALL) gets YourMT3+'s notes whole for its every-note list.
    Chords and pads are read by YourMT3+ (_chord_notes); piano has its own reader
    (piano.py). The third list is always Basic Pitch's: chords are named from it."""
    played = harmony.transcribe(y, tempo.SR)
    line = lead.split_repeats(y, tempo.SR, lead.line(y, tempo.SR), played) if played else []
    known = line + _as_notes(bass_notes)  # what the 808 leaves in a stem is only its overtones
    share = harmony.single_line_share(played, known) if line else 0.0
    if share >= harmony.SINGLE_LINE:
        heard = _chord_notes(y, played, say)
        if heard is not played and share < CLOSE_CALL:
            # Only just one line (ETHANOL's distorted saw, 0.54): YourMT3+'s notes,
            # which utopia.wav heard as closest. The tune stays the line reader's.
            return line, heard, played
        under = [n for n, ok in zip(heard, harmony.explained(heard, known)) if not ok]
        return line, sorted(line + under, key=lambda n: (n.start, n.pitch)), played
    # The tune on top stays Basic Pitch's: its note starts are sharper (a test song's
    # top line, 78+ of 88 notes right, fell to 32 from YourMT3+'s notes).
    chords = _chord_notes(y, played, say) if played else played
    return harmony.melody(played), chords, played


def _replace(preset, out: Path, name: str, kind: str, kinds: tuple) -> str:
    """Write "<name> <kind>.vital" and take away the starting presets of the other kinds
    for the same part, left by an earlier analysis (a pad that's now heard as a supersaw).
    Hand-cut "(sampled)" presets have other names, so they're never touched."""
    for other in kinds:
        if other != kind:
            (out / f"{name} {other}.vital").unlink(missing_ok=True)
    return preset.write(out / f"{name} {kind}.vital").name


def _presets(folder: Path, parts, data: dict, played) -> dict:
    """Starting Vital presets, written by every analysis into Vital/, each built from the
    one note (or chord) where its sound is clearest (patches.cleanest): the 808 rebuilt
    ("<song> 808"), the 808 played from its cleanest hit ("<song> 808 hit"), a lead for
    the melody ("<song> lead", "<song> supersaw lead" when its voices are detuned wide, or
    "<song> pluck" when its notes die away while held) and one for the chord part ("<song> pad",
    or "<song> supersaw"). When the notes under the melody are mostly the melody again in
    octaves (layers stacked on it), one "<song> super synth" takes the place of both, with
    "<song> held" for a note held under it for seconds and "<song> intro synth" for an intro
    played on another synth. Hand-cut ones (utopia sample) are named
    "(sampled)", so a new analysis never writes over them. {kind: file name}."""
    from . import patches, sound

    name = Path(data["source"]["file"]).stem
    out = folder / "Vital"
    made = {}
    try:
        bass_notes = data["bass"]["notes"]
        tune = (data.get("melody") or {}).get("notes") or []
        other = parts.get("other")
        # The lead's notes and the chord part's, each measured with the other's skipped.
        key = lambda n: (round(sound._times(n)[0], 2), sound._pitch(n))   # noqa: E731
        lead_keys = {key(n) for n in tune}
        under = [n for n in (played or []) if key(n) not in lead_keys]
        stack = bool(tune and other is not None and under and patches.stacked(tune, under))
        if bass_notes:
            y = parts["bass"].mono(parts["bass"].sr)
            # Layers stacked on the melody often play low too, so the 808 shares its stem.
            synth, hit = patches.eight08(y, parts["bass"].sr, bass_notes, data["sound"].get("808"), name,
                                         crowded=stack)
            made["808"] = synth.write(out / f"{name} 808.vital").name
            if hit is not None:
                made["808 hit"] = hit.write(out / f"{name} 808 hit.vital").name
        leads = ("lead", "supersaw lead", "pluck", "super synth")
        pads = ("pad", "supersaw", "held")
        if stack:
            # Layers stacked in octaves on the melody (ETHANOL): one super synth for all of
            # them, a preset for a note held under it, and one for an intro played on another
            # synth, in place of a lead and a pad.
            split = patches.layers(other.samples, other.sr)
            clues = data["sound"].get("synths")
            low = None
            if bass_notes and "bass" in parts and parts["bass"].sr == other.sr:
                low = (parts["bass"].samples, bass_notes)
            preset = patches.super_synth(other.samples, other.sr, tune, clues, name, split=split, low=low)
            if preset is not None:
                made["super synth"] = _replace(preset, out, name, "super synth", leads)
                held = patches.held_part(other.samples, other.sr, clues, name, split=split)
                for kind in (*pads, "intro synth"):
                    (out / f"{name} {kind}.vital").unlink(missing_ok=True)
                if held is not None:
                    made["held"] = held.write(out / f"{name} held.vital").name
                intro = patches.intro_synth(other.samples, other.sr, tune, clues, name)
                if intro is not None:
                    made["intro synth"] = intro.write(out / f"{name} intro synth.vital").name
                return made
        if tune and other is not None:
            fading = sound.pluck(other.samples, other.sr, tune)
            if fading and fading["plucky"]:   # notes that die away while held: a pluck, not a lead
                preset = patches.pluck(other.samples, other.sr, tune, fading, data["sound"].get("synths"), name)
                made["pluck"] = _replace(preset, out, name, "pluck", leads)
            else:
                preset = patches.lead(other.samples, other.sr, tune, data["sound"].get("synths"), name,
                                      around=under)
                kind = preset.data["preset_name"][len(name) + 1:]   # "lead" or "supersaw lead"
                made[kind] = _replace(preset, out, name, kind, leads)
        preset = patches.chord_part(other.samples, other.sr, under or played, tune if under else (),
                                    data["sound"].get("synths"), name) if played and other is not None else None
        if preset is not None:
            kind = preset.data["preset_name"][len(name) + 1:]   # "pad" or "supersaw"
            made[kind] = _replace(preset, out, name, kind, pads)
    except Exception as e:  # a preset is a bonus: never lose the analysis over one
        made["error"] = str(e)
    return made


def _chord_notes(y: np.ndarray, played: list[harmony.Note], say=None) -> list[harmony.Note]:
    """The notes of a stem of chords or pads: YourMT3+'s (nets/yourmt3.py), which
    writes about the right number of notes where Basic Pitch writes four to six
    times too many. Basic Pitch's `played` if YourMT3+ isn't there or fails."""
    from .nets import yourmt3

    if not USE_YOURMT3 or not yourmt3.downloaded():
        return played
    try:
        found = yourmt3.notes(y, tempo.SR)
    except Exception as e:  # noqa: BLE001 - any failure falls back to Basic Pitch
        if say:
            say(f"YourMT3+ couldn't read this part ({e}); using Basic Pitch's notes instead")
        return played
    return _vote(found, played) if found else played


# Basic Pitch must hear this share of YourMT3+'s notes before it gets a vote. 0.4 to 0.6
# scored best on test parts (notes right 0.75), 0.7 nearly as well (0.74), and 0.7 leaves
# ETHANOL alone (0.62), which utopia.wav heard as better without the vote.
AGREE = 0.7
# A stem that's one line by less than this (harmony.single_line_share) is a close call:
# leads score 0.93-0.96 and plucks 0.66-0.72, ETHANOL's distorted saw 0.54.
CLOSE_CALL = 0.6
CONFIRM = 0.08  # seconds: a note counts as heard by both if its starts are this close


def _vote(found: list[harmony.Note], played: list[harmony.Note]) -> list[harmony.Note]:
    """YourMT3+'s notes, less those Basic Pitch didn't hear at all.

    Only where Basic Pitch hears the part (it agrees on AGREE of the notes or more):
    on a soft pad it can miss nearly everything, and then it has no say. On test parts
    this took notes right from 0.71 to 0.74 (guitar 0.85 to 0.96), lengths 0.49 to 0.51."""
    def heard(n):  # same pitch, starting with it or already ringing when it starts
        return any(m.pitch == n.pitch and (abs(m.start - n.start) <= CONFIRM
                                           or m.start < n.start + CONFIRM and m.end > n.start) for m in played)

    agreed = [n for n in found if heard(n)]
    return agreed if len(agreed) >= AGREE * len(found) else found


def _as_notes(bass_notes) -> list[harmony.Note]:
    """The 808 line as plain notes, one per pitch it passes through."""
    return [harmony.Note(s, e, p, n.velocity) for n in bass_notes for s, e, p in n.pieces()]


def _synths_model(folder: Path, reused: bool, parts: dict) -> bool:
    """Whether the synth stems came from SYNTH_MODEL (fresh this run, or saved by a run that did)."""
    if not reused:
        return stem_split.downloaded(stem_split.SYNTH_MODEL)
    try:
        return json.loads((folder / "report.json").read_text(encoding="utf-8"))["stems"].get("synths_model") == stem_split.SYNTH_MODEL
    except (OSError, ValueError, KeyError):
        return False


def _ready(model: str, say) -> str:
    """The model to split with: `model`, downloaded first if needed. If it can't
    be downloaded (no internet), Demucs instead, if that's saved."""
    if not stem_split.is_net(model) or stem_split.downloaded(model):
        return model
    from .nets import run

    size = run.MODELS[model].size / 1e6
    say(f"downloading {model} first (about {size:.0f} MB, once; it picks up where it stopped if interrupted)")
    try:
        run.download(model)
        return model
    except OSError as e:
        say(f"couldn't download {model} ({e}); splitting with Demucs ({stem_split.FALLBACK_MODEL}) instead")
        return stem_split.FALLBACK_MODEL


def _have_yourmt3(say) -> bool:
    """Download YourMT3+ (the chord and pad reader) the first time it's needed."""
    from .nets import yourmt3

    if not USE_YOURMT3 or yourmt3.downloaded():
        return USE_YOURMT3
    say(f"downloading the chord reader first (YourMT3+, about {yourmt3.SIZE / 1e6:.0f} MB, once)")
    try:
        yourmt3.download()
        return True
    except OSError as e:
        say(f"couldn't download YourMT3+ ({e}); reading chords with Basic Pitch instead")
        return False


def _have_rmvpe(say) -> bool:
    """Download RMVPE (the vocal pitch reader) the first time it's needed."""
    from .nets import rmvpe

    if rmvpe.downloaded():
        return True
    say(f"downloading the vocal pitch reader first (RMVPE, about {rmvpe.SIZE / 1e6:.0f} MB, once)")
    try:
        rmvpe.download()
        return True
    except OSError as e:
        say(f"couldn't download RMVPE ({e}); reading the vocals with our own pitch reader instead")
        return False


def _drum_pieces(parts: dict, folder: Path, device: str, fresh: bool, say) -> dict:
    """The drum stem split into kit pieces, saved in stems/drums/. Reuses the saved
    ones when the stems were reused. Empty if DrumSep can't be downloaded."""
    from .audio import load as load_audio, save_wav
    from .nets import run

    saved = folder / "stems" / "drums"
    if not fresh and saved.is_dir() and any(saved.glob("*.wav")):
        return {p.stem: load_audio(p) for p in sorted(saved.glob("*.wav"))}
    if not run.downloaded("drumsep"):
        say(f"downloading drumsep first (about {run.MODELS['drumsep'].size / 1e6:.0f} MB, once)")
        try:
            run.download("drumsep")
        except OSError as e:
            say(f"couldn't download drumsep ({e}); reading the drums from the whole drum stem instead")
            return {}
    say("splitting the drums into kick, snare, toms, hats and cymbals")
    pieces = drumparts.split(parts["drums"], stem_split.pick_device(device))
    for old in saved.glob("*.wav") if saved.is_dir() else []:
        old.unlink()
    for name, a in pieces.items():
        save_wav(saved / f"{name}.wav", a.samples, a.sr)
    # Read back what was saved (24-bit), so this run and a later one that reuses
    # the files hear exactly the same pieces and find the same hits.
    return {name: load_audio(saved / f"{name}.wav") for name in sorted(pieces)}


def _genre_info(genre: genres.Choice | None, grid, key) -> dict | None:
    """The genre as saved in the report, with what it changed."""
    if genre is None:
        return None
    info = genre.to_json() | {"label": genre.label(), "tempo_range": list(genre.tempo) if genre.tempo else None}
    adjusted = []
    if grid.moved_from:
        lo, hi = genre.tempo
        adjusted.append(f"Tempo: {grid.bpm:g} BPM, not {grid.moved_from:g}, since {genre.sub} is usually "
                        f"{lo}–{hi} BPM.")
    if key.leaned_from:
        adjusted.append(f"Key: {key.name}, not {key.leaned_from} (the two share the same notes), since "
                        f"{genre.minor_because} is nearly always in a minor key.")
    info["adjusted"] = adjusted
    return info


def saved_genre(folder: Path) -> genres.Choice | None:
    """The genre chosen the last time this track was analysed, if there was a last time."""
    try:
        data = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return genres.Choice.from_json(data.get("genre"))


def _finite(value):
    """The report with any NaN or infinity turned into None, so report.json is
    strict JSON that any program can read."""
    if isinstance(value, float):
        return value if np.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(v) for v in value]
    return value


def _rms(y: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(y, dtype=np.float64)))) if len(y) else 0.0


def _saved_stems(folder: Path, sha: str, model: str, passes: int):
    """Stems from an earlier run on the same file with the same model and number
    of passes, if any."""
    previous = folder / "report.json"
    if not previous.is_file():
        return None
    try:
        data = json.loads(previous.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    saved = data.get("stems") or {}
    if data.get("source", {}).get("sha1") != sha or saved.get("model") != model:
        return None
    if saved.get("passes", 1) != passes or saved.get("version", 1) != STEMS_VERSION:
        return None
    return stem_split.load_saved(folder / "stems")

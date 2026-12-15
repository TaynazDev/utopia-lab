"""The whole analysis, from an audio file to a report."""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
from scipy import signal

from . import (bass, drumparts, drums, genres, harmony, key as keys, midi, mix, recipe, report, sound,
               stems as stem_split, tempo)
from .audio import fingerprint, load

RESULTS = Path.home() / "Music" / "utopia.lab"
# Saved stems are reused only if they were made the same way. Version 2: MP3s
# are decoded gaplessly, so older stems of MP3s sit 25 ms late. Version 3: the
# drum stem is split into kit pieces too.
STEMS_VERSION = 3
# Read each drum's hits from its own piece of the drum stem (drumparts.read)?
# On clean beats with known hits it's far better for hats and snares, but on
# ETHANOL's distorted drums it invents hundreds of snares and cymbals. Off until
# it holds up on distorted songs too; the pieces are still saved as tracks.
HITS_FROM_PIECES = False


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
    say("reading the chords and melody")
    played = harmony.transcribe(harmonic, tempo.SR) if "other" in playing else []
    chord_list = harmony.chords(played, notes, grid, audio.duration)
    tune = harmony.melody(played)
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
        "keys.mid": [("keys", 0, [(n.start, n.end, n.pitch, n.velocity) for n in played])],
    }
    starts = [e[0] for parts_ in tracks.values() for _, _, events in parts_ for e in events]
    earliest = min(starts) if starts else None
    midi_files, midi_bar = [], None
    for name, content in tracks.items():
        if content[0][2]:
            first = midi.write(folder / name, grid, content, earliest)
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
            "outlined": harmony.stacked(played) < 0.5,
        },
        "melody": {"midi": "melody.mid" if tune else None,
                   "notes": [report.plain_note(n, grid, flats) for n in tune]},
        "keys": {"midi": "keys.mid" if played else None, "count": len(played)},
        "mix": mix_info,
        "sound": sound_info,
        "arrangement": arrangement,
        "midi_files": midi_files,
        "genre": _genre_info(genre, grid, key),
    }
    data = report.build(track=track, sha=sha, audio=audio, stems=stems_info, grid=grid,
                        key=key, notes=notes, tips=tips, midi_bar=midi_bar, extra=extra)
    data["bass"]["midi"] = "808.mid" if notes else None
    data = _finite(data)
    text = report.render(data, folder)
    (folder / "report.json").write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    (folder / "report.txt").write_text(report.render(data, folder, full=True))
    (folder / "recipe.md").write_text(recipe.write(data))
    return data, text, folder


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
    return pieces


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
        data = json.loads((folder / "report.json").read_text())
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
        data = json.loads(previous.read_text())
    except (OSError, ValueError):
        return None
    saved = data.get("stems") or {}
    if data.get("source", {}).get("sha1") != sha or saved.get("model") != model:
        return None
    if saved.get("passes", 1) != passes or saved.get("version", 1) != STEMS_VERSION:
        return None
    return stem_split.load_saved(folder / "stems")

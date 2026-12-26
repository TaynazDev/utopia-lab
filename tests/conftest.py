"""Shared fixtures: full analyses of example tracks, made once per test run."""

from __future__ import annotations

import os
import time

import pytest
import soundfile as sf

from utopialab import example, genres
from utopialab.pipeline import analyze

import truth

os.environ["UTOPIA_OPEN"] = "off"   # tests never open Finder, REAPER or a browser


@pytest.fixture(scope="session")
def analysed(tmp_path_factory):
    """analysed(bpm, tonic, mode, ...) -> (track, report, text, folder, seconds).

    Builds the example track, saves it (WAV or MP3), and runs the whole analysis
    with stems. Each setup is analysed once and shared by every test that asks."""
    done = {}

    def run(bpm=140, tonic="F", mode="minor", *, bars=16, distort=False, fmt="wav", genre=None):
        key = (bpm, tonic, mode, bars, distort, fmt, genre)
        if key not in done:
            track = example.make(bpm=bpm, tonic=tonic, mode=mode, bars=bars)
            if distort:
                track = truth.distorted(track)
            folder = tmp_path_factory.mktemp("analysis")
            path = folder / f"example_track.{fmt}"
            if fmt == "mp3":
                sf.write(str(path), track.mix.T, track.sr, format="MP3")
            else:
                example.save(track, path)
            choice = genres.parse(*genre) if genre else None
            started = time.time()
            report, text, out = analyze(path, folder / "results", genre=choice, say=lambda _: None)
            done[key] = (track, report, text, out, time.time() - started)
        return done[key]

    return run


@pytest.fixture(autouse=True)
def no_built_in_tutorials(tmp_path_factory, monkeypatch):
    """Tests see only the tutorials they make, not the ones utopia.lab ships with."""
    from utopialab import tutorials

    monkeypatch.setattr(tutorials, "BUILT_IN", tmp_path_factory.mktemp("no-tutorials"))

"""The terminal look: colour on top, the same words underneath."""

import re

from utopialab import style
from utopialab.cli import main

CODES = re.compile(r"\x1b\[[0-9;]*m")


def _plain(text):
    return CODES.sub("", text)


def test_paint_keeps_every_word(tmp_path, capsys):
    track = tmp_path / "example_track.wav"
    out = tmp_path / "results"
    assert main(["example", str(track)]) == 0
    assert main(["analyze", str(track), "--no-stems", "--out", str(out)]) == 0
    text = capsys.readouterr().out
    painted = style.paint(text, style.Ink(True))
    assert painted != text and "\x1b[" in painted
    assert _plain(painted) == text  # colour only, never different words
    assert not re.search(r"(?<!\x1b)\[[0-9;]+m", painted)  # no broken codes
    assert style.paint(text, style.Ink(False)) == text
    recipe = (out / "recipe.md").read_text()
    assert _plain(style.markdown(recipe, style.Ink(True))).replace("✶ ", "") != ""


def test_headings_and_numbers():
    ink = style.Ink(True)
    line = style.paint("TEMPO   140 BPM  ·  bar 1 on the 16th-note grid", ink)
    assert line.startswith(ink.head("TEMPO") + "   " + ink.bold("140 BPM"))
    assert ink.bold("16") not in line  # "16th" stays whole
    assert style.paint("808 LINE   56 notes", ink).startswith(ink.head("808 LINE"))


def test_colour_only_in_a_terminal(monkeypatch, capsys):
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    assert main(["genres"]) == 0
    assert "\x1b[" not in capsys.readouterr().out  # captured, not a terminal
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.setenv("NO_COLOR", "1")
    assert not style.enabled()


def test_accent_colours(tmp_path, monkeypatch):
    monkeypatch.setenv("UTOPIA_MODELS", str(tmp_path / "models"))  # not the real saved colour
    monkeypatch.setenv("UTOPIA_ACCENT", "orchid")
    assert style.accent_rgb() == style.ACCENTS["orchid"]
    monkeypatch.setenv("UTOPIA_ACCENT", "#00ff80")
    assert style.accent_rgb() == (0, 255, 128)
    monkeypatch.setenv("UTOPIA_ACCENT", "not a colour")
    assert style.accent_rgb() == style.ACCENTS["violet"]


def test_banner_lines_up():
    box = style.banner("ETHANOL.mp3", ["Taking it apart."], style.Ink(False)).split("\n")
    assert len({len(row) for row in box}) == 1
    assert box[0].startswith("╭") and box[-1].startswith("╰")


def test_a_saved_accent_lasts_and_the_window_setting_wins(tmp_path, monkeypatch):
    from utopialab.cli import main

    monkeypatch.setenv("UTOPIA_MODELS", str(tmp_path / "models"))
    monkeypatch.delenv("UTOPIA_ACCENT", raising=False)
    assert style.accent_name() == "violet"
    assert main(["accent", "mint"]) == 0
    assert style.accent_rgb() == style.ACCENTS["mint"]  # saved, so a new window keeps it
    monkeypatch.setenv("UTOPIA_ACCENT", "orchid")
    assert style.accent_rgb() == style.ACCENTS["orchid"]  # one window's choice wins
    assert main(["accent", "not-a-colour"]) == 2
    monkeypatch.delenv("UTOPIA_ACCENT")
    assert style.accent_name() == "mint"  # a wrong name doesn't overwrite the saved one

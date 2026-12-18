"""The breakdown for Claude, and the utopia.lab skill."""

import re
import zipfile

from utopialab import breakdown, skill
from utopialab.cli import main


def test_breakdown_from_the_example(tmp_path, capsys, monkeypatch):
    opened = []
    monkeypatch.setattr("subprocess.run", lambda cmd, **kw: opened.append(cmd))  # don't open Finder
    monkeypatch.setattr("utopialab.pipeline.USE_YOURMT3", False)  # it runs as a program of its own too
    track = tmp_path / "example_track.wav"
    out = tmp_path / "results"
    assert main(["example", str(track)]) == 0
    assert main(["analyze", str(track), "--no-stems", "--out", str(out)]) == 0
    capsys.readouterr()
    assert main(["claude", str(track), "--out", str(out)]) == 0
    path = out / "example_track (utopia.lab breakdown).md"
    assert str(path) in capsys.readouterr().out
    text = path.read_text()
    assert opened in ([], [["open", "-R", str(path)]])  # shown in Finder on a Mac

    header = text.split("---")[1]
    assert "format: utopia.lab breakdown" in header and "format_version: 1" in header
    assert "tempo_bpm: 140" in header and 'key: "F minor"' in header
    for section in ("## At a glance", "## 808 / bass line", "## Drums", "## Chords", "## Melody",
                    "## Mix", "## How sure it is", "## utopia.lab's recipe"):
        assert section in text, section
    assert text.count("\n# ") == 1  # one title; the recipe's headings move down a level

    # Every 808 note and every drum bar is in it, not just the first few.
    import json

    report = json.loads((out / "report.json").read_text())
    sheet = text.split("## 808 / bass line")[1].split("```")[1]  # the note sheet's code block
    # Every bar with notes is written out, or points back to an earlier bar it repeats.
    listed = {int(m) for m in re.findall(r"^\s{2}(\d+)\s", sheet, re.M)}
    assert listed == {int(n["where"].split(".")[0]) for n in report["bass"]["notes"]}
    written = sum(1 for line in sheet.splitlines() if re.search(r"beat \d", line))
    repeats = sum(1 for line in sheet.splitlines() if "same as bar" in line)
    assert written + repeats > 0 and written <= len(report["bass"]["notes"])
    drum_bars = {h["bar"] for h in report["drums"]["hits"]}
    grid = text.split("## Drums")[1].split("## Chords")[0]
    assert {int(m) for m in re.findall(r"^(\d+)\s+\w", grid, re.M)} == drum_bars


def test_skill_package(tmp_path):
    path = skill.package(tmp_path / "skill.zip")
    with zipfile.ZipFile(path) as zipped:
        assert sorted(zipped.namelist()) == ["utopia-lab/SKILL.md", "utopia-lab/reference/format.md"]
        text = zipped.read("utopia-lab/SKILL.md").decode()
    front = text.split("---")[1]
    name = re.search(r"^name: (.+)$", front, re.M).group(1)
    description = re.search(r"^description: (.+)$", front, re.M).group(1)
    assert re.fullmatch(r"[a-z0-9-]{1,64}", name)  # the Claude app's rules for a skill name
    assert len(description) <= 1024 and "utopia.lab breakdown" in description
    assert "reference/format.md" in text  # the file it points to is in the zip


def test_breakdown_format_matches_the_skill():
    """The skill describes the format this version writes."""
    reference = skill.text("reference/format.md")
    assert f"version {breakdown.VERSION}" in reference
    assert f"format: {breakdown.FORMAT}" in reference

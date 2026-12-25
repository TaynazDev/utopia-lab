# SPDX-License-Identifier: GPL-3.0-or-later
"""Showing files and opening programs on each kind of computer, and files that read the same on all of them."""
import re
from pathlib import Path

import utopialab
from utopialab import desktop


def _on(monkeypatch, platform):
    ran = []
    monkeypatch.setenv("UTOPIA_OPEN", "on")
    monkeypatch.setattr(desktop.sys, "platform", platform)
    monkeypatch.setattr(desktop, "_run", lambda *a: ran.append(a) or True)
    monkeypatch.setattr(desktop.subprocess, "Popen", lambda cmd, **kw: ran.append(cmd))
    monkeypatch.setattr(desktop.os, "startfile", lambda p: ran.append(("startfile", p)), raising=False)
    return ran


def test_mac(monkeypatch, tmp_path):
    ran = _on(monkeypatch, "darwin")
    assert desktop.reveal(tmp_path / "a.md") and desktop.launch(tmp_path / "a.RPP", "REAPER")
    assert ran == [("open", "-R", str(tmp_path / "a.md")), ("open", "-a", "REAPER", str(tmp_path / "a.RPP"))]


def test_windows(monkeypatch, tmp_path):
    ran = _on(monkeypatch, "win32")
    assert desktop.reveal(tmp_path / "my song.md") and desktop.launch(tmp_path / "a.RPP", "REAPER")
    assert ran == [f'explorer /select,"{(tmp_path / "my song.md").resolve()}"', ("startfile", str(tmp_path / "a.RPP"))]


def test_windows_with_nothing_to_open_it(monkeypatch, tmp_path):
    _on(monkeypatch, "win32")

    def none(_):
        raise OSError("no program is set to open this")
    monkeypatch.setattr(desktop.os, "startfile", none, raising=False)
    assert desktop.launch(tmp_path / "a.RPP") is False


def test_off_opens_nothing(monkeypatch, tmp_path):
    ran = _on(monkeypatch, "darwin")
    monkeypatch.setenv("UTOPIA_OPEN", "off")
    assert not desktop.reveal(tmp_path) and not desktop.launch(tmp_path) and ran == []


def test_every_text_file_says_its_encoding():
    # without one, Windows writes cp1252, which has no sharp sign: the first C♯ would stop the analysis
    missing = []
    for file in Path(utopialab.__file__).parent.glob("*.py"):
        code = file.read_text(encoding="utf-8")
        for m in re.finditer(r"\.(read_text|write_text)\(", code):
            depth, end = 1, m.end()
            while depth:
                depth += {"(": 1, ")": -1}.get(code[end], 0)
                end += 1
            if "encoding=" not in code[m.end():end]:
                missing.append(f"{file.name}: {code[m.start():end][:60]}")
    assert missing == []

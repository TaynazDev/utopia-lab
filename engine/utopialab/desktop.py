# SPDX-License-Identifier: GPL-3.0-or-later
"""Showing files and opening programs, on Windows, a Mac or Linux.

UTOPIA_OPEN=off stops all of it, for tests and for apps that do their own showing.
"""
from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from pathlib import Path


def allowed() -> bool:
    return os.environ.get("UTOPIA_OPEN", "").lower() not in ("off", "0", "no", "false")


def _run(*args: str) -> bool:
    try:
        return subprocess.run(list(args), capture_output=True).returncode == 0
    except OSError:   # no such program here
        return False


def reveal(path: Path) -> bool:
    """Show a file in its folder, picked out and ready to drag."""
    if not allowed():
        return False
    if sys.platform == "darwin":
        return _run("open", "-R", str(path))
    if sys.platform == "win32":
        # one string, not a list: Explorer wants the quotes round the path only. Its exit code is 1 even when it worked.
        try:
            subprocess.Popen(f'explorer /select,"{Path(path).resolve()}"')
            return True
        except OSError:
            return False
    return _run("xdg-open", str(Path(path).parent))


def launch(path: Path, app: str | None = None) -> bool:
    """Open a file or folder in the program it belongs to. `app` names that program on a Mac;
    Windows and Linux go by what the file type is set to open with. False if nothing opened it."""
    if not allowed():
        return False
    if sys.platform == "darwin":
        return _run("open", *(["-a", app] if app else []), str(path))
    if sys.platform == "win32":
        try:
            os.startfile(str(path))   # type: ignore[attr-defined]
            return True
        except OSError:
            return False
    return _run("xdg-open", str(path))


def claude() -> None:
    """The Claude app if it's here, or the website."""
    if not allowed():
        return
    if not (sys.platform == "darwin" and _run("open", "-a", "Claude")):
        webbrowser.open("https://claude.ai/new")

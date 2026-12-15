"""The utopia.lab skill for Claude, packaged to upload to the Claude app.

A skill is a folder with a SKILL.md (a name, a description and instructions)
and any reference files it points to. Claude loads it when a chat needs it,
here whenever a utopia.lab breakdown shows up.
"""

from __future__ import annotations

import zipfile
from importlib import resources
from pathlib import Path

from .pipeline import RESULTS

NAME = "utopia-lab"
FILES = ("SKILL.md", "reference/format.md")
INSTALL_STEPS = (
    "Open the Claude app (or claude.ai) and go to Settings, then Capabilities.",
    "Make sure Code execution and file creation is on: skills need it.",
    "Under Skills, choose Upload skill and pick utopia-lab-skill.zip.",
    "That's it. Drag a breakdown into any chat and Claude will use the skill.",
)


def default_path() -> Path:
    return RESULTS / "utopia-lab-skill.zip"


def text(name: str) -> str:
    """One of the skill's files, as shipped with utopia.lab."""
    return resources.files("utopialab.claude_skill").joinpath(name).read_text(encoding="utf-8")


def package(path: Path | None = None) -> Path:
    """Zip the skill as a folder named utopia-lab, the way the Claude app expects it."""
    path = path or default_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zipped:
        for name in FILES:
            zipped.writestr(f"{NAME}/{name}", text(name))
    return path

"""The device's reading matter: the guide's chapters (notes/guide.json, the app's own
text, so it is committed) and your own tutorials (audio/tutorials.json, yours, so it
stays out of git like the rest of audio/).

    .venv/bin/python prototypes/device-3d/tools/library_json.py
"""
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import json
import re
from pathlib import Path

from utopialab.cli import handbook
from utopialab.skill import INSTALL_STEPS
from utopialab.tutorials import listing

HERE = Path(__file__).resolve().parent.parent


def body(markdown: str) -> str:
    """The text under the first heading, in plain words for the screen."""
    text = markdown.split("\n", 1)[1] if markdown.startswith("#") else markdown
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    return text.strip()


def main() -> None:
    guide = [{"n": n, "word": w, "title": re.match(r"## \d+\. (.+)", md).group(1), "body": body(md)} for n, w, md in handbook()]
    (HERE / "notes" / "guide.json").write_text(json.dumps({"chapters": guide, "skill": list(INSTALL_STEPS)}, ensure_ascii=False, indent=1) + "\n")
    tutorials = [{"name": p.stem, "title": t, "body": body(p.read_text(errors="replace"))} for p, t in listing()]
    (HERE / "audio").mkdir(exist_ok=True)
    (HERE / "audio" / "tutorials.json").write_text(json.dumps(tutorials, ensure_ascii=False, indent=1) + "\n")
    print(f"wrote notes/guide.json ({len(guide)} chapters), audio/tutorials.json ({len(tutorials)} tutorials)")


if __name__ == "__main__":
    main()

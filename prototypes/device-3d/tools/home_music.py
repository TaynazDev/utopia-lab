"""The home screen's music, the same as the CLI's: the engine makes the bells, the
pad and the screeches in code (utopialab/sounds.py) and this copies them into
audio/home/ for the device to play. They're made, not recorded, but big, so
they stay out of git with the rest of audio/.

    .venv/bin/python prototypes/device-3d/tools/home_music.py
"""
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import json
import shutil
from pathlib import Path

from utopialab import sounds

HERE = Path(__file__).resolve().parent.parent


def main() -> None:
    out = HERE / "audio" / "home"
    out.mkdir(parents=True, exist_ok=True)
    names = {"intro": "open", "slowing": "slowing",
             **{f"loop{n}": f"home{n}" for n in range(sounds.MELODIES)},
             **{f"screech{n}": f"screech{n}" for n in range(1, len(sounds.SCREECHES) + 1)}}
    for mine, theirs in names.items():
        shutil.copyfile(sounds._file(theirs), out / f"{mine}.wav")
    (out / "home.json").write_text(json.dumps({
        "intro": "intro.wav", "slowing": "slowing.wav",
        "loops": [f"loop{n}.wav" for n in range(sounds.MELODIES)],
        "screeches": [f"screech{n}.wav" for n in range(1, len(sounds.SCREECHES) + 1)],
    }, indent=1) + "\n")
    print(f"wrote {len(names)} sounds to audio/home/")


if __name__ == "__main__":
    main()

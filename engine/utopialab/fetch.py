# SPDX-License-Identifier: GPL-3.0-or-later
"""Downloading the AI models: picks up where it stopped, and never leaves half a file where a whole one should be."""
from __future__ import annotations

import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable


def fetch(url: str, target: Path, size: int, progress: Callable[[int, int], None] | None = None) -> Path:
    """Fetch `url` into `target`, which should end up `size` bytes. Raises OSError if it doesn't."""
    if target.is_file() and target.stat().st_size == size:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if have > size:   # not a piece of this file
        have = 0
    if have < size:
        request = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
        with urllib.request.urlopen(request, timeout=60) as response:
            if have and response.status != 206:   # the server sent the whole file, not the rest of it: start again
                have = 0
            with open(part, "ab" if have else "wb") as out:
                while chunk := response.read(1 << 20):
                    out.write(chunk)
                    have += len(chunk)
                    if progress:
                        progress(have, size)
    got = part.stat().st_size
    if got > size:
        part.unlink()
    if got != size:
        raise OSError(f"the download of {target.name} stopped at {got} of {size} bytes; run it again to finish")
    os.replace(part, target)
    return target


def everything(say: Callable[[str], None] = print) -> None:
    """Every model an analysis can use, so nothing is left to download the first time a song is read.
    Says `NAME NN%` as each one arrives."""
    from . import stems
    from .nets import rmvpe, run, yourmt3

    def bar(name: str) -> Callable[[int, int], None]:
        last = [-1]

        def show(have: int, size: int) -> None:
            pct = 100 * have // size
            if pct != last[0]:
                last[0] = pct
                say(f"{name} {pct}%")
        return show

    if not stems.downloaded(stems.DEFAULT_MODEL):
        say("htdemucs 0%")
        from demucs.pretrained import get_model

        get_model(stems.DEFAULT_MODEL)
    say("htdemucs 100%")
    for name in run.MODELS:
        run.download(name, bar(name))
        say(f"{name} 100%")
    yourmt3.download(bar("yourmt3"))
    say("yourmt3 100%")
    rmvpe.download(bar("rmvpe"))
    say("rmvpe 100%")

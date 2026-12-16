"""The home screen's music: plays while `utopia`'s home screen is the last thing in the Terminal.

`utopia` on its own starts this in the background and returns the prompt. It
plays the bell chords (with the pad swelling in under the last round), then
loops the same chords as a soft pad, starting right where the bells end. It stops by itself the
moment anything else runs in that Terminal (another utopia command, ls,
anything), when the Terminal closes, or after MAX_MINUTES.

How it knows: a terminal hands its keyboard to one group of processes at a
time (the "foreground" group). At the prompt that's the shell; while a command
runs, it's that command. So while the foreground is the shell, or `utopia`
itself still finishing, the music plays; any other foreground means a command
started, and the music stops. A quick command like `ls` is over in a few
milliseconds, so macOS also tells us (kqueue) the moment the shell starts a
process, and we look closely right then: a command takes the keyboard at once,
while a prompt's helper processes don't.

Only the standard library, so it starts instantly:

    python -m utopialab.homeloop TTY SHELL_PID INTRO.wav LOOP.wav OWNER_FILE [SCREECH.wav ...]

Now and then over the pad (every SCREECH_EVERY seconds, at random) one of the
screeches drifts in, far away.

Only one plays at a time: each writes its process id to OWNER_FILE, and an
older one that finds another id there stops.

Shell built-ins (cd, echo, true) don't start a program, so they don't stop it.
"""

from __future__ import annotations

import os
import random
import select
import subprocess
import sys
import time
import wave

CHECK = 0.1  # seconds between checks
MAX_MINUTES = 30  # a safety net: nobody wants music they can't find the off switch for
VOLUME = "0.45"  # afplay's volume: background, under the bell
SCREECH_EVERY = (30, 60)  # seconds between screeches, picked at random each time


def _still_home(fd: int, allowed: set[int], shell: int, owner: str) -> bool:
    try:
        os.kill(shell, 0)  # the shell is still open
        with open(owner) as f:
            if f.read().strip() != str(os.getpid()):
                return False  # a newer home screen took over
        return os.tcgetpgrp(fd) in allowed
    except (OSError, ValueError):
        return False


def _command_started(fd: int, allowed: set[int]) -> bool:
    """Just after the shell started a process: did it take the keyboard?"""
    until = time.monotonic() + 0.03
    while time.monotonic() < until:
        try:
            if os.tcgetpgrp(fd) not in allowed:
                return True
        except OSError:
            return True
        time.sleep(0.0002)
    return False


def _watch(shell: int):
    """A kqueue that wakes us when the shell starts a process or exits (macOS), or None."""
    try:
        queue = select.kqueue()
        queue.control([select.kevent(shell, filter=select.KQ_FILTER_PROC,
                                     flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                                     fflags=select.KQ_NOTE_FORK | select.KQ_NOTE_EXIT)], 0)
        return queue
    except (AttributeError, OSError):
        return None


def _play(path: str) -> subprocess.Popen:
    return subprocess.Popen(["afplay", "-v", VOLUME, path], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run(tty: str, shell: int, intro: str, loop: str, owner: str, screeches: list[str]) -> None:
    with open(owner, "w") as f:
        f.write(str(os.getpid()))
    fd = os.open(tty, os.O_RDONLY | os.O_NOCTTY)
    allowed = {os.getpgid(shell), os.getpgrp()}  # the shell, and `utopia` while it finishes printing
    with wave.open(intro) as w:
        pad_at = w.getnframes() / w.getframerate() - 0.06  # afplay takes a moment to start: no gap
    bell = _play(intro)
    player = screech = None
    started = time.monotonic()
    next_screech = started + pad_at + random.uniform(*SCREECH_EVERY)
    queue = _watch(shell)
    try:
        while _still_home(fd, allowed, shell, owner) and time.monotonic() - started < MAX_MINUTES * 60:
            if player is None and time.monotonic() - started >= pad_at:
                player = _play(loop)
            elif player is not None and player.poll() is not None:
                player = _play(loop)  # the loop file ended: go round again
            if screeches and time.monotonic() >= next_screech:
                screech = _play(random.choice(screeches))
                next_screech = time.monotonic() + random.uniform(*SCREECH_EVERY)
            if queue is None:
                time.sleep(CHECK)
                continue
            events = queue.control(None, 4, CHECK)  # waits up to CHECK, or until the shell does something
            if any(e.fflags & select.KQ_NOTE_EXIT for e in events):
                break
            if any(e.fflags & select.KQ_NOTE_FORK for e in events) and _command_started(fd, allowed):
                break
    finally:
        for p in (bell, player, screech):
            if p is not None and p.poll() is None:
                p.terminate()
        if queue is not None:
            queue.close()
        os.close(fd)


if __name__ == "__main__":
    try:
        run(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6:])
    except (OSError, ValueError, IndexError, KeyboardInterrupt):
        pass

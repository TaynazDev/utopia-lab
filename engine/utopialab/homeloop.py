"""The home screen's music: plays while `utopia`'s home screen is the last thing in the Terminal.

`utopia` on its own starts this in the background and returns the prompt. It
plays the bell chords (soft brushes from the second round, the pad swelling in
under the third), then the pad slowing down over about a minute, then slow
rounds of the pad, picked at random: most with a soft melody, one without. It stops by itself the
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

    python -m utopialab.homeloop TTY SHELL_PID OWNER_FILE INTRO.wav SLOWING.wav LOOP.wav ... -- SCREECH.wav ...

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
LEAD = 0.06  # afplay takes a moment to start, so each piece starts this much early: no gap
SCREECH_EVERY = (30, 60)  # seconds between screeches, picked at random each time


def _still_home(fd: int, allowed: set[int], shell: int, owner: str) -> str:
    """Why the music should stop now, or "" to keep playing."""
    try:
        os.kill(shell, 0)
    except OSError:
        return "the Terminal closed"
    try:
        with open(owner) as f:
            if f.read().strip() != str(os.getpid()):
                return "a newer home screen took over"
    except OSError:
        return "the music's owner file went missing"
    try:
        group = os.tcgetpgrp(fd)
    except OSError as e:
        return f"couldn't read the Terminal ({e})"
    return "" if group in allowed else f"a program started (foreground group {group})"


def _log(owner: str, started: float, why: str) -> None:
    """Note why the music stopped, next to the owner file (the last 50 stops)."""
    path = os.path.join(os.path.dirname(owner), "home.log")
    try:
        with open(path) as f:
            lines = f.read().splitlines()[-49:]
    except OSError:
        lines = []
    lines.append(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  after {time.monotonic() - started:6.1f} s: {why}")
    try:
        with open(path, "w") as f:
            f.write("\n".join(lines) + "\n")
    except OSError:
        pass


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


def _ready(path: str, wait: float = 20.0) -> bool:
    """Whether the file is there, waiting a little if it's still being made."""
    until = time.monotonic() + wait
    while not os.path.isfile(path):
        if time.monotonic() > until:
            return False
        time.sleep(0.05)
    return True


def _length(path: str) -> float:
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def run(tty: str, shell: int, owner: str, intro: str, slowing: str, loops: list[str],
        screeches: list[str]) -> None:
    """Bells (`intro`), then the pad slowing down (`slowing`), then slow rounds
    (`loops`) picked at random, never the same twice in a row, each starting
    just as the one before ends."""
    with open(owner, "w") as f:
        f.write(str(os.getpid()))
    fd = os.open(tty, os.O_RDONLY | os.O_NOCTTY)
    allowed = {os.getpgid(shell), os.getpgrp()}  # the shell, and `utopia` while it finishes printing
    started = time.monotonic()
    players: list[subprocess.Popen] = []
    playing, next_at = intro, started + _length(intro) - LEAD
    players.append(_play(intro))
    pad_from = next_at
    next_screech = pad_from + random.uniform(*SCREECH_EVERY)
    queue = _watch(shell)
    why = ""
    try:
        while True:
            why = _still_home(fd, allowed, shell, owner)
            if not why and time.monotonic() - started >= MAX_MINUTES * 60:
                why = f"{MAX_MINUTES} minutes passed"
            if why:
                break
            now = time.monotonic()
            if now >= next_at:
                following = slowing if playing == intro else random.choice([x for x in loops if x != playing] or loops)
                if not _ready(following):
                    why = "the pad's sound files weren't ready"
                    break
                players.append(_play(following))
                playing, next_at = following, next_at + _length(following)
            if screeches and now >= next_screech:
                pick = random.choice(screeches)
                if os.path.isfile(pick):
                    players.append(_play(pick))
                next_screech = now + random.uniform(*SCREECH_EVERY)
            players = [p for p in players if p.poll() is None]
            wait = max(0.001, min(CHECK, next_at - time.monotonic()))  # wake right on time for the next piece
            if queue is None:
                time.sleep(wait)
                continue
            events = queue.control(None, 4, wait)  # or sooner, if the shell does something
            if any(e.fflags & select.KQ_NOTE_EXIT for e in events):
                why = "the Terminal closed"
                break
            if any(e.fflags & select.KQ_NOTE_FORK for e in events) and _command_started(fd, allowed):
                why = "a program started (caught as the shell started it)"
                break
    except Exception as e:  # noqa: BLE001 - note it, then stop quietly
        why = f"something went wrong: {e!r}"
    finally:
        _log(owner, started, why or "stopped")
        for p in players:
            if p.poll() is None:
                p.terminate()
        if queue is not None:
            queue.close()
        os.close(fd)


if __name__ == "__main__":
    try:
        cut = sys.argv.index("--")
        run(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6:cut], sys.argv[cut + 1:])
    except (OSError, ValueError, IndexError, KeyboardInterrupt):
        pass

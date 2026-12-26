"""Keeping utopia.lab up to date: `utopia` on its own checks GitHub and installs what's new.

utopia.lab is installed as a git clone (see the README), so an update is
whatever is new on GitHub's main branch. After the home screen shows, `check()`
asks GitHub for main's latest commit, quietly and with a short time limit; with
no internet it gives up without a word. If there's something new, it downloads
it and installs it with a progress bar in the accent colour, then says what
changed.

It never touches work in progress: it only updates a clone that's on main,
with nothing uncommitted and no commits of its own that GitHub doesn't have.
Otherwise it skips silently and tries again next time. UTOPIA_UPDATE=off turns
it off.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

CHECK_TIMEOUT = 3.0  # seconds to wait for GitHub before giving up quietly
BAR = 28  # the bar's width in characters
QUIET = {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "true"}  # never stop to ask for a password


def repo() -> Path | None:
    """The git clone utopia.lab runs from, or None if it isn't one."""
    root = Path(__file__).resolve().parents[2]
    return root if (root / ".git").exists() and (root / "pyproject.toml").is_file() else None


def _git(root: Path, *args: str, timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=timeout,
                          env={**os.environ, **QUIET}, stdin=subprocess.DEVNULL)


def waiting(root: Path) -> str | None:
    """The commit on GitHub's main to update to, or None: nothing new, no
    internet, or this clone has work of its own that an update could touch."""
    try:
        if _git(root, "branch", "--show-current").stdout.strip() != "main":
            return None
        if _git(root, "status", "--porcelain", "--untracked-files=no").stdout.strip():
            return None  # uncommitted changes: leave them alone
        remote = _git(root, "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=2",
                      "ls-remote", "origin", "refs/heads/main", timeout=CHECK_TIMEOUT)
        if remote.returncode != 0 or not remote.stdout.strip():
            return None
        latest = remote.stdout.split()[0]
        here = _git(root, "rev-parse", "HEAD").stdout.strip()
        if latest == here:
            return None
        known = _git(root, "cat-file", "-e", f"{latest}^{{commit}}").returncode == 0
        if known and _git(root, "merge-base", "--is-ancestor", latest, "HEAD").returncode == 0:
            return None  # this clone is ahead of GitHub: our own work, not an update
        if _git(root, "rev-list", "--count", "@{u}..HEAD").stdout.strip() not in ("", "0"):
            return None  # commits here that GitHub doesn't have
        return latest
    except (OSError, subprocess.TimeoutExpired):
        return None


class Bar:
    """A one-line progress bar in the accent colour, redrawn in place."""

    def __init__(self, out, stream=None):
        self.out = out
        self.stream = stream or sys.stdout
        self.shown = -1.0

    def show(self, share: float, what: str) -> None:
        share = max(self.shown, min(1.0, share))  # it never goes backwards
        self.shown = share
        filled = round(share * BAR)
        bar = self.out.accent("━" * filled) + self.out.dim("─" * (BAR - filled))
        line = f"  {bar}  {self.out.bold(f'{share * 100:3.0f}%')}  {self.out.dim(what)}"
        print(f"\r\033[K{line}" if self.out.on else line, end="" if self.out.on else "\n",
              file=self.stream, flush=True)

    def done(self) -> None:
        if self.out.on:
            print("\r\033[K", end="", file=self.stream, flush=True)


def _fetch(root: Path, bar: Bar) -> bool:
    """Download what's new (the first 60% of the bar), following git's own progress."""
    proc = subprocess.Popen(["git", "-C", str(root), "fetch", "--progress", "origin", "main"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                            env={**os.environ, **QUIET})
    stages = {"Counting objects": (0.0, 0.1), "Compressing objects": (0.1, 0.2),
              "Receiving objects": (0.2, 0.5), "Resolving deltas": (0.5, 0.6)}
    buffer = b""
    assert proc.stderr is not None
    while True:
        chunk = proc.stderr.read1(256) if hasattr(proc.stderr, "read1") else proc.stderr.read(256)
        if not chunk:
            break
        buffer += chunk
        *lines, buffer = re.split(rb"[\r\n]", buffer)
        for raw in lines:
            text = raw.decode(errors="replace")
            for stage, (start, end) in stages.items():
                found = re.search(rf"{stage}:\s+(\d+)%", text)
                if found:
                    bar.show(start + (end - start) * int(found.group(1)) / 100, "downloading")
    return proc.wait() == 0


def _needs_install(root: Path, before: str) -> bool:
    """Whether the update changed what pip installs (the project file)."""
    return bool(_git(root, "diff", "--name-only", before, "HEAD", "--", "pyproject.toml").stdout.strip())


def _install(root: Path, bar: Bar) -> bool:
    """pip install the updated project (60-95% of the bar, a step per package it reports)."""
    proc = subprocess.Popen([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-e", str(root)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    share = 0.6
    assert proc.stdout is not None
    for line in proc.stdout:
        if line.startswith(("Collecting", "Downloading", "Installing", "Building", "Successfully")):
            share = min(0.95, share + (0.95 - share) * 0.15)
            bar.show(share, "installing")
    return proc.wait() == 0


def _version(root: Path) -> str:
    found = re.search(r'^version\s*=\s*"([^"]+)"', (root / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    return found.group(1) if found else "?"


def _whats_new(root: Path, before: str, limit: int = 3) -> list[str]:
    """Short lines on what changed: each merged pull request's title, newest first."""
    log = _git(root, "log", "--first-parent", "--format=%s%x1f%b%x1e", f"{before}..HEAD").stdout
    lines = []
    for entry in log.split("\x1e"):
        if not entry.strip():
            continue
        subject, _, body = entry.strip().partition("\x1f")
        title = next((b.strip() for b in body.splitlines() if b.strip()), "") if subject.startswith("Merge pull request") else subject
        if title:
            lines.append(title)
    return lines[:limit]


def check(out, stream=None) -> bool:
    """After the home screen: install an update from GitHub if there is one.
    Silent unless something was installed (or failed half way). Never raises."""
    if os.environ.get("UTOPIA_UPDATE", "").lower() in ("off", "0", "no", "false"):
        return False
    stream = stream or sys.stdout
    root = repo()
    if root is None or not hasattr(stream, "isatty") or not stream.isatty():
        return False
    latest = waiting(root)
    if latest is None:
        return False
    before = _git(root, "rev-parse", "HEAD").stdout.strip()
    old_version = _version(root)
    print(file=stream)
    bar = Bar(out, stream)
    bar.show(0.0, "update found: downloading")
    try:
        ok = _fetch(root, bar)
        if ok:
            bar.show(0.6, "applying")
            ok = _git(root, "merge", "--ff-only", "FETCH_HEAD").returncode == 0
        if ok and _needs_install(root, before):
            ok = _install(root, bar)
        if ok:
            bar.show(1.0, "done")
    except (OSError, subprocess.SubprocessError):
        ok = False
    bar.done()
    if not ok:
        print(out.warn("  ! ") + out.dim("An update didn't finish. utopia.lab still works; it'll try again next time."),
              file=stream)
        return False
    new_version = _version(root)
    label = new_version if new_version != old_version else f"{new_version} ({latest[:7]})"
    print(f"  {out.good('✓')} {out.bold('Updated to ' + label)}", file=stream)
    for line in _whats_new(root, before):
        print(f"    {out.dim('·')} {line}", file=stream)
    return True

"""Updating from GitHub (update.py), with throwaway git repos standing in for GitHub."""

import io
import subprocess
from pathlib import Path

import pytest

from utopialab import update
from utopialab.style import Ink


def git(where: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(where), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repos(tmp_path):
    """(github, here, other): a bare 'GitHub', the user's clone, and another clone to push from."""
    seed = tmp_path / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    git(seed, "config", "user.email", "t@example.com")
    git(seed, "config", "user.name", "t")
    (seed / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "0.1.0"\n')
    (seed / "a.txt").write_text("one\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "first")
    github = tmp_path / "github.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(seed), str(github)], check=True)
    here, other = tmp_path / "here", tmp_path / "other"
    for clone in (here, other):
        subprocess.run(["git", "clone", "-q", str(github), str(clone)], check=True)
        git(clone, "config", "user.email", "t@example.com")
        git(clone, "config", "user.name", "t")
    return github, here, other


def merge_a_pull_request(other: Path, title: str) -> None:
    git(other, "checkout", "-q", "-b", "feature")
    (other / "a.txt").write_text("two\n")
    git(other, "commit", "-q", "-am", "work")
    git(other, "checkout", "-q", "main")
    git(other, "merge", "-q", "--no-ff", "feature", "-m", f"Merge pull request #1 from someone/feature\n\n{title}")
    git(other, "push", "-q", "origin", "main")


class Tty(io.StringIO):
    def isatty(self):
        return True


def test_nothing_new_says_nothing(repos, monkeypatch):
    _, here, _ = repos
    monkeypatch.setattr(update, "repo", lambda: here)
    stream = Tty()
    assert update.waiting(here) is None
    assert update.check(Ink(False), stream) is False
    assert stream.getvalue() == ""


def test_an_update_installs_with_a_bar_and_says_what_changed(repos, monkeypatch):
    _, here, other = repos
    merge_a_pull_request(other, "Better 808 notes")
    monkeypatch.setattr(update, "repo", lambda: here)
    assert update.waiting(here) == git(other, "rev-parse", "HEAD")
    stream = Tty()
    assert update.check(Ink(False), stream) is True
    assert (here / "a.txt").read_text() == "two\n"  # installed
    shown = stream.getvalue()
    assert "100%" in shown and "Updated to 0.1.0" in shown and "Better 808 notes" in shown


def test_work_in_progress_is_never_touched(repos, monkeypatch):
    _, here, other = repos
    merge_a_pull_request(other, "Better 808 notes")
    monkeypatch.setattr(update, "repo", lambda: here)
    (here / "a.txt").write_text("my edit\n")  # uncommitted
    assert update.waiting(here) is None
    git(here, "checkout", "-q", "--", "a.txt")
    git(here, "checkout", "-q", "-b", "my-branch")  # not on main
    assert update.waiting(here) is None
    git(here, "checkout", "-q", "main")
    (here / "b.txt").write_text("mine\n")  # a commit of its own GitHub doesn't have
    git(here, "add", "b.txt")
    git(here, "commit", "-q", "-m", "mine")
    assert update.waiting(here) is None


def test_no_internet_gives_up_quietly(repos, monkeypatch):
    _, here, _ = repos
    git(here, "remote", "set-url", "origin", str(here.parent / "nowhere.git"))
    monkeypatch.setattr(update, "repo", lambda: here)
    stream = Tty()
    assert update.check(Ink(False), stream) is False and stream.getvalue() == ""


def test_off_switch(repos, monkeypatch):
    _, here, other = repos
    merge_a_pull_request(other, "Better 808 notes")
    monkeypatch.setattr(update, "repo", lambda: here)
    monkeypatch.setenv("UTOPIA_UPDATE", "off")
    assert update.check(Ink(False), Tty()) is False

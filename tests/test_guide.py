"""`utopia guide`: the plain-words handbook (handbook.md)."""
import re

import pytest

from utopialab import cli


def _commands(capsys) -> set[str]:
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    text = capsys.readouterr().out
    return set(re.findall(r"^    (\w+)\s", text, re.M))


def test_the_guide_lists_its_chapters(capsys):
    assert cli.main(["guide"]) == 0
    text = capsys.readouterr().out
    for word in ("start", "analyze", "auto", "sample", "change", "help"):
        assert f"utopia guide {word}" in text


def test_a_chapter_opens_by_number_or_word(capsys):
    assert cli.main(["guide", "sample"]) == 0
    by_word = capsys.readouterr().out
    assert cli.main(["guide", "5"]) == 0
    assert capsys.readouterr().out == by_word
    assert "Make a Vital sound" in by_word and "utopia guide 6" in by_word


def test_an_unknown_chapter_says_so(capsys):
    assert cli.main(["guide", "nope"]) == 1
    assert "no chapter" in capsys.readouterr().err


def test_every_command_is_in_the_guide(capsys):
    commands = _commands(capsys)
    assert {"analyze", "sample", "guide"} <= commands
    whole = "\n".join(body for _, _, body in cli.handbook())
    missing = [c for c in commands if f"utopia {c}" not in whole]
    assert not missing, f"add these to handbook.md: {missing}"


def test_the_sample_options_it_teaches_are_real(capsys):
    with pytest.raises(SystemExit):
        cli.main(["sample", "--help"])
    options = capsys.readouterr().out
    whole = "\n".join(body for _, _, body in cli.handbook())
    for flag in set(re.findall(r"utopia sample \S+ ((?:--\w+ ?)+)", whole)):
        for f in re.findall(r"--\w+", flag):
            assert f in options

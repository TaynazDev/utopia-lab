from utopialab import music


def test_note_names_use_middle_c_as_c4():
    assert music.note_name(60) == "C4"
    assert music.note_name(29) == "F1"
    assert music.note_name(56, flats=True) == "A♭3"
    assert music.note_name(56) == "G♯3"


def test_key_names_relatives_and_camelot():
    assert music.key_name(5, "minor") == "F minor"
    assert music.key_name(*music.relative_key(5, "minor")) == "A♭ major"
    assert music.key_name(*music.relative_key(0, "major")) == "A minor"
    expected = {(9, "minor"): "8A", (5, "minor"): "4A", (8, "minor"): "1A",
                (0, "major"): "8B", (8, "major"): "4B", (11, "major"): "1B"}
    for (pc, mode), code in expected.items():
        assert music.camelot(pc, mode) == code


def test_scale_membership():
    assert music.in_key(29, 5, "minor")  # F in F minor
    assert music.in_key(32, 5, "minor")  # A♭ in F minor
    assert not music.in_key(33, 5, "minor")  # A natural isn't


def test_lengths_in_beats():
    assert music.beats_text(0.25) == "¼ beat"
    assert music.beats_text(0.5) == "½ beat"
    assert music.beats_text(1.0) == "1 beat"
    assert music.beats_text(1.5) == "1½ beats"
    assert music.beats_text(0.9) == "1 beat"


def test_no_minus_zero_seconds():
    from utopialab.report import _seconds

    assert _seconds(-0.0) == "0.00"
    assert _seconds(-0.004) == "0.00"
    assert _seconds(-0.3) == "-0.30"

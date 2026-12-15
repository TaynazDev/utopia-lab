"""The separation networks (nets/run.py), when their weights are downloaded.

On the test song and beats in the commit that added them, this runner matched
audio-separator's output to 67-78 dB on every stem with sound in it.
"""

import numpy as np
import pytest

from utopialab import example, stems
from utopialab.audio import Audio
from utopialab.nets import run

pytestmark = pytest.mark.slow


@pytest.mark.parametrize("name", list(run.MODELS))
def test_split_adds_back_up_and_finds_the_parts(name):
    if not run.downloaded(name):
        pytest.skip(f"{name} isn't downloaded")
    track = example.make()
    assert track.sr == run.SR
    mix = track.mix[:, : track.sr * 12]
    device = stems.pick_device("auto")
    out = run.separate(run.load(name, device), name, mix, device)
    assert set(out) == set(run.MODELS[name].stems)
    total = sum(out.values())
    assert total.shape == mix.shape
    if name == "bs-roformer-sw":
        # The stems add up to the song, and the example's 808 lands in the bass stem.
        err = np.sum((total - mix) ** 2) / np.sum(mix ** 2)
        assert err < 0.05
        share = stems.energy_share({k: Audio(v, run.SR) for k, v in out.items()})
        assert share["bass"] > share["vocals"] and share["drums"] > share["vocals"]


def test_save_clears_extra_stems_left_from_before(tmp_path):
    a = Audio(np.zeros((2, 100), dtype=np.float32), 44100)
    stems.save({"drums": a, "piano": a}, tmp_path)
    assert (tmp_path / "piano.wav").is_file()
    stems.save({"drums": a}, tmp_path)
    assert not (tmp_path / "piano.wav").exists()

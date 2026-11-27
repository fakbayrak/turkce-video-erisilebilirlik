import numpy as np
import pytest

from tvacc.audio_events import WHITELIST, class_indices, merge_events

TH = {"gülme": 0.3, "müzik": 0.5}


def test_merge_gap_and_threshold():
    g = np.array([0, .9, .8, 0, .7, 0, 0, 0, 0, .9])  # 1-2 ile 4 arası 0,5 sn boşluk -> birleşir
    ev = merge_events({"gülme": g}, TH)
    assert ev[0] == {"start": 0.5, "end": 3.0, "label": "gülme", "score": 0.9}
    assert ev[1]["start"] == 4.5 and ev[1]["end"] == 5.5


def test_sorted_and_min_len():
    ev = merge_events({"müzik": np.array([.6, .6]), "gülme": np.array([0, 0, .4])}, TH)
    assert [e["label"] for e in ev] == ["müzik", "gülme"]
    assert merge_events({"gülme": np.array([.1, .2])}, TH) == []


def test_class_indices_unknown_raises():
    fake = {str(i): n for i, n in enumerate(n for v, _ in WHITELIST.values() for n in v)}
    assert len(class_indices(fake)) == len(WHITELIST)
    fake.pop("0")
    with pytest.raises(KeyError):
        class_indices(fake)

import sys

sys.path.insert(0, "scripts")
from eval_asr_sounds import error_rates, lev, match, norm  # noqa: E402


def test_norm_turkish_and_punct():
    assert norm("IŞIK, İyi [Kürtçe] Değil!") == ["ışık", "iyi", "değil"]


def test_wer_cer():
    assert lev(["a", "b", "c"], ["a", "c"]) == 1
    r = error_rates([("Ne oldu lan?", "ne oldu")])
    assert r["wer"] == round(1 / 3, 4) and r["n_seg"] == 1


def test_sound_match():
    g = [{"label": "kapı", "start": 5, "end": 8}]
    p = [{"label": "kapı", "start": 6, "end": 7}, {"label": "müzik", "start": 0, "end": 1}]
    tp, fp, fn, _ = match(p, g)
    assert (tp, fp, fn) == (1, 1, 0)

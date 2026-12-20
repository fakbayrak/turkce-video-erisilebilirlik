import json

import pytest

from tvacc import m3_baselines
from tvacc.gaps import count_syllables


def test_measure_tts_fit_fits_at_1x(monkeypatch, tmp_path):
    calls = []

    def fake_synth(text, out_wav, engine="edge", voice="kadin", rate=1.0):
        calls.append((text, rate, engine, voice))
        return 2.0

    monkeypatch.setattr(m3_baselines, "synthesize", fake_synth)
    res = m3_baselines.measure_tts_fit("Çocuk koşar.", 2.5, tmp_path / "a.wav")
    assert len(calls) == 1
    assert calls[0][1] == 1.0
    assert res["dur_1x"] == 2.0
    assert res["dur_final"] == 2.0
    assert res["applied_rate"] == 1.0
    assert res["needed_rate"] == pytest.approx(0.8)
    assert res["fits_1x"] is True
    assert res["fits_fast"] is True
    assert res["skipped"] is None


def test_measure_tts_fit_speeds_up_in_5pct_steps(monkeypatch, tmp_path):
    calls = []

    def fake_synth(text, out_wav, engine="edge", voice="kadin", rate=1.0):
        calls.append(rate)
        return 2.22 / rate  # needed = 1.11 -> ceil(1.11*20)/20 = 1.15

    monkeypatch.setattr(m3_baselines, "synthesize", fake_synth)
    res = m3_baselines.measure_tts_fit("Adam kapıyı açıyor.", 2.0, tmp_path / "b.wav")
    assert calls == [1.0, 1.15]
    assert res["applied_rate"] == pytest.approx(1.15)
    assert res["needed_rate"] == pytest.approx(1.11)
    assert res["fits_1x"] is False
    assert res["fits_fast"] is True


def test_measure_tts_fit_caps_at_max_rate_and_overflows(monkeypatch, tmp_path):
    calls = []

    def fake_synth(text, out_wav, engine="edge", voice="kadin", rate=1.0):
        calls.append(rate)
        return 3.0 / rate  # 1.2x ile 2.5 > 2.0

    monkeypatch.setattr(m3_baselines, "synthesize", fake_synth)
    res = m3_baselines.measure_tts_fit("Uzun bir cümle.", 2.0, tmp_path / "c.wav", max_rate=1.2)
    assert calls == [1.0, 1.2]
    assert res["applied_rate"] == pytest.approx(1.2)
    assert res["dur_1x"] == pytest.approx(3.0)
    assert res["dur_final"] == pytest.approx(2.5)
    assert res["fits_1x"] is False
    assert res["fits_fast"] is False


def test_measure_tts_fit_no_second_call_when_max_rate_is_1(monkeypatch, tmp_path):
    calls = []

    def fake_synth(text, out_wav, engine="edge", voice="kadin", rate=1.0):
        calls.append(rate)
        return 2.5

    monkeypatch.setattr(m3_baselines, "synthesize", fake_synth)
    res = m3_baselines.measure_tts_fit("Deneme cümlesi.", 2.0, tmp_path / "d.wav", max_rate=1.0)
    assert calls == [1.0]
    assert res["applied_rate"] == 1.0
    assert res["dur_final"] == 2.5
    assert res["fits_1x"] is False
    assert res["fits_fast"] is False


def test_tts_only_fit_edge_cases(monkeypatch, tmp_path):
    monkeypatch.setattr(m3_baselines, "synthesize", lambda *a, **k: pytest.fail("çağrılmamalı"))

    empty = m3_baselines.tts_only_fit("   ", 2.0, tmp_path / "e.wav")
    assert empty["text"] == ""
    assert empty["dur_1x"] == 0.0
    assert empty["dur_final"] == 0.0
    assert empty["fits"] is True
    assert empty["skipped"] == "betimleme yok"

    no_time = m3_baselines.tts_only_fit("Adam yürür.", 0.0, tmp_path / "f.wav")
    assert no_time["fits"] is False
    assert no_time["fits_1x"] is False
    assert no_time["fits_fast"] is False
    assert no_time["needed_rate"] is None
    assert no_time["skipped"] == "avail_sec <= 0"


def test_tts_only_fit_preserves_original_text(monkeypatch, tmp_path):
    monkeypatch.setattr(m3_baselines, "synthesize", lambda text, out_wav, engine="edge", voice="kadin", rate=1.0: 1.8 / rate)
    desc = "Adam pencereden dışarı bakıyor."
    res = m3_baselines.tts_only_fit(desc, 1.5, tmp_path / "g.wav")
    assert res["text"] == desc
    assert res["original"] == desc
    assert res["syl"] == count_syllables(desc)
    assert res["applied_rate"] == pytest.approx(1.2)
    assert res["fits"] is True


def test_llm_best_of_n_picks_longest_fitting(monkeypatch):
    desc = "Küçük çocuk, taş duvarın üzerinden yavaşça başını kaldırıp arkasına bakıyor."
    max_syl = 12
    cands = [
        "Çocuk kalkar.",  # çok kısa
        "Çocuk başını kaldırıp bakıyor.",  # 11 hece (sığan en uzun)
        "Çocuk duvardan bakar.",  # 7 hece
        "Küçük çocuk duvardan başını kaldırıp arkaya bakıyor.",  # taşar
        "  ",  # boş elenir
    ]
    calls = []

    def fake_chat(provider, messages, model=None, json_mode=False):
        calls.append((provider, json_mode))
        return json.dumps({"adaylar": cands}, ensure_ascii=False)

    monkeypatch.setattr(m3_baselines, "chat", fake_chat)
    res = m3_baselines.llm_best_of_n(desc, max_syl, n=5)
    assert calls == [("deepseek", True)]
    assert res["fits"] is True
    assert res["text"] == "Çocuk başını kaldırıp bakıyor."
    assert res["syl"] == count_syllables(res["text"]) <= max_syl
    assert res["n_valid_fitting"] == 3
    assert res["attempts"] == 1
    assert res["original_syl"] == count_syllables(desc)
    assert len(res["candidates"]) == 4


def test_llm_best_of_n_picks_shortest_when_none_fit(monkeypatch):
    desc = "Uzun bir eylem dizisi burada anlatılıyor ve kapıdan içeri girip bekliyor."
    max_syl = 5
    cands = [
        "Adam kapıdan içeri girer.",  # 10 hece
        "Adam içeri girer.",  # 7 hece
        "Kapıdan giriyor.",  # 6 hece (en kısa, yine de sığmıyor)
    ]
    monkeypatch.setattr(m3_baselines, "chat", lambda *a, **k: json.dumps({"adaylar": cands}, ensure_ascii=False))
    res = m3_baselines.llm_best_of_n(desc, max_syl, n=3)
    assert res["fits"] is False
    assert res["n_valid_fitting"] == 0
    assert res["text"] == "Kapıdan giriyor."
    assert res["syl"] == count_syllables("Kapıdan giriyor.") > max_syl


def test_llm_best_of_n_skips_llm_when_not_needed(monkeypatch):
    monkeypatch.setattr(m3_baselines, "chat", lambda *a, **k: pytest.fail("LLM çağrılmamalı"))

    r_empty = m3_baselines.llm_best_of_n("", 10)
    assert r_empty["text"] == "" and r_empty["fits"] is True and r_empty["attempts"] == 0
    assert r_empty["skipped"] == "betimleme yok"

    r_small = m3_baselines.llm_best_of_n("Adam yürür.", 3)
    assert r_small["text"] == "" and r_small["fits"] is True and r_small["attempts"] == 0
    assert r_small["skipped"] == "kapasite < 4"

    desc = "Adam yürür."
    r_fit = m3_baselines.llm_best_of_n(desc, 10)
    assert r_fit["text"] == desc and r_fit["fits"] is True and r_fit["attempts"] == 0
    assert r_fit["n_valid_fitting"] == 1
    assert r_fit["skipped"] is None


@pytest.mark.parametrize(
    "bad_raw",
    [
        "bu geçerli json değil",
        "{}",
        json.dumps({"adaylar": "liste değil"}),
        json.dumps({"adaylar": [None, 123, "", "   "]}),
    ],
)
def test_llm_best_of_n_handles_malformed_json(monkeypatch, bad_raw):
    monkeypatch.setattr(m3_baselines, "chat", lambda *a, **k: bad_raw)
    res = m3_baselines.llm_best_of_n("Küçük çocuk duvarın üstünden bakıp sağa döner.", max_syl=8, n=5)
    assert res["text"] == ""
    assert res["syl"] == 0
    assert res["fits"] is False
    assert res["candidates"] == []
    assert res["n_valid_fitting"] == 0
    assert res["attempts"] == 1


def test_llm_best_of_n_invalid_n():
    with pytest.raises(ValueError):
        m3_baselines.llm_best_of_n("Adam yürür.", 4, n=0)

import json

from tvacc import two_stage as ts

SEG = [{"start": 12.0, "end": 14.0, "speaker": "SPEAKER_00", "text": "Baba gel"},
       {"start": 60.0, "end": 62.0, "speaker": "SPEAKER_01", "text": "Tamam"}]
GAP = [{"id": 0, "start": 70.0, "end": 76.0, "duration": 6.0}]
LOG = {"kisiler": {"K1": "adam"}, "olaylar": [{"t": 71.0, "olay": "K1 kapıyı açıyor", "kisiler": ["K1"]}]}


def run(monkeypatch, **kw):
    sent = []
    monkeypatch.setattr(ts, "chat", lambda p, m, **k: sent.append(m) or json.dumps({"metin": "Adam kapıyı açıyor", "t": 71.0}))
    ts.write_descriptions(LOG, SEG, GAP, **kw)
    return sent[0][0]["content"], sent[0][1]["content"]


def test_yakin_default_and_window(monkeypatch):
    s0, u0 = run(monkeypatch)
    s1, u1 = run(monkeypatch, context="yakin")
    assert (s0, u0) == (s1, u1) and s0 == ts.WRITE_PROMPT
    assert "SPEAKER_01: Tamam" in u0 and "Baba gel" not in u0  # yakın pencere 50-86 sn


def test_context_changes_prompt(monkeypatch):
    _, yok = run(monkeypatch, context="yok")
    _, gen = run(monkeypatch, context="genis")
    assert "Tamam" not in yok and "Baba" not in yok and "(verilmedi)" in yok
    assert "Tamam" in gen and "Baba gel" in gen  # pencere 10-96 sn


def test_named_dialogue_and_rule(monkeypatch):
    segs = ts.name_segments(SEG, {"SPEAKER_00": "Haluk"})
    assert ts._dialogue(segs, 10, 15) == "[12.0-14.0] Haluk: Baba gel"
    assert ts._dialogue(ts.name_segments(SEG, {}), 10, 15).endswith("SPEAKER_00: Baba gel")
    s, _ = run(monkeypatch, named=True)
    assert "Karakter adı yazma" not in s and "ADIYLA" in s
    assert run(monkeypatch)[0] == ts.WRITE_PROMPT

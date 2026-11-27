import json

from tvacc import evaluate

EVENTS = [{"id": "E1", "text": "a", "importance": "yuksek"}, {"id": "E2", "text": "b"}]
ADS = [{"id": "A1", "at": 1.0, "text": "x"}]


def _run(monkeypatch, olaylar):
    monkeypatch.setattr(evaluate, "chat", lambda *a, **k: json.dumps({"olaylar": olaylar}))
    return evaluate.event_recall(EVENTS, ADS)


def test_normal(monkeypatch):
    r = _run(monkeypatch, [{"id": "E1", "durum": "tam"}, {"id": "E2", "durum": "kismi"}])
    assert r["score"] == 0.75 and r["score_high"] == 1.0


def test_fabricated_id_ignored(monkeypatch):
    r = _run(monkeypatch, [{"id": "E1", "durum": "tam"}, {"id": "E99", "durum": "tam"}])
    assert r["score"] == 0.5 and len(r["items"]) == 2


def test_duplicate_id_capped(monkeypatch):
    r = _run(monkeypatch, [{"id": "E1", "durum": "kismi"}, {"id": "E1", "durum": "tam"},
                           {"id": "E1", "durum": "tam"}, {"id": "E2", "durum": "tam"}])
    assert r["score"] == 1.0 and r["score_high"] == 1.0


def test_id_case_and_junk_items(monkeypatch):
    r = _run(monkeypatch, [{"id": "e1 ", "durum": "tam"}, "bozuk", {"id": "E2", "durum": "tam"}])
    assert r["score"] == 1.0

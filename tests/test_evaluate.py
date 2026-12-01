import json

from tvacc import evaluate

EVENTS = [{"id": "E1", "text": "a", "importance": "yuksek"}, {"id": "E2", "text": "b"}]
ADS = [{"id": "A1", "at": 1.0, "text": "x"}]


def _run(monkeypatch, olaylar):
    monkeypatch.setattr(evaluate, "chat", lambda *a, **k: json.dumps({"olaylar": olaylar}))
    return evaluate.event_recall(EVENTS, ADS, "qwen")


def test_claude_cache_and_parse(monkeypatch, tmp_path):
    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    calls = []

    def fake(cmd, **k):
        calls.append(1)
        out = json.dumps({"result": "```json\n" + json.dumps({"olaylar": [{"id": "E1", "durum": "tam"}]}) + "\n```"})
        return type("P", (), {"stdout": out})()

    monkeypatch.setattr(evaluate.subprocess, "run", fake)
    r = evaluate.event_recall(EVENTS, ADS)
    r2 = evaluate.event_recall(EVENTS, ADS)
    assert r["score"] == 0.5 and r2 == r and len(calls) == 1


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

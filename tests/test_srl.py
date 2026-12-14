import json

from tvacc import srl


def test_parse_ve_eksik_cumle():
    txt = "```json\n" + json.dumps({"cumleler": [{"i": 1, "cerceveler": [{"yuklem": "gitmek", "olumsuz": 1, "x": 5}]}]}) + "\n```"
    out = srl.parse_response(txt, 2)
    assert out[0] == []
    assert out[1][0]["yuklem"] == "gitmek" and out[1][0]["olumsuz"] is True and "x" not in out[1][0]
    assert srl.parse_response("bozuk", 2) == [[], []]


def test_dusuk_ozne_tasima():
    f = srl.parse_response(json.dumps({"cumleler": [
        {"i": 0, "cerceveler": [{"yuklem": "açmak", "ozne": "Adam"}]},
        {"i": 1, "cerceveler": [{"yuklem": "girmek", "ozne": None, "ozne_dusuk": True}]},
        {"i": 2, "cerceveler": [{"yuklem": "bakmak", "ozne": "Kadın"}]}]}), 3)
    srl.carry_subjects(f)
    assert f[1][0]["ozne"] == "Adam" and f[2][0]["ozne"] == "Kadın"


def test_extract_sahte_llm(monkeypatch):
    yanit = json.dumps({"cumleler": [{"i": 0, "cerceveler": [{"yuklem": "gelmek", "ozne": "Kız"}]},
                                      {"i": 1, "cerceveler": [{"yuklem": "oturmak", "ozne_dusuk": True}]}]})
    monkeypatch.setattr(srl, "chat", lambda *a, **k: yanit)
    r = srl.extract(["Kız geliyor.", "Oturuyor."])
    assert r[1]["cerceveler"][0]["ozne"] == "Kız"


def test_edilgen_tasinmaz_ve_yazili_ozne(monkeypatch):
    f = srl.parse_response(json.dumps({"cumleler": [
        {"i": 0, "cerceveler": [{"yuklem": "yemek", "ozne": "Adam"}]},
        {"i": 1, "cerceveler": [{"yuklem": "eklemek", "ozne_dusuk": True, "edilgen": True}]},
        {"i": 2, "cerceveler": [{"yuklem": "bakmak", "ozne": "Kız", "ozne_dusuk": True}]}]}), 3)
    srl.carry_subjects(f)
    assert f[1][0]["ozne"] is None and f[1][0]["ozne_dusuk"] is False

    monkeypatch.setattr(srl, "chat", lambda *a, **k: json.dumps({"cumleler": [
        {"i": 0, "cerceveler": [{"yuklem": "bakmak", "ozne": "Kız", "ozne_dusuk": True}]}]}))
    assert srl.extract(["Kız bakıyor."])[0]["cerceveler"][0]["ozne_dusuk"] is False

from tvacc.panel import build_prompt, parse_response

OK = ('```json\n{"A": {"Doğruluk": 5, "Önem": 4, "Anlaşılırlık": 5, "Zamanlama": 5}, '
      '"B": {"Doğruluk": 2.5, "Önem": "3", "Anlaşılırlık": 7, "Zamanlama": 4.0}, '
      '"C": {"Önem": 1, "Doğruluk": 3}, "en_iyi": "a"}\n```')


def test_parse_validates_values():
    r = parse_response(OK, ["A", "B", "C"])
    assert r["A"] == {"Doğruluk": 5, "Önem": 4, "Anlaşılırlık": 5, "Zamanlama": 5}
    assert r["B"] == {"Doğruluk": None, "Önem": None, "Anlaşılırlık": None, "Zamanlama": 4}
    assert r["C"]["Önem"] == 1 and r["C"]["Zamanlama"] is None
    assert r["en_iyi"] == "A"


def test_empty_description_keeps_only_onem():
    r = parse_response(OK, ["A", "B", "C"], empty={"A"})
    assert r["A"] == {"Doğruluk": None, "Önem": 4, "Anlaşılırlık": None, "Zamanlama": None}


def test_unparseable_and_bad_best():
    assert parse_response("özür dilerim", ["A"]) == {}
    assert parse_response('{"A": {}, "en_iyi": "Z"}', ["A"])["en_iyi"] is None


def test_prompt_hides_system_and_marks_empty():
    p = build_prompt(1, 2.5, {"A": "Adam yürüyor.", "B": ""})
    assert "A: Adam yürüyor." in p and "B: (boş)" in p

from tvacc import omni


def test_parse_serbest_ve_kod_blogu():
    txt = '```json\n[{"start": "0:05", "end": 8.5, "text": "Adam geliyor."}, {"start": 9, "end": 3, "text": "x"}, {"text": ""}]\n```'
    items, bad = omni.parse_items(txt, "serbest")
    assert items == [{"start": 5.0, "end": 8.5, "text": "Adam geliyor."}] and bad == 2


def test_parse_bosluklu_sarmalayici_ve_bos():
    items, bad = omni.parse_items('{"x": [{"gap_id": "3", "text": "Kapı açılıyor."}]}', "bosluklu")
    assert items == [{"gap_id": 3, "text": "Kapı açılıyor."}] and bad == 0
    assert omni.parse_items("özür dilerim", "bosluklu") == ([], 1)
    assert omni.parse_items("", "serbest") == ([], 1)


def test_chunk_plan_ve_kaydirma():
    assert omni.chunk_plan(90) == [(0.0, 90.0)]
    assert omni.chunk_plan(180) == [(0.0, 90.0), (90.0, 180.0)]
    assert all(e - s <= 150 for s, e in omni.chunk_plan(400))
    assert omni.shift([{"start": 1.0, "end": 2.0, "text": "a"}], 90) == [{"start": 91.0, "end": 92.0, "text": "a"}]
    g = omni.chunk_gaps([{"id": 1, "start": 10, "end": 20}, {"id": 2, "start": 85, "end": 95}, {"id": 3, "start": 100, "end": 110}], 90, 180)
    assert g == [{"id": 3, "start": 10, "end": 20}]


def test_build_user():
    gaps = [{"id": 4, "start": 1.0, "end": 5.0, "limit": 12}]
    u = omni.build_user("bosluklu", gaps, (0, 90), [{"text": "Önceki."}])
    assert "gap_id 4" in u and "12 hece" in u and "Önceki." in u and "0-90" in u
    assert "start" in omni.build_user("serbest")


def test_maliyet_ve_olcum():
    assert abs(omni.cost_usd("gemini-3.1-pro-preview", 1_000_000, 100_000) - 3.2) < 1e-9
    assert abs(omni.cost_usd("qwen3.5-omni-plus", 1_000_000, 0, audio_tok=100_000) - (0.9 * 1.4 + 0.1 * 11)) < 1e-9
    ov, tot = omni.overlap_with_dialogue([{"start": 0, "end": 10, "text": "a"}], [{"start": 5, "end": 7}, {"start": 9, "end": 12}])
    assert (ov, tot) == (3.0, 10.0)
    assert omni.fit_rate([{"gap_id": 1, "text": "Adam gelir"}, {"gap_id": 1, "text": "Adam geliyor ve kapıyı açıyor"}],
                         [{"id": 1, "limit": 5}]) == (1, 2)

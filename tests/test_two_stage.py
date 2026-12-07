from tvacc.two_stage import CARRY_MAX, _line, drop_heard_subtitles, gap_events, target_syl, with_text


def test_screen_text_read_by_code_once():
    sub = [{"t": 1, "tur": "altyazi", "yazi": "Seni seviyorum!"}, {"t": 2, "olay": "x"}]
    assert with_text("Adam gidiyor.", sub, 30, set()) == "Yazı: Seni seviyorum. Adam gidiyor."
    assert with_text("Adam çocuğun omzuna dokunup gidiyor.", sub, 10, set()) == "Yazı: Seni seviyorum."
    assert with_text("Adam gidiyor.", sub[1:], 30, set()) == "Adam gidiyor."
    sign = [{"t": 1, "tur": "yazi", "yazi": "AFYON ŞAHİPATA İLKOKULU", "olay": "ilkokul tabelasında"}]
    seen = set()
    assert with_text("", sign, 30, seen) == "İlkokul tabelasında: Afyon Şahipata İlkokulu."
    assert with_text("Adam gidiyor.", sign, 30, seen) == "Adam gidiyor."  # ikinci kez okunmaz


def test_subtitle_dropped_only_when_dialogue_heard():
    segs = [{"start": 10.0, "end": 12.0}]
    evs = [{"t": 10.5, "t_bitis": 11.5, "tur": "altyazi", "yazi": "Gel"},  # duyuluyor -> atılır
           {"t": 30.0, "t_bitis": 32.0, "tur": "altyazi", "yazi": "Seni seviyorum"},  # sessiz -> kalır
           {"t": 13.0, "t_bitis": 13.0, "tur": "altyazi", "yazi": "Hiç"},  # konuşmadan hemen sonra -> atılır
           {"t": 11.0, "tur": "yazi", "yazi": "Okul"}, {"t": 11.0, "olay": "K1 yürüyor"}]
    assert [e.get("yazi", e.get("olay")) for e in drop_heard_subtitles(evs, segs)] == ["Seni seviyorum", "Okul", "K1 yürüyor"]
    assert _line({"t": 1, "tur": "yazi", "yazi": "Okul", "olay": "tabelada"}) == 'YAZI (tabelada): "Okul"'


def ev(*ts):
    return [{"t": t} for t in ts]


def gap(start, end):
    return {"start": start, "end": end}


def test_events_in_time_order_until_gap_end():
    assert gap_events(ev(3, 1, 2, 25), [gap(5, 20)]) == [[1, 2, 0]]


def test_no_event_repeated_across_gaps():
    assert gap_events(ev(1, 8, 15), [gap(0, 10), gap(12, 20)]) == [[0, 1], [2]]


def test_dialogue_events_carry_at_most_carry_max():
    # olay ilk boşluktan sonra, diyalog sırasında; ikinci boşluk CARRY_MAX içinde / dışında başlıyor
    assert gap_events(ev(3), [gap(0, 2), gap(3 + CARRY_MAX, 60)]) == [[], [0]]
    assert gap_events(ev(3), [gap(0, 2), gap(3.1 + CARRY_MAX, 60)]) == [[], []]


def test_target_syl():
    assert target_syl(30) == 21  # %70
    assert target_syl(10) == 8  # alt sınır
    assert target_syl(5) == 5  # kapasiteyi aşmaz


def test_empty_gap():
    assert gap_events(ev(50), [gap(5, 10)]) == [[]]


def test_plan_start_three_cases():
    from tvacc.two_stage import MIN_BUDGET, final_start, plan_start
    g = {"start": 100.0, "end": 108.0}
    assert plan_start(g, 100.2)[0] == 100.0  # olay boşluk başında
    s, b = plan_start(g, 103.0)  # ortada: olaydan 0,5 önce, bütçe kalan süreye göre
    assert s == 102.5 and 8 <= b <= plan_start(g, 100.2)[1]
    s, b = plan_start(g, 107.8)  # sonda: bütçe dar, en çok 1 sn öne alınır, boşluk başından önce değil
    assert abs(s - 106.3) < 1e-9 and b == 8
    assert plan_start(g, 99.0)[0] == 100.0
    assert final_start(g, 102.5, 8) == 102.5 and final_start(g, 107.0, 60) == 100.0  # sığmazsa öne alınır


def test_address_hints():
    from tvacc.two_stage import address_hints
    seg = [{"start": 21.3, "end": 22, "text": "Baba!"}, {"start": 40, "end": 41, "text": "Gel"}]
    assert "21.3 sn" in address_hints(seg, 0, 30) and "baba" in address_hints(seg, 0, 30).lower()
    assert address_hints(seg, 35, 50) == ""


def test_stage1_tag_separates_video_and_frames():
    from tvacc.two_stage import stage1_tag
    assert stage1_tag("video", "vertex").startswith("2v5-")
    assert stage1_tag("video", "vertex", dense=False).startswith("2v-")
    assert stage1_tag("frames", "vertex", "gemini-3.1-pro-preview") == "2a-gemini-3.1-pro-preview"


def test_critical_events_marked_and_get_full_budget():
    from tvacc.two_stage import gap_limit
    normal, crit = {"t": 1, "olay": "x", "onem": "normal"}, {"t": 2, "olay": "Adam bıçak çıkarıyor", "onem": "kritik"}
    assert _line(crit) == "[KRİTİK] Adam bıçak çıkarıyor" and _line(normal) == "x"
    assert gap_limit(30, [normal]) == target_syl(30) and gap_limit(30, [normal, crit]) == 30
    assert gap_limit(30, [{"t": 1, "olay": "x"}]) == target_syl(30)  # alan yoksa eski davranış

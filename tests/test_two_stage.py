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

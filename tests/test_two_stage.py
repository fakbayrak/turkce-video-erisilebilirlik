from tvacc.two_stage import CARRY_MAX, SMALL_PER_GAP, pack, select_events


def ev(*ts):
    return [{"t": t} for t in ts]


def gap(start, end, max_syl=9):
    return {"start": start, "end": end, "max_syl": max_syl}


def test_n_per_gap_formula():
    events, classes = ev(1, 2, 3, 4, 5), [1, 1, 1, 1, 1]
    for max_syl, n in [(0, 1), (8, 1), (9, 1), (18, 2), (27, 3), (90, 3)]:
        assert len(select_events(events, classes, [gap(10, 20, max_syl)])[0]) == n


def test_order_by_class_then_time_and_class0_skipped():
    events, classes = ev(1, 2, 3, 4), [3, 0, 1, 1]
    assert select_events(events, classes, [gap(10, 20, 27)]) == [[2, 3, 0]]


def test_event_after_gap_end_not_selected_and_no_duplicates():
    events, classes = ev(1, 15), [1, 1]
    plan = select_events(events, classes, [gap(5, 10), gap(12, 20)])
    assert plan == [[0], [1]]


def test_important_carries_over():
    events, classes = ev(1, 2), [1, 2]
    plan = select_events(events, classes, [gap(5, 6), gap(10, 20)])
    assert plan == [[0], [1]]


def test_carry_boundary():
    # olay t=0 sınıf 2; ilk boşlukta sınıf 1 olay yerini alır; ikinci boşluk start = 45 / 45.1
    events, classes = ev(0, 1), [2, 1]
    assert select_events(events, classes, [gap(1.5, 2), gap(CARRY_MAX, 60)])[1] == [0]
    assert select_events(events, classes, [gap(1.5, 2), gap(CARRY_MAX + 0.1, 60)])[1] == []


def test_class4_does_not_carry():
    events, classes = ev(1, 2), [1, 4]
    assert select_events(events, classes, [gap(5, 6), gap(10, 20)]) == [[0], []]


def test_small_events_added_only_when_important_fewer_than_n():
    events, classes = ev(1, 2, 3), [1, 4, 4]
    assert select_events(events, classes, [gap(10, 20, 18)]) == [[0, 1]]
    assert SMALL_PER_GAP == 1
    # önemli olay sayısı n'e ulaşınca küçük eklenmez
    assert select_events(ev(1, 2), [1, 4], [gap(10, 20, 9)]) == [[0]]


def test_empty_gap_gives_empty_pick():
    assert select_events(ev(50), [1], [gap(5, 10)]) == [[]]


def test_pack_fits_in_order():
    # "aaa"=3, "ee"=2 heceli
    assert pack(["aaa", "ee"], 5) == "aaa ee"
    assert pack(["aaa", "ee", "a"], 5) == "aaa ee"  # 3+2+1 > 5 -> sonuncu düşer
    assert pack(["aaa", "ee", "a"], 6) == "aaa ee a"


def test_pack_skips_nonfitting_later_sentence():
    assert pack(["aa", "eeeee", "o"], 4) == "aa o"


def test_pack_first_too_long_returns_only_first():
    assert pack(["aaaaaa", "a"], 3) == "aaaaaa"


def test_pack_empty_and_blank():
    assert pack([], 10) == ""
    assert pack(["", "   "], 10) == ""
    assert pack(["  ", " aa "], 10) == "aa"


def test_pack_exact_boundary():
    assert pack(["aaa", "ee"], 5) == "aaa ee"
    assert pack(["aaa", "ee"], 4) == "aaa"

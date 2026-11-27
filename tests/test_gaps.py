from tvacc import gaps
from tvacc.gaps import MAX_GAP, MIN_PART, capacity, split_long


def gap(start, end, cuts=()):
    d = end - start
    return {"id": 0, "start": start, "end": end, "duration": d, "scene_cuts": list(cuts),
            "capacity_syl": 0, "capacity_syl_fast": 0}


def test_short_gap_unchanged():
    out = split_long([gap(0, MAX_GAP)])
    assert len(out) == 1 and out[0]["lookback"] is True and "part" not in out[0]


def test_split_at_scene_cut():
    out = split_long([gap(0, 12, cuts=[6])])
    assert [(g["start"], g["end"]) for g in out] == [(0, 6), (6, 12)]


def test_no_part_shorter_than_min():
    out = split_long([gap(0, 12, cuts=[1.0, 11.5])])
    assert all(g["duration"] >= MIN_PART for g in out)


def test_cutless_long_gap_equal_slices_and_lookback_first_only():
    out = split_long([gap(0, 20)])
    assert len(out) == 3
    assert all(abs(g["duration"] - 20 / 3) < 0.01 for g in out)
    assert [g["lookback"] for g in out] == [True, False, False]
    assert out[0]["part"] == "1/3"


def test_ids_renumbered():
    out = split_long([gap(0, 3), gap(10, 30), gap(40, 42)])
    assert [g["id"] for g in out] == list(range(len(out)))


def test_capacity_fields_use_capacity_helper():
    out = split_long([gap(0, 20)])
    for g in out:
        assert g["capacity_syl"] == capacity(g["duration"], "", fast=False)
        assert g["capacity_syl_fast"] == capacity(g["duration"], "", fast=True)
    assert gaps._capacity_fields(4.15) == {"capacity_syl": 20, "capacity_syl_fast": 24}

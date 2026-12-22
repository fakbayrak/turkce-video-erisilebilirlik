from tvacc.naming_eval import face_counts, face_prf, gap_names, match_segment, prf, speaker_counts


def test_match_segment_overlap_and_threshold():
    segs = [{"start": 0, "end": 2}, {"start": 5, "end": 6}]
    assert match_segment({"start": 0.1, "end": 1.9}, segs) == 0
    assert match_segment({"start": 1.9, "end": 4.0}, segs) is None  # örtüşme kısa süreye göre çok az
    assert match_segment({"start": 3, "end": 4}, segs) is None


def test_speaker_counts_and_prf():
    c = speaker_counts([("A", "A"), ("A", "B"), ("A", None), ("DisSes", "A"), ("Belirsiz", "A")])
    assert c == {"n": 4, "named": 3, "correct": 1}
    m = prf(c)
    assert m["kapsam"] == 0.75 and abs(m["kesinlik"] - 1 / 3) < 1e-9 and m["duyarlilik"] == 0.25


def test_gap_faces():
    dets = [{"t": 1, "n": "A"}, {"t": 2, "n": "A"}, {"t": 2, "n": "B"}, {"t": 9, "n": "A"}]
    assert gap_names(dets, 0, 5, lambda d: d["n"]) == {"A"}
    c = face_counts([({"A", "C"}, {"A", "B"})])
    assert c == {"tp": 1, "fp": 1, "fn": 1} and face_prf(c)["f1"] == 0.5

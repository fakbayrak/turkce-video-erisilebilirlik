from tvacc.active_speaker import link_speakers, merge_names, turn_cluster
from tvacc.subtitles import build_cues


def _d(t, c, n=1):
    return [{"t": t, "cluster": c} for _ in range(n)]


def test_single_face_rule():
    dets = _d(1.0, 3) + _d(1.5, 3) + _d(2.0, 3)
    assert turn_cluster(dets, 1.0, 2.0) == 3
    # iki yuz varsa kural calismaz
    assert turn_cluster(_d(1.0, 3, 2) + _d(1.5, 3, 2) + _d(2.0, 3, 2), 1.0, 2.0) is None
    # tutarsiz kume
    assert turn_cluster(_d(1.0, 1) + _d(1.5, 2) + _d(2.0, 3), 1.0, 2.0) is None
    assert turn_cluster(_d(1.0, -1) + _d(1.5, -1), 1.0, 1.5) is None


def test_vote_majority():
    turns = [{"speaker": "A", "cluster": 1}] * 3 + [{"speaker": "A", "cluster": 2}] \
        + [{"speaker": "B", "cluster": 1}, {"speaker": "B", "cluster": 2}]
    links = link_speakers(turns)
    assert links["A"]["cluster"] == 1 and links["A"]["share"] == 0.75
    assert "B" not in links  # pay 0.5 < 0.6


def test_name_priority_conflict_and_transfer():
    links = {"A": {"cluster": 0, "guven": 0.7}, "B": {"cluster": 1, "guven": 0.6},
             "C": {"cluster": 2, "guven": 0.6}}
    names = {0: "Aslan", 1: "Belirsiz", 2: "Belirsiz"}
    dia = {"A": "Mehmet", "B": "Ayse", "C": None, "D": "Ali"}
    spk, cl, conf = merge_names(links, names, dia, ["A", "B", "C", "D"])
    assert spk["A"]["ad"] == "Aslan" and spk["A"]["kaynak"] == "foto"
    assert conf[0]["yuz_adi"] == "Aslan" and conf[0]["diyalog_adi"] == "Mehmet"
    assert spk["B"]["kaynak"] == "diyalog+yuz" and cl[1] == {"ad": "Ayse", "kaynak": "diyalog+yuz"}
    assert spk["C"]["ad"] is None
    assert spk["D"]["kaynak"] == "diyalog"


def _seg(s, e, w, spk):
    return {"start": s, "end": e, "speaker": spk,
            "words": [{"word": w, "start": s, "end": e, "speaker": spk}]}


def test_srt_names():
    segs = [_seg(0, 1.2, "Merhaba.", "A"), _seg(4, 5.2, "Selam.", "B"), _seg(7, 8.2, "Nasılsın?", "B")]
    cues = build_cues(segs, speaker_names={"A": "Ahmet"})
    assert cues[0].lines == ["AHMET: Merhaba."]
    assert cues[1].lines == ["Selam."]  # adi olmayan konusmaciya ad yok
    # varsayilan davranis degismez
    assert build_cues(segs)[0].lines == ["Merhaba."]
    # ayni konusmaci ardisik: ad yalniz degisimde
    segs2 = [_seg(0, 1.2, "Bir.", "A"), _seg(4, 5.2, "Iki.", "A")]
    c = build_cues(segs2, speaker_names={"A": "Ali"})
    assert c[0].lines == ["ALI: Bir."] and c[1].lines == ["Iki."]

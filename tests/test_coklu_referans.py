"""Çoklu-referans ve #21 insan–insan tavanı birim testleri (model/API çağrısı olmadan)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

SCRIPTS_DIR = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from s3_coklu_referans import (  # noqa: E402
    compute_ceiling,
    evaluate_slice,
    max_opt,
    pair_metric_or_none,
    pick_best_srl_ref,
)
from tvacc.ref_metrics import load_human_references  # noqa: E402
from tvacc.srl import _bos  # noqa: E402
from tvacc.srl_metric import score  # noqa: E402


def _F(**kw):
    return _bos(kw)


def test_max_opt_and_pair_metric_or_none_edges():
    assert max_opt(None, None) is None
    assert max_opt(0.4, None) == 0.4
    assert max_opt(None, 0.7) == 0.7
    assert max_opt(0.2, 0.8) == 0.8
    assert max_opt(0.9, 0.1) == 0.9

    assert pair_metric_or_none("", "  ", lambda _c, _r: 1.0) is None
    assert pair_metric_or_none("Adam bakıyor.", "", lambda _c, _r: 1.0) == 0.0
    assert pair_metric_or_none("", "Adam bakıyor.", lambda _c, _r: 1.0) == 0.0
    assert pair_metric_or_none("Adam bakıyor.", "Adam bakıyor.", lambda _c, _r: 0.75) == 0.75


def test_pick_best_srl_ref_and_empty_p2():
    f_cand = [_F(yuklem="bakmak", ozne="Adam", alici="çocuğa")]
    f_faruk = [_F(yuklem="bakmak", ozne="Adam", alici="çocuğa")]
    f_p2_empty: list[dict] = []

    sc_f, sc_p, winner, chosen = pick_best_srl_ref(f_cand, f_faruk, f_p2_empty)
    assert sc_f is not None and math.isclose(sc_f["F1"], 1.0)
    assert sc_p is not None and sc_p["F1"] == 0.0
    assert winner == "faruk" and chosen == f_faruk

    # Aday da P2 de boşsa tek_p2 None, tek_faruk 0.0, kazanan p2 değil dolu olan? (score(None) -> tek_faruk seçilir)
    sc_f2, sc_p2, winner2, chosen2 = pick_best_srl_ref([], f_faruk, [])
    assert sc_f2 is not None and sc_f2["F1"] == 0.0
    assert sc_p2 is None
    assert winner2 == "faruk" and chosen2 == f_faruk

    # İkisi de boşken None
    assert pick_best_srl_ref([], [], []) == (None, None, None, None)

    # P2 daha yüksek F1 verirse P2 seçilir
    f_alt_p2 = [_F(yuklem="yürümek", ozne="Kadın")]
    f_alt_cand = [_F(yuklem="yürümek", ozne="Kadın")]
    f_alt_faruk = [_F(yuklem="koşmak", ozne="Adam")]
    sc_f3, sc_p3, winner3, chosen3 = pick_best_srl_ref(f_alt_cand, f_alt_faruk, f_alt_p2)
    assert sc_f3 is not None and sc_p3 is not None and sc_p3["F1"] > sc_f3["F1"]
    assert winner3 == "p2" and chosen3 == f_alt_p2

    # Eşitlikte 'esit' etiketi
    sc_f4, sc_p4, winner4, chosen4 = pick_best_srl_ref(f_cand, f_faruk, f_faruk)
    assert sc_f4 == sc_p4 and winner4 == "esit" and chosen4 == f_faruk


def test_human_human_ceiling_srl_symmetry():
    items = [
        {
            "clip": "c1",
            "gap": 0,
            "faruk_text": "Kadın kapıyı açıyor.",
            "p2_text": "Kadın pencereyi açıyor.",
            "faruk_frames": [_F(yuklem="açmak", ozne="Kadın", nesne="kapıyı")],
            "p2_frames": [_F(yuklem="açmak", ozne="Kadın", nesne="pencereyi")],
        },
        {
            "clip": "c1",
            "gap": 1,
            "faruk_text": "Adam çocuğa bakıyor.",
            "p2_text": "",
            "faruk_frames": [_F(yuklem="bakmak", ozne="Adam", alici="çocuğa")],
            "p2_frames": [],
        },
    ]
    bs_lookup = {
        ("Kadın pencereyi açıyor.", "Kadın kapıyı açıyor."): {"P": 0.9, "R": 0.8, "F1": 0.847},
        ("Kadın kapıyı açıyor.", "Kadın pencereyi açıyor."): {"P": 0.8, "R": 0.9, "F1": 0.847},
        ("", "Adam çocuğa bakıyor."): {"P": 0.0, "R": 0.0, "F1": 0.0},
        ("Adam çocuğa bakıyor.", ""): {"P": 0.0, "R": 0.0, "F1": 0.0},
    }
    ceil = compute_ceiling(items, bs_lookup)
    s_pf = ceil["srl_v0"]["p2_vs_faruk"]
    s_fp = ceil["srl_v0"]["faruk_vs_p2"]
    assert math.isclose(s_pf["F1"], s_fp["F1"], abs_tol=1e-12)
    assert math.isclose(s_pf["P"], s_fp["R"], abs_tol=1e-12)
    assert math.isclose(s_pf["R"], s_fp["P"], abs_tol=1e-12)
    assert math.isclose(ceil["bertscore"]["ortalama"]["F1"], 0.4235, abs_tol=1e-4)
    # Tekil skor fonksiyonunun doğrudan simetrisi
    direct_ab = score([(items[0]["faruk_frames"], items[0]["p2_frames"])])
    direct_ba = score([(items[0]["p2_frames"], items[0]["faruk_frames"])])
    assert math.isclose(direct_ab["F1"], direct_ba["F1"], abs_tol=1e-12)


def test_evaluate_slice_multi_ref_max_and_micro():
    gap_items = [
        {
            "clip": "c1",
            "gap": 0,
            "faruk_text": "Kadın koşuyor.",
            "p2_text": "Adam yürüyor.",
            "faruk_frames": [_F(yuklem="koşmak", ozne="Kadın")],
            "p2_frames": [_F(yuklem="yürümek", ozne="Adam")],
        },
        {
            "clip": "c1",
            "gap": 1,
            "faruk_text": "Adam çocuğa bakıyor.",
            "p2_text": "",
            "faruk_frames": [_F(yuklem="bakmak", ozne="Adam", alici="çocuğa")],
            "p2_frames": [],
        },
    ]
    cand_texts = {
        "c1": {
            "S0": {0: "Adam yürüyor.", 1: "Adam çocuğa bakıyor."},
            "S1": {0: "Kadın koşuyor.", 1: ""},
            "S2": {0: "Çocuk uyuyor.", 1: "Adam çocuğa bakıyor."},
        }
    }
    cand_frames = {
        "c1": {
            "S0": {0: [_F(yuklem="yürümek", ozne="Adam")], 1: [_F(yuklem="bakmak", ozne="Adam", alici="çocuğa")]},
            "S1": {0: [_F(yuklem="koşmak", ozne="Kadın")], 1: []},
            "S2": {0: [_F(yuklem="uyumak", ozne="Çocuk")], 1: [_F(yuklem="bakmak", ozne="Adam", alici="çocuğa")]},
        }
    }
    human_scores = {
        ("c1", 0, "S0"): {"Doğruluk": 5.0, "Önem": 5.0, "Anlaşılırlık": 5.0, "Doğruluk+Önem": 5.0},
        ("c1", 0, "S1"): {"Doğruluk": 4.0, "Önem": 4.0, "Anlaşılırlık": 4.0, "Doğruluk+Önem": 4.0},
        ("c1", 0, "S2"): {"Doğruluk": 1.0, "Önem": 1.0, "Anlaşılırlık": 1.0, "Doğruluk+Önem": 1.0},
        ("c1", 1, "S0"): {"Doğruluk": 5.0, "Önem": 5.0, "Anlaşılırlık": 5.0, "Doğruluk+Önem": 5.0},
        ("c1", 1, "S1"): {"Doğruluk": 2.0, "Önem": 2.0, "Anlaşılırlık": 2.0, "Doğruluk+Önem": 2.0},
        ("c1", 1, "S2"): {"Doğruluk": 4.0, "Önem": 4.0, "Anlaşılırlık": 4.0, "Doğruluk+Önem": 4.0},
    }
    bs_lookup = {}
    for s in ("S0", "S1", "S2"):
        for it in gap_items:
            ct = cand_texts["c1"][s][it["gap"]]
            for rt in (it["faruk_text"], it["p2_text"]):
                val = 1.0 if (ct and ct == rt) else (0.0 if (not ct or not rt) else 0.2)
                bs_lookup[(ct, rt)] = {"P": val, "R": val, "F1": val}

    res = evaluate_slice("test", gap_items, cand_texts, cand_frames, human_scores, bs_lookup, n_boot=50, seed=7)
    s0_g0 = next(r for r in res["rows"] if r["gap"] == 0 and r["system"] == "S0")
    assert s0_g0["tek_faruk"]["srl_f1"] == 0.0
    assert math.isclose(s0_g0["tek_p2"]["srl_f1"], 1.0)
    assert math.isclose(s0_g0["coklu_max"]["srl_f1"], 1.0)
    assert s0_g0["best_srl_ref"] == "p2"

    # S0 iki boşlukta da best-ref ile tam eşleşir -> mikro F1 = 1.0
    assert math.isclose(res["system_summary"]["S0"]["srl_micro"]["coklu_max"]["F1"], 1.0)

    # S1 boşluk #1'de aday boş, P2 boş -> tek_p2 None, tek_faruk 0.0, coklu_max 0.0
    s1_g1 = next(r for r in res["rows"] if r["gap"] == 1 and r["system"] == "S1")
    assert s1_g1["tek_p2"]["srl_f1"] is None
    assert s1_g1["tek_p2"]["bleu"] is None
    assert s1_g1["tek_p2"]["bertscore_f1"] is None
    assert s1_g1["tek_faruk"]["srl_f1"] == 0.0
    assert s1_g1["coklu_max"]["srl_f1"] == 0.0


def test_p2_xlsx_loads_19_gaps_and_empty_note():
    path = Path("data/annotations/s3_referans_puanlayici2.xlsx")
    assert path.exists()
    refs = load_human_references(path)
    assert sum(len(v) for v in refs.values()) == 19
    assert len(refs["bavul_hYKtmYgIqZo_30"]) == 10
    assert len(refs["sivas_bzOjtoGhtqM_3000"]) == 6
    assert len(refs["teamul_3HFwnZfNlSs_300"]) == 3
    assert refs["teamul_3HFwnZfNlSs_300"][15] == ""
    assert refs["teamul_3HFwnZfNlSs_300"][11] == "Kedi uzaklaşıyor  Adam mavi kutuyu alıp arabasına gidiyor."
    assert refs["bavul_hYKtmYgIqZo_30"][22] == "Adam düğmeye basıp bavulla asansöre biniyor İki kadın arkasından bakıyor."

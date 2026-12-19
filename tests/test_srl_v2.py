"""SRL Metriği V2 birim testleri (model indirmeden/yüklemeden hızlı çalışır)."""
from __future__ import annotations

import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import pearsonr, rankdata, spearmanr

SCRIPTS_DIR = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from s3_srl_v2_deney import (  # noqa: E402
    _fmt_opt,
    _spearman_rho_fast,
    clustered_bootstrap_delta_rho,
    evaluate_criteria,
    partial_spearman,
    rank_order,
)
from tvacc.ref_metrics import load_human_references  # noqa: E402
from tvacc.srl import _bos  # noqa: E402
from tvacc.srl_embed import compute_dev_baseline, make_rescaled_sim  # noqa: E402
from tvacc.srl_metric import frame_score, match_gap, predicate_sim, role_sims, score  # noqa: E402


def _F(**k):
    return _bos(k)


def test_pluggable_pred_and_role_sim_continuous_and_threshold():
    a = _F(yuklem="ilerlemek", ozne="kadın", nesne="valiz")
    b = _F(yuklem="yürümek", ozne="bayan", nesne="bavul")

    def fake_pred(x, y):
        return 0.4

    def fake_role(x, y):
        return 0.8 if x and y else 0.0

    # Varsayılan eşik 0.5 iken 0.4 kesilir
    assert predicate_sim(a, b, sim_fn=fake_pred) == 0.0
    assert frame_score(a, b, pred_sim_fn=fake_pred, role_sim_fn=fake_role) == (0.0, {})

    # Sürekli puanlama (pred_threshold=0.0): 0.4 * (0.5 + 0.5 * 0.8) = 0.36
    assert predicate_sim(a, b, sim_fn=fake_pred, threshold=0.0) == pytest.approx(0.4)
    assert role_sims(a, b, sim_fn=fake_role) == {"ozne": 0.8, "nesne": 0.8}
    fs, rs = frame_score(a, b, pred_sim_fn=fake_pred, role_sim_fn=fake_role, pred_threshold=0.0)
    assert fs == pytest.approx(0.4 * (0.5 + 0.5 * 0.8))
    assert rs == {"ozne": 0.8, "nesne": 0.8}

    # match_gap ve score üzerinden iletim
    tot, roles = match_gap([a], [b], pred_sim_fn=fake_pred, role_sim_fn=fake_role, pred_threshold=0.0)
    assert tot == pytest.approx(0.36) and roles == [{"ozne": 0.8, "nesne": 0.8}]
    sc = score([([a], [b])], pred_sim_fn=fake_pred, role_sim_fn=fake_role, pred_threshold=0.0)
    assert sc["P"] == pytest.approx(0.36)
    assert sc["R"] == pytest.approx(0.36)
    assert sc["F1"] == pytest.approx(0.36)

    # <= 0 puanlama 0.0 döndürür
    for bad in (0.0, -0.25):
        assert predicate_sim(a, b, sim_fn=lambda _x, _y, v=bad: v, threshold=0.0) == 0.0
        assert frame_score(a, b, pred_sim_fn=lambda _x, _y, v=bad: v, role_sim_fn=fake_role, pred_threshold=0.0) == (0.0, {})

    # Özdeş yüklem sim_fn çağırmadan 1.0 döner
    same_a = _F(yuklem="İLERLEMEK", ozne="kadın")
    same_b = _F(yuklem="ilerlemek", ozne="bayan")
    assert predicate_sim(same_a, same_b, sim_fn=lambda _x, _y: (_ for _ in ()).throw(AssertionError("çağrılmamalı")), threshold=0.0) == 1.0


def test_negation_lock_still_zero_under_v2():
    pos = _F(yuklem="açmak", ozne="kadın", nesne="kapı", olumsuz=False)
    neg = _F(yuklem="açmak", ozne="kadın", nesne="kapı", olumsuz=True)
    always_one = lambda _a, _b: 1.0  # noqa: E731
    assert frame_score(pos, neg, pred_sim_fn=always_one, role_sim_fn=always_one, pred_threshold=0.0) == (0.0, {})
    assert score([([pos], [neg])], pred_sim_fn=always_one, role_sim_fn=always_one, pred_threshold=0.0)["F1"] == 0.0


def test_make_rescaled_sim_boundaries():
    raw_map = {("a", "b"): 0.2, ("a", "c"): 0.4, ("a", "d"): 0.7, ("a", "e"): 1.0, ("a", "f"): 1.2}
    scaled = make_rescaled_sim(lambda x, y: raw_map[(x, y)], b_base=0.4)

    assert scaled("", "a") == 0.0
    assert scaled("a", None) == 0.0
    assert scaled("   ", "a") == 0.0
    assert scaled("IŞIK", "ışık") == 1.0
    assert scaled("a", "b") == 0.0  # cos < b_base
    assert scaled("a", "c") == 0.0  # cos == b_base
    assert scaled("a", "d") == pytest.approx(0.5)  # (0.7 - 0.4) / 0.6
    assert scaled("a", "e") == pytest.approx(1.0)
    assert scaled("a", "f") == 1.0  # üst sınır kırpma

    with pytest.raises(ValueError):
        make_rescaled_sim(lambda _x, _y: 1.0, b_base=1.0)


def test_make_rescaled_sim_lowercases_before_sim_fn():
    seen = []

    def recording_sim(x, y):
        seen.append((x, y))
        return 0.8 if (x, y) == ("adam", "ışık") else 0.0

    scaled = make_rescaled_sim(recording_sim, b_base=0.6)
    assert scaled("  Adam ", "IŞIK ") == pytest.approx(0.5)
    assert seen == [("adam", "ışık")]


def test_load_human_references_normalizes_empty_markers(tmp_path: Path):
    xlsx = tmp_path / "ondeneme_ref.xlsx"
    with zipfile.ZipFile(xlsx, "w") as z:
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>",
        )
        z.writestr(
            "xl/workbook.xml",
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Referans" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
            '<row r="1">'
            '<c r="A1" t="inlineStr"><is><t>Klip</t></is></c>'
            '<c r="B1" t="inlineStr"><is><t>Boşluk</t></is></c>'
            '<c r="C1" t="inlineStr"><is><t>Referans betimleme</t></is></c>'
            "</row>"
            '<row r="2"><c r="A2" t="inlineStr"><is><t>c1</t></is></c><c r="B2"><v>1</v></c><c r="C2" t="inlineStr"><is><t>(boş)</t></is></c></row>'
            '<row r="3"><c r="A3" t="inlineStr"><is><t>c1</t></is></c><c r="B3"><v>2</v></c><c r="C3" t="inlineStr"><is><t>(BOŞ)</t></is></c></row>'
            '<row r="4"><c r="A4" t="inlineStr"><is><t>c1</t></is></c><c r="B4"><v>3</v></c><c r="C4" t="inlineStr"><is><t>-</t></is></c></row>'
            '<row r="5"><c r="A5" t="inlineStr"><is><t>c1</t></is></c><c r="B5"><v>4</v></c><c r="C5" t="inlineStr"><is><t>   </t></is></c></row>'
            '<row r="6"><c r="A6" t="inlineStr"><is><t>c1</t></is></c><c r="B6"><v>5</v></c><c r="C6" t="inlineStr"><is><t>Kadın yürür.</t></is></c></row>'
            "</sheetData></worksheet>",
        )
    refs = load_human_references(xlsx)
    assert refs == {"c1": {1: "", 2: "", 3: "", 5: "Kadın yürür."}}


def test_compute_dev_baseline_excludes_el_yazimi_and_averages_unordered_pairs(tmp_path: Path):
    sample = [
        {"cumle": "c1", "el_yazimi": False, "cerceveler": [{"yuklem": "Asmak"}, {"yuklem": "bakmak"}]},
        {"cumle": "c2", "el_yazimi": False, "cerceveler": [{"yuklem": "asmak"}, {"yuklem": "Işık"}]},
        {"cumle": "c3", "el_yazimi": True, "cerceveler": [{"yuklem": "yasakfiil"}]},
    ]
    path = tmp_path / "dev.srl.json"
    path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")

    pair_scores = {
        frozenset(("asmak", "bakmak")): 0.2,
        frozenset(("asmak", "ışık")): 0.5,
        frozenset(("bakmak", "ışık")): 0.8,
    }

    class FakeEmbedder:
        model_name = "fake-model"

        def __init__(self):
            self.embedded = None

        def embed(self, texts):
            self.embedded = list(texts)

        def cosine(self, a, b):
            assert "yasakfiil" not in (a, b)
            return pair_scores[frozenset((a, b))]

    emb = FakeEmbedder()
    info = compute_dev_baseline(path, embedder=emb)

    assert info["model"] == "fake-model"
    assert info["n_sentences"] == 2
    assert info["n_unique_verbs"] == 3
    assert info["n_pairs"] == 3
    assert info["verbs"] == ["asmak", "bakmak", "ışık"]
    assert emb.embedded == ["asmak", "bakmak", "ışık"]
    assert info["b_base"] == pytest.approx((0.2 + 0.5 + 0.8) / 3.0)

    # Tek benzersiz fiil hata verir
    single_path = tmp_path / "single.srl.json"
    single_path.write_text(json.dumps([{"el_yazimi": False, "cerceveler": [{"yuklem": "gitmek"}]}]), encoding="utf-8")
    with pytest.raises(ValueError):
        compute_dev_baseline(single_path, embedder=emb)


def test_fast_spearman_matches_scipy_with_ties():
    x = np.array([1.0, 2.0, 2.0, 4.0, 5.0, 3.0, 3.0, 7.0])
    y = np.array([2.0, 1.0, 3.0, 3.0, 6.0, 4.0, 5.0, 8.0])
    assert _spearman_rho_fast(x, y) == pytest.approx(float(spearmanr(x, y).statistic), abs=1e-12)


def test_clustered_bootstrap_delta_rho_deterministic_and_bounds():
    clusters = [("c1", 0), ("c1", 0), ("c1", 1), ("c1", 1), ("c2", 0), ("c2", 0), ("c2", 1), ("c2", 1), ("c2", 2)]
    y = [1, 2, 3, 4, 5, 6, 7, 8, 9]
    x_a = [9, 8, 7, 6, 5, 4, 3, 2, 1]
    x_b = [1, 2, 3, 4, 5, 6, 7, 8, 9]

    r1 = clustered_bootstrap_delta_rho(clusters, x_a, x_b, y, n_boot=500, seed=42)
    r2 = clustered_bootstrap_delta_rho(clusters, x_a, x_b, y, n_boot=500, seed=42)
    assert r1 == r2
    assert r1["n_clusters"] == 5
    assert r1["n_rows"] == 9
    assert r1["delta_obs"] == pytest.approx(2.0)
    assert r1["ci_low"] == pytest.approx(2.0)
    assert r1["ci_high"] == pytest.approx(2.0)
    assert r1["n_valid"] > 0

    same = clustered_bootstrap_delta_rho(clusters, x_b, x_b, y, n_boot=200, seed=7)
    assert same["delta_obs"] == pytest.approx(0.0)
    assert same["ci_low"] == pytest.approx(0.0)
    assert same["ci_high"] == pytest.approx(0.0)

    # None/NaN filtreleme
    y_na = [1, 2, None, 4, float("nan"), 6, 7, 8, 9]
    filtered = clustered_bootstrap_delta_rho(clusters, x_a, x_b, y_na, n_boot=100, seed=1)
    assert filtered["n_rows"] == 7

    # n_clusters < 2 -> None istatistikler ve _fmt_opt güvenli biçimleme
    one_cluster = clustered_bootstrap_delta_rho([("c1", 0)] * 3, [1, 2, 3], [3, 2, 1], [1, 2, 3], n_boot=100, seed=1)
    assert one_cluster["n_clusters"] == 1
    assert one_cluster["n_valid"] == 0
    assert one_cluster["delta_obs"] is None
    assert one_cluster["ci_low"] is None
    assert one_cluster["ci_high"] is None
    assert _fmt_opt(one_cluster["delta_obs"], "+.4f") == "—"
    assert _fmt_opt(0.12345, "+.4f") == "+0.1235"


def test_partial_spearman_analytic_and_edge_cases():
    # Bağımsız scipy doğrulaması: rank artıklarının Pearson korelasyonu
    x = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    z = [1, 2, 3, 4, 5, 6, 7, 8]
    y = [1.0, 3.0, 2.0, 5.0, 4.0, 7.0, 6.0, 8.0]
    res = partial_spearman(x, y, z)
    assert res["rho"] is None  # x, z'nin tam sıralama fonksiyonu -> artık 0

    x2 = [1.0, 4.0, 2.0, 6.0, 3.0, 7.0, 5.0, 9.0, 8.0]
    y2 = [2.0, 1.0, 5.0, 4.0, 7.0, 3.0, 8.0, 6.0, 9.0]
    z2 = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]
    p_res = partial_spearman(x2, y2, z2)
    rx, ry, rz = rankdata(x2), rankdata(y2), rankdata(z2)
    design = np.column_stack([np.ones_like(rz), rz])
    ex = rx - design @ np.linalg.lstsq(design, rx, rcond=None)[0]
    ey = ry - design @ np.linalg.lstsq(design, ry, rcond=None)[0]
    expected_r = float(pearsonr(ex, ey).statistic)
    assert p_res["n"] == 9
    assert p_res["df"] == 6
    assert p_res["rho"] == pytest.approx(expected_r, abs=1e-12)
    assert 0.0 <= p_res["p"] <= 1.0

    # Pozitif ilişki örneği: z'den bağımsız aynı sıralı gürültü
    z3 = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    noise = [0.4, -0.4, 0.3, -0.3, 0.2, -0.2, 0.1, -0.1, 0.5, -0.5]
    xp = [a + b for a, b in zip(z3, noise)]
    yp = [a + 1.1 * b for a, b in zip(z3, noise)]
    pos = partial_spearman(xp, yp, z3)
    assert pos["rho"] is not None and pos["rho"] > 0.7
    assert pos["p"] is not None and pos["p"] < 0.05

    # Yetersiz örnek ve sabit z
    assert partial_spearman([1, 2, 3], [1, 2, 3], [1, 2, 3]) == {"rho": None, "p": None, "n": 3, "df": 0}
    assert partial_spearman([1, 2, 3, 4], [1, 3, 2, 4], [5, 5, 5, 5])["rho"] is None
    assert not math.isnan(p_res["rho"])


def test_rank_order_and_evaluate_criteria():
    assert rank_order({"S0": 0.2, "S1": 0.5, "S2": 0.4}) == ["S1", "S2", "S0"]
    corrs = {
        "V2 F1": {"Önem": {"rho": 0.55}, "Doğruluk+Önem": {"rho": 0.45}},
        "BERTScore F1": {"Önem": {"rho": 0.37}, "Doğruluk+Önem": {"rho": 0.26}},
        "chrF3": {"Önem": {"rho": 0.54}, "Doğruluk+Önem": {"rho": 0.41}},
    }
    boot = {"Önem": {"ci_low": 0.05}, "Doğruluk+Önem": {"ci_low": -0.02}}
    part = {"V2 F1": {"Önem": {"p": 0.03}, "Doğruluk+Önem": {"p": 0.20}}}
    rankings = {"V2_F1": ["S1", "S2", "S0"], "human_Önem": ["S1", "S2", "S0"], "human_Doğruluk+Önem": ["S1", "S0", "S2"]}
    values = {
        "V2_F1": {"S0": 0.20, "S1": 0.50, "S2": 0.40},
        "human_Önem": {"S0": 3.50, "S1": 3.50, "S2": 3.00},  # eşitlik: S1 kesin önde değil
    }
    crit = evaluate_criteria(corrs, boot, part, rankings, values)
    assert crit["kabul_onem"]["passed"] is True
    assert crit["kabul_dogruluk_onem"]["passed"] is False
    assert crit["guclu_basari_onem_v2_gt_chrf3"] is True
    assert crit["katki_kismi_spearman_onem_p_lt_005"] is True
    assert crit["sistem_siralamasi_eslesti_onem"] is True
    assert crit["ara_onde_mi_v2"] is True
    assert crit["ara_onde_mi_human_onem"] is False

    # S1 == S2 > S0 eşitliğinde de False
    values_tie_s2 = {
        "V2_F1": {"S0": 0.20, "S1": 0.40, "S2": 0.40},
        "human_Önem": {"S0": 3.00, "S1": 3.60, "S2": 3.50},
    }
    crit2 = evaluate_criteria(corrs, boot, part, rankings, values_tie_s2)
    assert crit2["ara_onde_mi_v2"] is False
    assert crit2["ara_onde_mi_human_onem"] is True

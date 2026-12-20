"""Türkçe sıkıştırma işlemleri modülü (src/tvacc/compress_ops.py) birim testleri."""
from __future__ import annotations

import math

import pytest

from tvacc.compress_ops import (
    COMP_METHODS,
    count_sentences,
    detect_converbs,
    extract_surface_ops,
    merge_and_check,
    novel_token_ratio,
    summarize_ops,
)


def test_detect_converbs_real_and_turkish_case() -> None:
    text = (
        "Çocuk kalkıp yürüyerek kapıya gelince durmadan beklerken, "
        "arkadaşı çömelmişken içeri girip bakıp gülümseyerek ilerledikçe, "
        "köpek koşarak ve eğilip onu tutarken varken iken bırakıp gitti."
    )
    found = set(detect_converbs(text))
    expected = {
        "kalkıp",
        "yürüyerek",
        "gelince",
        "durmadan",
        "beklerken",
        "çömelmişken",
        "girip",
        "bakıp",
        "gülümseyerek",
        "ilerledikçe",
        "koşarak",
        "eğilip",
        "tutarken",
        "varken",
        "iken",
        "bırakıp",
    }
    assert expected.issubset(found), f"Eksik: {expected - found}"

    # Diğer ünlü uyumu ve ünsüz benzeşmesi biçimleri
    extra = set(
        detect_converbs(
            "Dönüp örtüp alıp koşup okuyunca görünce oturunca görmeden baktıkça gittikçe büyüdükçe oldukça"
        )
    )
    assert {
        "dönüp",
        "örtüp",
        "alıp",
        "koşup",
        "okuyunca",
        "görünce",
        "oturunca",
        "görmeden",
        "baktıkça",
        "gittikçe",
        "büyüdükçe",
        "oldukça",
    }.issubset(extra)

    # Türkçe büyük I / İ dönüşümü
    assert detect_converbs("İÇERİ GİRİP KALKIP GEÇERKEN") == ["girip", "kalkıp", "geçerken"]


def test_detect_converbs_rejects_false_positives() -> None:
    text = (
        "Erken gelen diken köken etken yelken manken mesken ince düşünce "
        "karınca boyunca sahip garip ekip mektup üslup gerek tarak yürek "
        "börek sinemadan elmadan"
    )
    assert detect_converbs(text) == []


def test_count_sentences_period_and_semicolon() -> None:
    assert count_sentences("Çocuk yatıyor. Diğer çocuk bakıyor.") == 2
    assert count_sentences("Çocuk yatıyor; diğer çocuk bakıyor.") == 2
    assert count_sentences("Çocuk yatıyor.") == 1
    assert count_sentences("   ...  ") == 0


def test_extract_surface_ops_sentences_converbs_and_novel_ratio() -> None:
    # 1) Cümle düşüşü (gerçek) vs nokta -> noktalı virgül (korunmuş iki yan cümle)
    s_drop = extract_surface_ops(
        "İki kişi yolda yürür. Biri durur.",
        "İki kişi yolda yürür.",
    )
    assert s_drop["src_sentences"] == 2
    assert s_drop["out_sentences"] == 1
    assert s_drop["sentence_dropped"] is True
    assert s_drop["novel_token_ratio"] == 0.0
    assert s_drop["head_token_dropped"] is False
    assert s_drop["syl_saved"] > 0
    assert math.isclose(s_drop["word_drop_ratio"], 2 / 6, abs_tol=1e-9)

    s_semi = extract_surface_ops(
        "İki çocuk mavi örtüde yatıyor. Sağdaki başını çeviriyor.",
        "İki çocuk mavi örtüde yatıyor; sağdaki başını çeviriyor.",
    )
    assert s_semi["src_sentences"] == 2
    assert s_semi["out_sentences"] == 2
    assert s_semi["sentence_dropped"] is False

    # 2) Yeni zarf-fiil eklenmesi
    zf_add = extract_surface_ops(
        "Küçük çocuk mavi bir örtünün üzerinde yüzüstü uzanmış, hiç kıpırdatmaksızın bakıyor.",
        "Küçük çocuk mavi örtüde yüzüstü uzanıp kıpırdamadan bakıyor.",
    )
    assert zf_add["src_converbs"] == []
    assert set(zf_add["added_converbs"]) == {"uzanıp", "kıpırdamadan"}
    assert zf_add["zarf_fiil_added"] is True

    # 3) Aynı fiil kökünde zarf-fiil biçim değişimi veya yazım hatası yeni zarf-fiil sayılmamalı
    same_root = extract_surface_ops(
        "Bir çocuk kayarak yere devrilir; diğeri sürüneerek uzaklaşır.",
        "Bir çocuk kayıp yere devrilir; diğeri sürünerek uzaklaşır.",
    )
    assert same_root["added_converbs"] == []
    assert same_root["zarf_fiil_added"] is False

    # 4) Baş sözcük düşüşü (durak sözcük 'Bir' atlanarak gerçek özne kontrol edilir)
    head_drop = extract_surface_ops(
        "Kırmızı şallı çocuk kapıya koşar.",
        "Kapıya doğru gider.",
    )
    assert head_drop["head_token_dropped"] is True
    head_kept = extract_surface_ops(
        "Bir çocuk kapıya koşar.",
        "Çocuk koşar.",
    )
    assert head_kept["head_token_dropped"] is False

    # 5) Extractive vs abstract rewriting novel_token_ratio
    assert novel_token_ratio("Beyaz köpek çite doğru yürüyor.", "Köpek çite yürüyor.") == 0.0
    assert math.isclose(
        novel_token_ratio("Beyaz köpek çite doğru yürüyor.", "Köpeği hızla kaçar."),
        2 / 3,
        abs_tol=1e-9,
    )
    assert novel_token_ratio("Beyaz köpek.", "Kedi uyur.") == 1.0
    assert novel_token_ratio("Beyaz köpek.", "") == 0.0


def _make_item(
    clip: str,
    item_id: int,
    duration: float,
    orig: str,
    texts: dict[str, str],
    metrics: dict[str, dict[str, float | bool]],
    is_overflow: bool = True,
) -> dict:
    item: dict = {
        "clip": clip,
        "id": item_id,
        "duration": duration,
        "max_syl": 20,
        "original": orig,
        "original_syl": 30,
        "is_overflow": is_overflow,
    }
    for m in COMP_METHODS:
        mt = metrics[m]
        item[m] = {
            "text": texts[m],
            "syl": int(mt["syl"]),
            "syl_fits": bool(mt.get("syl_fits", True)),
            "fits_1x": bool(mt.get("fits_1x", True)),
            "fits_fast": bool(mt.get("fits_fast", True)),
            "bertscore": {
                "P": float(mt["P"]),
                "R": float(mt["R"]),
                "F1": float(mt["F1"]),
            },
            "nll": float(mt["nll"]),
            "ppl": math.exp(float(mt["nll"])),
            "fluency": {"nll": float(mt["nll"]), "ppl": math.exp(float(mt["nll"])), "tokens": 8},
        }
    return item


def _lbl(clip: str, item_id: int, method: str, **overrides) -> dict:
    base = {
        "clip": clip,
        "id": item_id,
        "method": method,
        "zarf_fiil": False,
        "ozne_dusurme": "yok",
        "sifat_zarf_eksiltme": False,
        "cumle_olay_atma": False,
        "ekle_yogunlastirma": False,
        "sozcuk_degistirme": False,
        "anlam_kaymasi": "yok",
        "not": "",
    }
    base.update(overrides)
    return base


def test_merge_and_check_discrepancies_and_duplicates() -> None:
    items = [
        _make_item(
            "c1",
            1,
            2.5,
            "Küçük çocuk mavi örtüde uzanmış. Köpek dışarı çıkar.",
            {
                "llm_fit": "Küçük çocuk uzanıp dışarı çıkar.",  # zarf_fiil_added=True, sentence_dropped=True
                "llm_best_of_n": "Küçük çocuk mavi örtüde uzanmış.",  # sentence_dropped=True
                "turna_m3": "Dışarı çıkar.",  # head_token_dropped=True, sentence_dropped=True
            },
            {
                "llm_fit": {"syl": 12, "P": 0.9, "R": 0.8, "F1": 0.85, "nll": 5.0},
                "llm_best_of_n": {"syl": 12, "P": 0.95, "R": 0.7, "F1": 0.81, "nll": 4.8},
                "turna_m3": {"syl": 5, "P": 0.92, "R": 0.6, "F1": 0.73, "nll": 5.5},
            },
        ),
        # Overflow olmayan öğe merge dışında kalmalı
        _make_item(
            "c1",
            99,
            5.0,
            "Kısa cümle.",
            {"llm_fit": "Kısa cümle.", "llm_best_of_n": "Kısa cümle.", "turna_m3": "Kısa cümle."},
            {
                "llm_fit": {"syl": 4, "P": 1.0, "R": 1.0, "F1": 1.0, "nll": 4.0},
                "llm_best_of_n": {"syl": 4, "P": 1.0, "R": 1.0, "F1": 1.0, "nll": 4.0},
                "turna_m3": {"syl": 4, "P": 1.0, "R": 1.0, "F1": 1.0, "nll": 4.0},
            },
            is_overflow=False,
        ),
    ]
    labels = [
        # zarf_fiil_added=True ama etiket zarf_fiil=False -> warning; ayrıca cümle düştü ama ikisi de False -> warning
        _lbl("c1", 1, "llm_fit", zarf_fiil=False, cumle_olay_atma=False),
        # sentence_dropped=True, cumle_olay_atma=True -> cümle uyarısı yok!
        # zarf_fiil_added=False ama etiket zarf_fiil=True -> info
        _lbl("c1", 1, "llm_best_of_n", zarf_fiil=True, cumle_olay_atma=True),
        # head_token_dropped=True ama ozne_dusurme='yok' -> info; cumle_olay_atma=True -> cümle uyarısı yok
        _lbl("c1", 1, "turna_m3", cumle_olay_atma=True, ozne_dusurme="yok"),
        # Eşleşmeyen (overflow dışı) etiket -> warning
        _lbl("c1", 99, "llm_fit"),
    ]

    records, discs = merge_and_check(items, labels)
    assert len(records) == 3
    codes = {(d["method"], d["code"]) for d in discs}
    assert ("llm_fit", "zarf_fiil_otomatik_var_etiket_yok") in codes
    assert ("llm_fit", "cumle_dustu_ama_atma_ve_zarf_fiil_yok") in codes
    assert ("llm_best_of_n", "zarf_fiil_etiket_var_otomatik_yok") in codes
    assert ("llm_best_of_n", "cumle_dustu_ama_atma_ve_zarf_fiil_yok") not in codes
    assert ("turna_m3", "bas_sozcuk_dustu_ama_ozne_yok") in codes
    assert ("llm_fit", "eslesmeyen_etiket") in codes

    with pytest.raises(ValueError, match="Tekrarlanan"):
        merge_and_check(items, [_lbl("c1", 1, "llm_fit"), _lbl("c1", 1, "llm_fit")])


def test_summarize_ops_breakdowns_significance_and_links() -> None:
    # 2 short (<3s) + 4 long (>=3s) = 6 overflow item
    items = []
    labels = []
    durations = [2.0, 2.5, 3.0, 4.0, 5.0, 6.0]
    for i, dur in enumerate(durations):
        items.append(
            _make_item(
                "c1",
                i,
                dur,
                "Çocuk yeşil kapıyı açıyor. Köpek hemen koşarak dışarı çıkıyor.",
                {
                    "llm_fit": "Çocuk kapıyı açıp köpek koşuyor.",
                    "llm_best_of_n": "Çocuk kapıyı açıyor; köpek çıkıyor.",
                    "turna_m3": "Çocuk kapıyı açıyor.",
                },
                {
                    "llm_fit": {"syl": 14, "P": 0.90, "R": 0.85, "F1": 0.87, "nll": 5.2, "fits_1x": True},
                    "llm_best_of_n": {"syl": 15, "P": 0.91, "R": 0.82, "F1": 0.86, "nll": 5.0, "fits_1x": True},
                    "turna_m3": {"syl": 8, "P": 0.96, "R": 0.70, "F1": 0.81, "nll": 4.7, "fits_1x": i % 2 == 0},
                },
            )
        )
        labels.extend(
            [
                _lbl("c1", i, "llm_fit", zarf_fiil=True, sifat_zarf_eksiltme=True, anlam_kaymasi="yok"),
                _lbl("c1", i, "llm_best_of_n", ozne_dusurme="kisaltma", anlam_kaymasi="hafif_eksik"),
                _lbl("c1", i, "turna_m3", cumle_olay_atma=True, anlam_kaymasi="agir_hata"),
            ]
        )

    records, _ = merge_and_check(items, labels)
    # Sıra bozulsa da paired testler (clip, id) ile eşleşmeli
    records_rev = list(reversed(records))
    summary = summarize_ops(records_rev, n_boot=500, seed=7)

    assert summary["n_records"] == 18
    assert summary["n_labeled_records"] == 18
    assert summary["subsets"]["all_overflow"]["turna_m3"]["n"] == 6
    assert summary["subsets"]["short_lt3s"]["turna_m3"]["n"] == 2
    assert summary["subsets"]["long_ge3s"]["turna_m3"]["n"] == 4

    trn_all = summary["subsets"]["all_overflow"]["turna_m3"]
    assert trn_all["strategies"]["cumle_olay_atma"] == {"count": 6, "rate": 1.0}
    assert trn_all["strategies"]["anlam_kaymasi_agir"] == {"count": 6, "rate": 1.0}
    assert trn_all["mean_ops_per_item"] == 1.0

    fit_all = summary["subsets"]["all_overflow"]["llm_fit"]
    assert fit_all["strategies"]["zarf_fiil"] == {"count": 6, "rate": 1.0}
    assert fit_all["mean_ops_per_item"] == 2.0

    # McNemar: turna_m3 vs llm_fit cumle_olay_atma (6 vs 0 -> p = 2 * 0.5^6 = 0.03125)
    sig = summary["significance"]["all_overflow"]["turna_m3_vs_llm_fit"]
    assert sig["n_pairs"] == 6
    mc_drop = sig["mcnemar"]["cumle_olay_atma"]
    assert mc_drop["a_only"] == 6 and mc_drop["b_only"] == 0
    assert math.isclose(mc_drop["p"], 2.0 * (0.5 ** 6), abs_tol=1e-12)
    assert sig["paired"]["ops_count"]["diff"] == -1.0

    # Strateji-metrik bağlantısı: cumle_olay_atma=True yalnız turna_m3 (P=0.96, R=0.70, NLL=4.7)
    link_drop = summary["strategy_metric_links"]["cumle_olay_atma"]
    assert link_drop["true"]["n"] == 6
    assert link_drop["false"]["n"] == 12
    assert math.isclose(link_drop["true"]["bertscore_P"], 0.96, abs_tol=1e-4)
    assert math.isclose(link_drop["true"]["bertscore_R"], 0.70, abs_tol=1e-4)
    assert link_drop["diff_true_minus_false"]["bertscore_R"] < 0
    assert link_drop["diff_true_minus_false"]["bertscore_P"] > 0

    # Çok seviyeli anlam_kaymasi kırılımı
    assert summary["strategy_metric_links"]["anlam_kaymasi"]["agir_hata"]["n"] == 6
    assert summary["strategy_metric_links"]["anlam_kaymasi"]["hafif_eksik"]["n"] == 6
    assert summary["strategy_metric_links"]["anlam_kaymasi"]["yok"]["n"] == 6


def test_summarize_ops_surface_only() -> None:
    items = [
        _make_item(
            "c1",
            0,
            4.0,
            "Çocuk koşar. Köpek havlar.",
            {
                "llm_fit": "Çocuk koşup havlar.",
                "llm_best_of_n": "Çocuk koşar; köpek havlar.",
                "turna_m3": "Çocuk koşar.",
            },
            {
                "llm_fit": {"syl": 7, "P": 0.9, "R": 0.85, "F1": 0.87, "nll": 5.0},
                "llm_best_of_n": {"syl": 9, "P": 0.99, "R": 0.99, "F1": 0.99, "nll": 4.9},
                "turna_m3": {"syl": 4, "P": 0.95, "R": 0.70, "F1": 0.81, "nll": 4.5},
            },
        )
    ]
    records, discs = merge_and_check(items, [])
    assert discs == []
    summary = summarize_ops(records, n_boot=100, seed=1)
    assert summary["n_labeled_records"] == 0
    assert summary["subsets"]["all_overflow"]["turna_m3"]["sentence_dropped_rate"] == 1.0
    assert summary["subsets"]["all_overflow"]["turna_m3"]["mean_ops_per_item"] is None
    assert summary["subsets"]["all_overflow"]["turna_m3"]["strategies"]["zarf_fiil"]["rate"] is None
    assert "cumle_olay_atma" not in summary["strategy_metric_links"]
    assert "sentence_dropped" in summary["strategy_metric_links"]

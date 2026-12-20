"""AS3 değerlendirme modülü (src/tvacc/as3_eval.py) birim testleri."""
from __future__ import annotations

import math

import pytest

from tvacc.as3_eval import (
    COMPARISONS,
    MCNEMAR_METRICS,
    PAIRED_METRICS,
    mcnemar_exact,
    paired_bootstrap,
    summarize_as3,
    wilcoxon_signed,
)


def test_mcnemar_exact_symmetry_and_zero_discordance() -> None:
    a = [True, True, False, True, False, True]
    b = [True, False, False, False, True, True]
    ab = mcnemar_exact(a, b)
    ba = mcnemar_exact(b, a)

    assert ab["n"] == 6
    assert ab["a_only"] == 2 and ab["b_only"] == 1
    assert ba["a_only"] == 1 and ba["b_only"] == 2
    assert math.isclose(ab["diff"], -ba["diff"], abs_tol=1e-12)
    assert math.isclose(ab["p"], ba["p"], abs_tol=1e-12)

    same = mcnemar_exact(a, a)
    assert same == {"n": 6, "a_only": 0, "b_only": 0, "diff": 0.0, "p": 1.0}


def test_mcnemar_exact_significant_difference() -> None:
    a = [True] * 10 + [True, False]
    b = [False] * 10 + [True, False]
    res = mcnemar_exact(a, b)
    assert res["n"] == 12
    assert res["a_only"] == 10
    assert res["b_only"] == 0
    expected_p = min(1.0, 2.0 * (0.5 ** 10))
    assert math.isclose(res["p"], expected_p, abs_tol=1e-12)
    assert res["p"] < 0.01


def test_mcnemar_exact_length_mismatch() -> None:
    with pytest.raises(ValueError):
        mcnemar_exact([True], [True, False])


def test_paired_bootstrap_determinism_zero_and_positive() -> None:
    a = [0.8, 0.9, 0.7, 0.85, 0.95, 0.88]
    b = [0.6, 0.7, 0.5, 0.65, 0.75, 0.68]

    r1 = paired_bootstrap(a, b, n_boot=1000, seed=123)
    r2 = paired_bootstrap(a, b, n_boot=1000, seed=123)
    assert r1 == r2
    assert r1["n"] == 6
    assert r1["diff"] > 0
    assert r1["ci95_lo"] > 0
    assert r1["ci95_hi"] > 0
    assert r1["p_two_sided"] < 0.05

    zero = paired_bootstrap(a, a, n_boot=1000, seed=42)
    assert zero["diff"] == 0.0
    assert zero["ci95_lo"] == 0.0
    assert zero["ci95_hi"] == 0.0
    assert zero["p_two_sided"] == 1.0


def test_paired_bootstrap_skips_none() -> None:
    res = paired_bootstrap([1.0, None, 3.0, 5.0], [0.0, 2.0, 1.0, 2.0], n_boot=500, seed=7)
    assert res["n"] == 3
    assert math.isclose(res["mean_a"], 3.0, abs_tol=1e-12)
    assert math.isclose(res["mean_b"], 1.0, abs_tol=1e-12)


def test_wilcoxon_signed_edge_and_positive() -> None:
    assert wilcoxon_signed([1.0], [0.0]) == {"n": 1, "n_nonzero": 1, "stat": 0.0, "p": 1.0}
    assert wilcoxon_signed([2.0, 3.0, 4.0], [2.0, 3.0, 4.0]) == {"n": 3, "n_nonzero": 0, "stat": 0.0, "p": 1.0}

    a = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    b = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
    res = wilcoxon_signed(a, b)
    assert res["n"] == 8 and res["n_nonzero"] == 8
    assert res["p"] < 0.02


def _make_row(clip: str, gid: int, dur: float, orig_syl: int, max_syl: int) -> dict:
    orig = "Kısa saçlı çocuk mavi kapıya doğru koşuyor."
    is_ov = orig_syl > max_syl
    return {
        "clip": clip,
        "id": gid,
        "duration": dur,
        "avail_sec": dur - 0.15,
        "max_syl": max_syl,
        "original": orig,
        "original_syl": orig_syl,
        "is_overflow": is_ov,
        "original_fluency": {"nll": 3.0, "ppl": math.exp(3.0)},
        "tts_only": {
            "text": orig,
            "syl": orig_syl,
            "syl_fits": not is_ov,
            "attempts": 0,
            "fits_1x": False,
            "fits_fast": not is_ov,
            "applied_rate": 1.2 if is_ov else 1.0,
            "needed_rate": 1.4 if is_ov else 0.9,
            "kept_verb": True,
            "kip_kaymasi": False,
            "bozuk_bicim": False,
            "bertscore": {"P": 1.0, "R": 1.0, "F1": 1.0},
            "nll": 3.0,
            "ppl": math.exp(3.0),
            "gen_sec": 0.0,
        },
        "llm_fit": {
            "text": "Çocuk kapıya koşuyor." if is_ov else orig,
            "syl": max_syl if is_ov else orig_syl,
            "syl_fits": True,
            "attempts": 2 if is_ov else 0,
            "attempt1_fits": False if is_ov else True,
            "fits_1x": False,
            "fits_fast": True,
            "applied_rate": 1.1,
            "needed_rate": 1.1,
            "kept_verb": True,
            "kip_kaymasi": False,
            "bozuk_bicim": False,
            "bertscore": {"P": 0.90, "R": 0.85, "F1": 0.874},
            "nll": 3.2,
            "ppl": math.exp(3.2),
            "gen_sec": 1.5 if is_ov else 0.0,
        },
        "llm_best_of_n": {
            "text": "" if (clip == "clip_b" and is_ov) else ("Çocuk koşuyor." if is_ov else orig),
            "syl": 0 if (clip == "clip_b" and is_ov) else (max_syl - 1 if is_ov else orig_syl),
            "syl_fits": not (clip == "clip_b" and is_ov),
            "attempts": 1 if is_ov else 0,
            "attempt1_fits": not (clip == "clip_b" and is_ov),
            "fits_1x": True,
            "fits_fast": True,
            "applied_rate": 1.0,
            "needed_rate": 0.8,
            "kept_verb": not (clip == "clip_b" and is_ov),
            "kip_kaymasi": False,
            "bozuk_bicim": False,
            "bertscore": {"P": 0.88, "R": 0.82, "F1": 0.849},
            "nll": None if (clip == "clip_b" and is_ov) else 3.4,
            "ppl": None if (clip == "clip_b" and is_ov) else math.exp(3.4),
            "gen_sec": 1.0 if is_ov else 0.0,
        },
        "turna_m3": {
            "text": "Çocuk kapıya koşuyor." if is_ov else orig,
            "syl": max_syl if is_ov else orig_syl,
            "syl_fits": True,
            "attempts": 1 if is_ov else 0,
            "attempt1_fits": True,
            "fits_1x": True,
            "fits_fast": True,
            "applied_rate": 1.0,
            "needed_rate": 0.9,
            "kept_verb": True,
            "kip_kaymasi": clip == "clip_a" and is_ov,
            "bozuk_bicim": clip == "clip_b" and is_ov,
            "bertscore": {"P": 0.91, "R": 0.86, "F1": 0.884},
            "nll": 3.1,
            "ppl": math.exp(3.1),
            "gen_sec": 0.4 if is_ov else 0.0,
        },
    }


def test_summarize_as3_subsets_metrics_and_significance() -> None:
    rows = [
        _make_row("clip_a", 0, 2.2, 20, 12),   # overflow, short
        _make_row("clip_a", 1, 5.0, 20, 25),   # non-overflow, long
        _make_row("clip_b", 2, 4.5, 30, 20),   # overflow, long
        _make_row("clip_b", 3, 2.5, 10, 14),   # non-overflow, short
    ]
    res = summarize_as3(rows, n_boot=200, seed=42)
    s = res["summary"]

    assert s["all"]["tts_only"]["n"] == 4
    assert s["overflow"]["tts_only"]["n"] == 2
    assert s["short_lt3s"]["all"]["tts_only"]["n"] == 2
    assert s["short_lt3s"]["overflow"]["tts_only"]["n"] == 1
    assert s["long_ge3s"]["all"]["tts_only"]["n"] == 2
    assert s["long_ge3s"]["overflow"]["tts_only"]["n"] == 1
    assert set(s["by_clip"].keys()) == {"clip_a", "clip_b"}
    assert s["by_clip"]["clip_a"]["all"]["tts_only"]["n"] == 2
    assert s["by_clip"]["clip_a"]["overflow"]["tts_only"]["n"] == 1

    ov_llm_fit = s["overflow"]["llm_fit"]
    ov_bon = s["overflow"]["llm_best_of_n"]
    ov_turna = s["overflow"]["turna_m3"]
    assert ov_llm_fit["total_llm_calls"] == 4
    assert ov_llm_fit["attempt1_fit_rate"] == 0.0
    assert ov_bon["empty_rate"] == 0.5
    assert ov_bon["total_llm_calls"] == 2
    assert ov_turna["total_llm_calls"] == 0
    assert ov_turna["total_attempts"] == 2
    assert ov_turna["attempt1_fit_rate"] == 1.0
    assert ov_turna["kip_kaymasi_rate"] == 0.5
    assert ov_turna["bozuk_bicim_rate"] == 0.5
    assert s["overflow"]["tts_only"]["copy_rate"] == 1.0
    assert s["overflow"]["tts_only"]["attempt1_fit_rate"] is None

    for scope in ("overflow", "all"):
        sig = res["significance"][scope]
        for a_name, b_name in COMPARISONS:
            key = f"{a_name}_vs_{b_name}"
            assert key in sig
            for m in MCNEMAR_METRICS:
                assert {"n", "a_only", "b_only", "diff", "p"} <= set(sig[key]["mcnemar"][m])
            for m in PAIRED_METRICS:
                assert "bootstrap" in sig[key]["paired"][m]
                assert "wilcoxon" in sig[key]["paired"][m]

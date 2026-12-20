"""AS3 değerlendirme modülü: kesin/eşleşmiş istatistiksel testler, yerel Türkçe GPT-2 akıcılık ve özetleme."""
from __future__ import annotations

import gc
import math
import statistics
from typing import Any

import numpy as np

METHODS: tuple[str, ...] = ("tts_only", "llm_fit", "llm_best_of_n", "turna_m3")
LLM_METHODS: tuple[str, ...] = ("llm_fit", "llm_best_of_n")
COMPARISONS: tuple[tuple[str, str], ...] = (
    ("turna_m3", "tts_only"),
    ("turna_m3", "llm_fit"),
    ("turna_m3", "llm_best_of_n"),
    ("llm_best_of_n", "llm_fit"),
)
MCNEMAR_METRICS: tuple[str, ...] = ("syl_fit", "tts_1x_fit", "tts_12x_fit")
PAIRED_METRICS: tuple[str, ...] = ("bertscore_P", "bertscore_R", "bertscore_F1", "applied_rate", "syl", "nll")
MAX_PPL = 1e6


def _log_binom_pmf(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) - n * math.log(2.0)


def mcnemar_exact(a: list[bool], b: list[bool]) -> dict[str, int | float]:
    """Eşleşmiş ikili ölçümler için kesin iki yönlü binom McNemar testi (math.comb ile)."""
    if len(a) != len(b):
        raise ValueError(f"Uzunluklar eşit olmalı: len(a)={len(a)}, len(b)={len(b)}")
    n = len(a)
    if n == 0:
        return {"n": 0, "a_only": 0, "b_only": 0, "diff": 0.0, "p": 1.0}

    a_bool = [bool(x) for x in a]
    b_bool = [bool(y) for y in b]
    a_only = sum(1 for x, y in zip(a_bool, b_bool) if x and not y)
    b_only = sum(1 for x, y in zip(a_bool, b_bool) if not x and y)
    diff = (sum(a_bool) - sum(b_bool)) / n

    discordant = a_only + b_only
    if discordant == 0:
        p = 1.0
    else:
        k = min(a_only, b_only)
        if discordant <= 1000:
            tail = sum(math.comb(discordant, i) for i in range(k + 1)) * (0.5 ** discordant)
        else:
            tail = sum(math.exp(_log_binom_pmf(discordant, i)) for i in range(k + 1))
        p = min(1.0, 2.0 * tail)

    return {"n": n, "a_only": a_only, "b_only": b_only, "diff": float(diff), "p": float(p)}


def _valid_pairs(a: list[float | None], b: list[float | None]) -> list[tuple[float, float]]:
    if len(a) != len(b):
        raise ValueError(f"Uzunluklar eşit olmalı: len(a)={len(a)}, len(b)={len(b)}")
    pairs: list[tuple[float, float]] = []
    for x, y in zip(a, b):
        if x is None or y is None:
            continue
        fx, fy = float(x), float(y)
        if math.isfinite(fx) and math.isfinite(fy):
            pairs.append((fx, fy))
    return pairs


def paired_bootstrap(
    a: list[float | None],
    b: list[float | None],
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, int | float | None]:
    """Eşleşmiş sürekli metrikler için bootstrap %95 güven aralığı ve iki yönlü p-değeri."""
    if n_boot < 1:
        raise ValueError(f"n_boot >= 1 olmalı: {n_boot}")
    pairs = _valid_pairs(a, b)
    n = len(pairs)
    if n == 0:
        return {
            "n": 0,
            "mean_a": None,
            "mean_b": None,
            "diff": None,
            "ci95_lo": None,
            "ci95_hi": None,
            "p_two_sided": None,
        }

    arr_a = np.array([p[0] for p in pairs], dtype=float)
    arr_b = np.array([p[1] for p in pairs], dtype=float)
    diffs = arr_a - arr_b
    mean_a = float(arr_a.mean())
    mean_b = float(arr_b.mean())
    obs_diff = float(diffs.mean())

    if n == 1 or np.all(diffs == 0.0):
        return {
            "n": n,
            "mean_a": mean_a,
            "mean_b": mean_b,
            "diff": obs_diff,
            "ci95_lo": obs_diff,
            "ci95_hi": obs_diff,
            "p_two_sided": 1.0,
        }

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    boot_means = diffs[idx].mean(axis=1)
    ci_lo, ci_hi = np.quantile(boot_means, [0.025, 0.975])
    p_le = (int(np.sum(boot_means <= 0.0)) + 1) / (n_boot + 1)
    p_ge = (int(np.sum(boot_means >= 0.0)) + 1) / (n_boot + 1)
    p_two_sided = min(1.0, 2.0 * min(p_le, p_ge))

    return {
        "n": n,
        "mean_a": mean_a,
        "mean_b": mean_b,
        "diff": obs_diff,
        "ci95_lo": float(ci_lo),
        "ci95_hi": float(ci_hi),
        "p_two_sided": float(p_two_sided),
    }


def wilcoxon_signed(a: list[float | None], b: list[float | None]) -> dict[str, int | float | None]:
    """Eşleşmiş Wilcoxon işaretli sıra testi (zero_method='wilcox'; tüm farklar 0/n<2 ise stat=0, p=1)."""
    pairs = _valid_pairs(a, b)
    n = len(pairs)
    diffs = [x - y for x, y in pairs]
    n_nonzero = sum(1 for d in diffs if d != 0.0)
    if n < 2 or n_nonzero == 0:
        return {"n": n, "n_nonzero": n_nonzero, "stat": 0.0, "p": 1.0}

    arr_a = [p[0] for p in pairs]
    arr_b = [p[1] for p in pairs]
    try:
        from scipy.stats import wilcoxon
    except ImportError:
        # Normal yaklaşım (bağ düzeltmesi olmadan basit yedek)
        abs_d = sorted((abs(d), 1 if d > 0 else -1) for d in diffs if d != 0.0)
        w_plus = 0.0
        i = 0
        while i < len(abs_d):
            j = i
            while j < len(abs_d) and abs_d[j][0] == abs_d[i][0]:
                j += 1
            avg_rank = (i + 1 + j) / 2.0
            for k in range(i, j):
                if abs_d[k][1] > 0:
                    w_plus += avg_rank
            i = j
        w_minus = n_nonzero * (n_nonzero + 1) / 2.0 - w_plus
        stat = min(w_plus, w_minus)
        mean_w = n_nonzero * (n_nonzero + 1) / 4.0
        std_w = math.sqrt(n_nonzero * (n_nonzero + 1) * (2 * n_nonzero + 1) / 24.0)
        z = (stat - mean_w) / std_w if std_w > 0 else 0.0
        p = min(1.0, math.erfc(abs(z) / math.sqrt(2.0)))
        return {"n": n, "n_nonzero": n_nonzero, "stat": float(stat), "p": float(p)}

    res = wilcoxon(arr_a, arr_b, zero_method="wilcox")
    return {
        "n": n,
        "n_nonzero": n_nonzero,
        "stat": float(res.statistic),
        "p": float(res.pvalue),
    }


def compute_turkish_fluency(
    texts: list[str],
    model_id: str = "ytu-ce-cosmos/turkish-gpt2",
    fallback_model_id: str = "redrussianarmy/gpt2-turkish-cased",
    device: str | None = None,
) -> tuple[str, list[dict[str, float | int | None]]]:
    """Yerel Türkçe causal LM ile metin başına ortalama token NLL ve PPL döndürür."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from tvacc.turna_compress import _patch_hf

    _patch_hf()
    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")

    candidates = [model_id]
    if fallback_model_id and fallback_model_id != model_id:
        candidates.append(fallback_model_id)

    used_id = ""
    tokenizer = None
    model = None
    last_err: Exception | None = None
    for cand_id in candidates:
        try:
            tokenizer = AutoTokenizer.from_pretrained(cand_id)
            model = AutoModelForCausalLM.from_pretrained(cand_id).to(dev).eval()
            used_id = cand_id
            break
        except Exception as exc:  # ilk model erişilemez/bozuksa yedek modele geç
            last_err = exc
    if model is None or tokenizer is None:
        raise RuntimeError(f"Türkçe GPT-2 modelleri yüklenemedi: {candidates}") from last_err

    max_len = int(getattr(model.config, "n_positions", 1024) or 1024)
    unique_texts = sorted({(t or "").strip() for t in texts if (t or "").strip()})
    cache: dict[str, dict[str, float | int | None]] = {}

    try:
        with torch.no_grad():
            for txt in unique_texts:
                enc = tokenizer(txt, return_tensors="pt", truncation=True, max_length=max_len)
                input_ids = enc["input_ids"].to(dev)
                n_tokens = int(input_ids.shape[-1])
                if n_tokens < 2:
                    cache[txt] = {"nll": None, "ppl": None, "tokens": n_tokens}
                    continue
                out = model(input_ids=input_ids, labels=input_ids)
                nll = float(out.loss.item())
                if not math.isfinite(nll):
                    cache[txt] = {"nll": None, "ppl": None, "tokens": n_tokens}
                else:
                    ppl = MAX_PPL if nll > math.log(MAX_PPL) else min(math.exp(nll), MAX_PPL)
                    cache[txt] = {"nll": nll, "ppl": ppl, "tokens": n_tokens}
    finally:
        del model
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    results = [
        dict(cache[(t or "").strip()])
        if (t or "").strip() in cache
        else {"nll": None, "ppl": None, "tokens": 0}
        for t in texts
    ]
    return used_id, results


def _mean_or_none(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 4) if vals else None


def _get_nll(rec: dict[str, Any]) -> float | None:
    if "nll" in rec:
        return rec["nll"]
    fl = rec.get("fluency")
    return fl.get("nll") if isinstance(fl, dict) else None


def _get_ppl(rec: dict[str, Any]) -> float | None:
    if "ppl" in rec:
        return rec["ppl"]
    fl = rec.get("fluency")
    return fl.get("ppl") if isinstance(fl, dict) else None


def _get_bs(rec: dict[str, Any], key: str) -> float | None:
    bs = rec.get("bertscore")
    if isinstance(bs, dict) and bs.get(key) is not None:
        return float(bs[key])
    alt = rec.get(f"bertscore_{key}")
    return float(alt) if alt is not None else None


def _is_overflow_row(row: dict[str, Any]) -> bool:
    if "is_overflow" in row:
        return bool(row["is_overflow"])
    return int(row.get("original_syl", 0)) > int(row.get("max_syl", 0))


def _is_copy(row: dict[str, Any], rec: dict[str, Any]) -> bool:
    if "is_copy" in rec:
        return bool(rec["is_copy"])
    txt = (rec.get("text") or "").strip()
    orig = (row.get("original") or "").strip()
    return bool(txt) and txt == orig


def _is_attempt1_fit(method: str, rec: dict[str, Any]) -> bool | None:
    if method == "tts_only":
        return None
    if "attempt1_fits" in rec:
        val = rec["attempt1_fits"]
        return None if val is None else bool(val)
    attempts = int(rec.get("attempts", 0) or 0)
    syl_fits = bool(rec.get("syl_fits", False))
    if attempts == 0:
        return syl_fits
    return attempts == 1 and syl_fits


def _extract_paired_values(rows: list[dict[str, Any]], method: str, metric: str) -> list[float | None]:
    vals: list[float | None] = []
    for row in rows:
        rec = row[method]
        if metric == "bertscore_P":
            vals.append(_get_bs(rec, "P"))
        elif metric == "bertscore_R":
            vals.append(_get_bs(rec, "R"))
        elif metric == "bertscore_F1":
            vals.append(_get_bs(rec, "F1"))
        elif metric == "applied_rate":
            v = rec.get("applied_rate")
            vals.append(float(v) if v is not None else None)
        elif metric == "syl":
            v = rec.get("syl")
            vals.append(float(v) if v is not None else None)
        elif metric == "nll":
            v = _get_nll(rec)
            vals.append(float(v) if v is not None else None)
        else:
            raise ValueError(f"Bilinmeyen metrik: {metric}")
    return vals


def _extract_binary_values(rows: list[dict[str, Any]], method: str, metric: str) -> list[bool]:
    if metric == "syl_fit":
        return [bool(r[method].get("syl_fits", False)) for r in rows]
    if metric == "tts_1x_fit":
        return [bool(r[method].get("fits_1x", False)) for r in rows]
    if metric == "tts_12x_fit":
        return [bool(r[method].get("fits_fast", False)) for r in rows]
    raise ValueError(f"Bilinmeyen ikili metrik: {metric}")


def _summarize_method(rows: list[dict[str, Any]], method: str) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {
            "n": 0,
            "syl_fit_rate": None,
            "attempt1_fit_rate": None,
            "tts_1x_fit_rate": None,
            "tts_12x_fit_rate": None,
            "mean_rate": None,
            "mean_needed_rate": None,
            "mean_syl": None,
            "mean_compression_ratio": None,
            "kept_verb_rate": None,
            "kip_kaymasi_rate": None,
            "bozuk_bicim_rate": None,
            "empty_rate": None,
            "copy_rate": None,
            "bertscore_P": None,
            "bertscore_R": None,
            "bertscore_F1": None,
            "mean_nll": None,
            "median_ppl": None,
            "total_llm_calls": 0,
            "total_attempts": 0,
            "mean_gen_sec": None,
        }

    recs = [r[method] for r in rows]
    att1_vals = [v for r in recs if (v := _is_attempt1_fit(method, r)) is not None]
    needed_vals = [float(r["needed_rate"]) for r in recs if r.get("needed_rate") is not None]
    rate_vals = [float(r["applied_rate"]) for r in recs if r.get("applied_rate") is not None]
    syl_vals = [float(r.get("syl", 0)) for r in recs]
    comp_vals = [
        float(r.get("syl", 0)) / float(row["original_syl"])
        for row, r in zip(rows, recs)
        if float(row.get("original_syl", 0)) > 0
    ]
    bs_p = [v for r in recs if (v := _get_bs(r, "P")) is not None]
    bs_r = [v for r in recs if (v := _get_bs(r, "R")) is not None]
    bs_f1 = [v for r in recs if (v := _get_bs(r, "F1")) is not None]
    nll_vals = [float(v) for r in recs if (v := _get_nll(r)) is not None]
    ppl_vals = [float(v) for r in recs if (v := _get_ppl(r)) is not None]
    gen_vals = [float(r["gen_sec"]) for r in recs if r.get("gen_sec") is not None]

    total_attempts = sum(int(r.get("attempts", 0) or 0) for r in recs)
    total_llm_calls = total_attempts if method in LLM_METHODS else 0

    return {
        "n": n,
        "syl_fit_rate": round(sum(bool(r.get("syl_fits", False)) for r in recs) / n, 4),
        "attempt1_fit_rate": round(sum(att1_vals) / len(att1_vals), 4) if att1_vals else None,
        "tts_1x_fit_rate": round(sum(bool(r.get("fits_1x", False)) for r in recs) / n, 4),
        "tts_12x_fit_rate": round(sum(bool(r.get("fits_fast", False)) for r in recs) / n, 4),
        "mean_rate": _mean_or_none(rate_vals),
        "mean_needed_rate": _mean_or_none(needed_vals),
        "mean_syl": _mean_or_none(syl_vals),
        "mean_compression_ratio": _mean_or_none(comp_vals),
        "kept_verb_rate": round(sum(bool(r.get("kept_verb", False)) for r in recs) / n, 4),
        "kip_kaymasi_rate": round(sum(bool(r.get("kip_kaymasi", False)) for r in recs) / n, 4),
        "bozuk_bicim_rate": round(sum(bool(r.get("bozuk_bicim", False)) for r in recs) / n, 4),
        "empty_rate": round(sum(not (r.get("text") or "").strip() for r in recs) / n, 4),
        "copy_rate": round(sum(_is_copy(row, r) for row, r in zip(rows, recs)) / n, 4),
        "bertscore_P": _mean_or_none(bs_p),
        "bertscore_R": _mean_or_none(bs_r),
        "bertscore_F1": _mean_or_none(bs_f1),
        "mean_nll": _mean_or_none(nll_vals),
        "median_ppl": round(float(statistics.median(ppl_vals)), 4) if ppl_vals else None,
        "total_llm_calls": total_llm_calls,
        "total_attempts": total_attempts,
        "mean_gen_sec": _mean_or_none(gen_vals),
    }


def _summarize_subset(rows: list[dict[str, Any]], methods: tuple[str, ...] = METHODS) -> dict[str, Any]:
    out: dict[str, Any] = {m: _summarize_method(rows, m) for m in methods}
    orig_nlls: list[float] = []
    orig_ppls: list[float] = []
    for row in rows:
        fl = row.get("original_fluency")
        if isinstance(fl, dict):
            if fl.get("nll") is not None:
                orig_nlls.append(float(fl["nll"]))
            if fl.get("ppl") is not None:
                orig_ppls.append(float(fl["ppl"]))
    if orig_nlls or orig_ppls:
        out["original_reference"] = {
            "n": len(rows),
            "mean_nll": _mean_or_none(orig_nlls),
            "median_ppl": round(float(statistics.median(orig_ppls)), 4) if orig_ppls else None,
        }
    return out


def _compute_significance(
    rows: list[dict[str, Any]],
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for a_name, b_name in COMPARISONS:
        label = f"{a_name}_vs_{b_name}"
        mc = {
            metric: mcnemar_exact(
                _extract_binary_values(rows, a_name, metric),
                _extract_binary_values(rows, b_name, metric),
            )
            for metric in MCNEMAR_METRICS
        }
        paired = {}
        for metric in PAIRED_METRICS:
            av = _extract_paired_values(rows, a_name, metric)
            bv = _extract_paired_values(rows, b_name, metric)
            paired[metric] = {
                "bootstrap": paired_bootstrap(av, bv, n_boot=n_boot, seed=seed),
                "wilcoxon": wilcoxon_signed(av, bv),
            }
        out[label] = {"mcnemar": mc, "paired": paired}
    return out


def summarize_as3(
    rows: list[dict[str, Any]],
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    """AS3 tüm kırılım özetlerini (all, overflow, short/long, by_clip) ve anlamlılık testlerini üretir."""
    all_rows = [r for r in rows if (r.get("original") or "").strip()]
    overflow_rows = [r for r in all_rows if _is_overflow_row(r)]

    short_all = [r for r in all_rows if float(r.get("duration", 0.0)) < 3.0]
    short_ov = [r for r in overflow_rows if float(r.get("duration", 0.0)) < 3.0]
    long_all = [r for r in all_rows if float(r.get("duration", 0.0)) >= 3.0]
    long_ov = [r for r in overflow_rows if float(r.get("duration", 0.0)) >= 3.0]

    clips = sorted({str(r.get("clip", "")) for r in all_rows})
    by_clip = {
        clip: {
            "all": _summarize_subset([r for r in all_rows if str(r.get("clip", "")) == clip]),
            "overflow": _summarize_subset([r for r in overflow_rows if str(r.get("clip", "")) == clip]),
        }
        for clip in clips
    }

    return {
        "summary": {
            "all": _summarize_subset(all_rows),
            "overflow": _summarize_subset(overflow_rows),
            "short_lt3s": {
                "all": _summarize_subset(short_all),
                "overflow": _summarize_subset(short_ov),
            },
            "long_ge3s": {
                "all": _summarize_subset(long_all),
                "overflow": _summarize_subset(long_ov),
            },
            "by_clip": by_clip,
        },
        "significance": {
            "overflow": _compute_significance(overflow_rows, n_boot=n_boot, seed=seed),
            "all": _compute_significance(all_rows, n_boot=n_boot, seed=seed),
        },
    }

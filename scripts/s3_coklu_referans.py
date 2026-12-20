"""#21 İkinci insan referansı (P2), insan–insan tavanı ve çoklu-referans değerlendirmesi.

Çalıştırma:
  .\\.venv\\Scripts\\python.exe scripts/s3_coklu_referans.py

Girdiler:
  - data/annotations/s3_referans_faruk.xlsx (ana, 12 boşluk)
  - data/annotations/s3_referans_ondeneme_faruk.xlsx (ön deneme, 7 boşluk)
  - data/annotations/s3_referans_puanlayici2.xlsx (P2, 19 boşluk)
  - data/annotations/s3_puanlama_faruk.xlsx (ana, 36 uzman puanı)
  - data/annotations/s3_ondeneme.xlsx (ön deneme, 21 uzman puanı)
  - data/interim/srl_cache.json (Faruk ve S0/S1/S2 önbellekte; yalnız P2'nin 18 dolu cümlesi çıkarılır)

Çıktı:
  - data/processed/s3_coklu_referans.json
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Callable

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")

from s3_puanlama import CLIPS, find  # noqa: E402
from s3_srl_v2_deney import (  # noqa: E402
    DEFAULT_HUMAN_XLSX,
    DEFAULT_REF_XLSX,
    HUMAN_DIMS,
    ONDENEME_HUMAN_XLSX,
    SYSTEMS,
    TARGET_DIMS,
    clustered_bootstrap_delta_rho,
    load_human_scores,
    partial_spearman,
    rank_order,
)
from srl_score import CACHE, clip_frames, xlsx_frames  # noqa: E402
from tvacc import srl  # noqa: E402
from tvacc.ref_metrics import (  # noqa: E402
    BERTURK_LAYER,
    BERTURK_MODEL,
    bertscore_pairs,
    bleu_chrf_corpus,
    bleu_chrf_pair,
    load_human_references,
    spearman,
)
from tvacc.srl_metric import score  # noqa: E402

ONDENEME_REF_XLSX = Path("data/annotations/s3_referans_ondeneme_faruk.xlsx")
P2_REF_XLSX = Path("data/annotations/s3_referans_puanlayici2.xlsx")
OUT_JSON = Path("data/processed/s3_coklu_referans.json")
EMPTY_P2_GAP = ("teamul_3HFwnZfNlSs_300", 15)

REF_MODES = ("tek_faruk", "tek_p2", "coklu_max")
METRIC_SPECS = (
    ("SRL V0 F1", "srl_f1"),
    ("BLEU-4", "bleu"),
    ("chrF3", "chrf"),
    ("BERTScore F1", "bertscore_f1"),
)


def max_opt(a: float | None, b: float | None) -> float | None:
    """İki isteğe bağlı skordan büyük olanı döndürür; biri None ise diğerini verir."""
    if a is None:
        return b
    if b is None:
        return a
    return a if a >= b else b


def pair_metric_or_none(
    cand: str,
    ref: str,
    fn: Callable[[str, str], float],
) -> float | None:
    """İkisi de boşsa None, yalnız biri boşsa 0.0, ikisi de doluysa fn(cand, ref)."""
    cs, rs = (cand or "").strip(), (ref or "").strip()
    if not cs and not rs:
        return None
    if not cs or not rs:
        return 0.0
    return float(fn(cs, rs))


def pick_best_srl_ref(
    cand_f: list[dict],
    faruk_f: list[dict],
    p2_f: list[dict],
) -> tuple[dict | None, dict | None, str | None, list[dict] | None]:
    """Faruk ve P2 SRL V0 skorlarını hesaplayıp daha yüksek F1 veren referansın çerçevelerini seçer.

    Eşitlikte 'esit' etiketi döndürülür ve mikro-toplam için Faruk referansı tercih edilir.
    """
    sc_f = score([(cand_f, faruk_f)])
    sc_p = score([(cand_f, p2_f)])
    if sc_f is None and sc_p is None:
        return None, None, None, None
    if sc_f is None:
        return None, sc_p, "p2", p2_f
    if sc_p is None:
        return sc_f, None, "faruk", faruk_f
    if sc_f["F1"] > sc_p["F1"]:
        return sc_f, sc_p, "faruk", faruk_f
    if sc_p["F1"] > sc_f["F1"]:
        return sc_f, sc_p, "p2", p2_f
    return sc_f, sc_p, "esit", faruk_f


def _mean_opt(values: list[float | None]) -> float | None:
    valid = [float(v) for v in values if v is not None and not math.isnan(float(v))]
    return (sum(valid) / len(valid)) if valid else None


def _avg_dicts(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
    return {k: (a[k] + b[k]) / 2.0 for k in a}


def _bs_mean(pairs: list[tuple[str, str]], bs_lookup: dict[tuple[str, str], dict[str, float]]) -> dict[str, float]:
    valid = [bs_lookup[(c.strip(), r.strip())] for c, r in pairs if c.strip() or r.strip()]
    if not valid:
        return {"P": 0.0, "R": 0.0, "F1": 0.0}
    n = len(valid)
    return {k: sum(x[k] for x in valid) / n for k in ("P", "R", "F1")}


def compute_ceiling(
    gap_items: list[dict],
    bs_lookup: dict[tuple[str, str], dict[str, float]],
) -> dict:
    """Verilen boşluk listesi için Faruk ↔ P2 insan–insan tavan metriklerini hesaplar."""
    p2_vs_faruk_frames = [(it["p2_frames"], it["faruk_frames"]) for it in gap_items]
    faruk_vs_p2_frames = [(it["faruk_frames"], it["p2_frames"]) for it in gap_items]
    p2_vs_faruk_texts = [(it["p2_text"], it["faruk_text"]) for it in gap_items]
    faruk_vs_p2_texts = [(it["faruk_text"], it["p2_text"]) for it in gap_items]

    bc_p2_f = bleu_chrf_corpus(p2_vs_faruk_texts)
    bc_f_p2 = bleu_chrf_corpus(faruk_vs_p2_texts)
    bs_p2_f = _bs_mean(p2_vs_faruk_texts, bs_lookup)
    bs_f_p2 = _bs_mean(faruk_vs_p2_texts, bs_lookup)

    return {
        "n_gaps": len(gap_items),
        "srl_v0": {
            "p2_vs_faruk": score(p2_vs_faruk_frames),
            "faruk_vs_p2": score(faruk_vs_p2_frames),
        },
        "bleu_chrf": {
            "p2_vs_faruk": bc_p2_f,
            "faruk_vs_p2": bc_f_p2,
            "ortalama": _avg_dicts(bc_p2_f, bc_f_p2),
        },
        "bertscore": {
            "p2_vs_faruk": bs_p2_f,
            "faruk_vs_p2": bs_f_p2,
            "ortalama": _avg_dicts(bs_p2_f, bs_f_p2),
        },
    }


def extract_frames_with_cache(
    faruk_ana: dict[str, dict[int, str]],
    faruk_ond: dict[str, dict[int, str]],
    p2_refs: dict[str, dict[int, str]],
    cache_path: Path = CACHE,
) -> tuple[
    dict[str, dict[int, list[dict]]],
    dict[str, dict[int, list[dict]]],
    dict[str, dict[int, list[dict]]],
    dict[str, dict[str, dict[int, list[dict]]]],
    list[str],
]:
    """Faruk ve aday çerçevelerini API kapalı okur; yalnız P2 için eksik SRL çıkarımına izin verir."""
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    orig_extract = srl.extract

    def _forbid_api(sents, context=()):
        raise RuntimeError(
            f"Önbellekte eksik Faruk/aday SRL çıkarımı var; API çağrısı kapalı ({len(sents)} cümle). İlk: {sents[0]!r}"
        )

    srl.extract = _forbid_api
    try:
        faruk_ana_frames = {clip: xlsx_frames(faruk_ana, clip, cache) for clip in sorted(faruk_ana)}
        faruk_ond_frames = {clip: xlsx_frames(faruk_ond, clip, cache) for clip in sorted(faruk_ond)}
        cand_frames = {
            clip: {sysname: clip_frames(clip, sysname, cache) for sysname in SYSTEMS}
            for clip in CLIPS
        }
    finally:
        srl.extract = orig_extract

    before_keys = set(cache)
    p2_frames: dict[str, dict[int, list[dict]]] = {}
    try:
        for clip in sorted(p2_refs):
            p2_frames[clip] = xlsx_frames(p2_refs, clip, cache)
    finally:
        new_keys = sorted(set(cache) - before_keys)
        if new_keys:
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    return faruk_ana_frames, faruk_ond_frames, p2_frames, cand_frames, new_keys


def build_gap_items(
    faruk_refs: dict[str, dict[int, str]],
    faruk_frames: dict[str, dict[int, list[dict]]],
    p2_refs: dict[str, dict[int, str]],
    p2_frames: dict[str, dict[int, list[dict]]],
) -> list[dict]:
    items: list[dict] = []
    for clip in sorted(faruk_refs):
        for gap in sorted(faruk_refs[clip]):
            if gap not in p2_refs.get(clip, {}):
                raise KeyError(f"P2 referansı eksik: {clip} #{gap}")
            items.append(
                {
                    "clip": clip,
                    "gap": gap,
                    "faruk_text": faruk_refs[clip][gap],
                    "p2_text": p2_refs[clip][gap],
                    "faruk_frames": faruk_frames[clip].get(gap, []),
                    "p2_frames": p2_frames[clip].get(gap, []),
                }
            )
    return items


def evaluate_slice(
    name: str,
    gap_items: list[dict],
    cand_texts: dict[str, dict[str, dict[int, str]]],
    cand_frames: dict[str, dict[str, dict[int, list[dict]]]],
    human_scores: dict[tuple[str, int, str], dict[str, float | None]],
    bs_lookup: dict[tuple[str, str], dict[str, float]],
    n_boot: int = 10000,
    seed: int = 42,
) -> dict:
    """Bir dilim (ana / ondeneme / birlesik) için satır, sistem, korelasyon, bootstrap ve kısmi Spearman."""
    rows: list[dict] = []
    best_micro_pairs: dict[str, list[tuple[list[dict], list[dict]]]] = {s: [] for s in SYSTEMS}
    faruk_micro_pairs: dict[str, list[tuple[list[dict], list[dict]]]] = {s: [] for s in SYSTEMS}
    p2_micro_pairs: dict[str, list[tuple[list[dict], list[dict]]]] = {s: [] for s in SYSTEMS}

    for it in gap_items:
        clip, gap = it["clip"], it["gap"]
        ft, pt = it["faruk_text"], it["p2_text"]
        ff, pf = it["faruk_frames"], it["p2_frames"]

        for s in SYSTEMS:
            cand = cand_texts[clip][s].get(gap, "")
            cf = cand_frames[clip][s].get(gap, [])

            sc_f, sc_p, best_srl_ref, best_ref_f = pick_best_srl_ref(cf, ff, pf)
            faruk_micro_pairs[s].append((cf, ff))
            p2_micro_pairs[s].append((cf, pf))
            if best_ref_f is not None:
                best_micro_pairs[s].append((cf, best_ref_f))

            bc_f_pair = bleu_chrf_pair(cand, ft)
            bc_p_pair = bleu_chrf_pair(cand, pt)

            bleu_f = pair_metric_or_none(cand, ft, lambda _c, _r: bc_f_pair["bleu"])
            bleu_p = pair_metric_or_none(cand, pt, lambda _c, _r: bc_p_pair["bleu"])
            chrf_f = pair_metric_or_none(cand, ft, lambda _c, _r: bc_f_pair["chrf"])
            chrf_p = pair_metric_or_none(cand, pt, lambda _c, _r: bc_p_pair["chrf"])
            bs_f = pair_metric_or_none(cand, ft, lambda c, r: bs_lookup[(c, r)]["F1"])
            bs_p = pair_metric_or_none(cand, pt, lambda c, r: bs_lookup[(c, r)]["F1"])

            srl_f_f1 = sc_f["F1"] if sc_f is not None else None
            srl_p_f1 = sc_p["F1"] if sc_p is not None else None

            rows.append(
                {
                    "clip": clip,
                    "gap": gap,
                    "system": s,
                    "cand": cand,
                    "ref_faruk": ft,
                    "ref_p2": pt,
                    "human": human_scores.get((clip, gap, s)),
                    "best_srl_ref": best_srl_ref,
                    "tek_faruk": {
                        "srl_p": sc_f["P"] if sc_f is not None else None,
                        "srl_r": sc_f["R"] if sc_f is not None else None,
                        "srl_f1": srl_f_f1,
                        "bleu": bleu_f,
                        "chrf": chrf_f,
                        "bertscore_f1": bs_f,
                    },
                    "tek_p2": {
                        "srl_p": sc_p["P"] if sc_p is not None else None,
                        "srl_r": sc_p["R"] if sc_p is not None else None,
                        "srl_f1": srl_p_f1,
                        "bleu": bleu_p,
                        "chrf": chrf_p,
                        "bertscore_f1": bs_p,
                    },
                    "coklu_max": {
                        "srl_f1": max_opt(srl_f_f1, srl_p_f1),
                        "bleu": max_opt(bleu_f, bleu_p),
                        "chrf": max_opt(chrf_f, chrf_p),
                        "bertscore_f1": max_opt(bs_f, bs_p),
                    },
                }
            )

    system_summary: dict[str, dict] = {}
    for s in SYSTEMS:
        sub = [r for r in rows if r["system"] == s]
        h_means = {
            hdim: _mean_opt([r["human"][hdim] for r in sub if r["human"]])
            for hdim in HUMAN_DIMS
        }
        mode_means = {
            mode: {
                mkey: _mean_opt([r[mode][mkey] for r in sub])
                for _, mkey in METRIC_SPECS
            }
            for mode in REF_MODES
        }
        system_summary[s] = {
            "n_gaps": len(sub),
            "human_means": h_means,
            "row_means": mode_means,
            "srl_micro": {
                "tek_faruk": score(faruk_micro_pairs[s]),
                "tek_p2": score(p2_micro_pairs[s]),
                "coklu_max": score(best_micro_pairs[s]),
            },
        }

    system_rankings = {
        **{
            f"human_{hdim}": rank_order({s: system_summary[s]["human_means"][hdim] for s in SYSTEMS})
            for hdim in HUMAN_DIMS
        },
        **{
            f"{mode}_{mkey}": rank_order({s: system_summary[s]["row_means"][mode][mkey] for s in SYSTEMS})
            for mode in REF_MODES
            for _, mkey in METRIC_SPECS
        },
        **{
            f"{mode}_srl_micro_f1": rank_order(
                {s: (system_summary[s]["srl_micro"][mode] or {}).get("F1") for s in SYSTEMS}
            )
            for mode in REF_MODES
        },
    }

    scored = [r for r in rows if r["human"] is not None]
    correlations: dict[str, dict[str, dict[str, dict]]] = {}
    partial_vs_chrf: dict[str, dict[str, dict[str, dict]]] = {}
    for mode in REF_MODES:
        correlations[mode] = {}
        for mlabel, mkey in METRIC_SPECS:
            xs = [r[mode][mkey] for r in scored]
            correlations[mode][mlabel] = {
                hdim: spearman(xs, [r["human"][hdim] for r in scored])
                for hdim in HUMAN_DIMS
            }
        chrf_vec = [r[mode]["chrf"] for r in scored]
        partial_vs_chrf[mode] = {
            mlabel: {
                hdim: partial_spearman(
                    [r[mode][mkey] for r in scored],
                    [r["human"][hdim] for r in scored],
                    chrf_vec,
                )
                for hdim in TARGET_DIMS
            }
            for mlabel, mkey in METRIC_SPECS
            if mkey != "chrf"
        }

    clusters = [(r["clip"], r["gap"]) for r in scored]
    bootstrap_srl = {
        hdim: clustered_bootstrap_delta_rho(
            clusters,
            [r["tek_faruk"]["srl_f1"] for r in scored],
            [r["coklu_max"]["srl_f1"] for r in scored],
            [r["human"][hdim] for r in scored],
            n_boot=n_boot,
            seed=seed,
        )
        for hdim in TARGET_DIMS
    }

    ref_choice_counts = {
        k: sum(1 for r in rows if r["best_srl_ref"] == k)
        for k in ("faruk", "p2", "esit")
    }

    return {
        "slice": name,
        "n_gaps": len(gap_items),
        "n_rows": len(rows),
        "n_scored_rows": len(scored),
        "best_srl_ref_counts": ref_choice_counts,
        "system_summary": system_summary,
        "system_rankings": system_rankings,
        "correlations": correlations,
        "partial_spearman_controlling_chrf3": partial_vs_chrf,
        "bootstrap_delta_coklu_minus_faruk_srl": bootstrap_srl,
        "rows": rows,
    }


def _fmt_opt(val: float | None, spec: str) -> str:
    return "—" if val is None else format(val, spec)


def _fmt_corr(entry: dict) -> str:
    if entry["rho"] is None:
        return f"{'—':15s}"
    return f"{entry['rho']:+.3f} (p={entry['p']:.3f})"


def _print_ceiling(label: str, c: dict) -> None:
    s_pf = c["srl_v0"]["p2_vs_faruk"]
    s_fp = c["srl_v0"]["faruk_vs_p2"]
    bc = c["bleu_chrf"]
    bs = c["bertscore"]
    print(
        f"{label:18s} (n={c['n_gaps']:2d}) | "
        f"SRL P/R/F1(P2→F): {s_pf['P']:.3f}/{s_pf['R']:.3f}/{s_pf['F1']:.3f} "
        f"(F→P2: {s_fp['P']:.3f}/{s_fp['R']:.3f}/{s_fp['F1']:.3f}) | "
        f"BLEU-4(d/t ort): {bc['ortalama']['corpus_bleu']:.3f}/{bc['ortalama']['sent_bleu']:.3f} | "
        f"chrF3(d/t ort): {bc['ortalama']['corpus_chrf']:.3f}/{bc['ortalama']['sent_chrf']:.3f} | "
        f"BS F1: {bs['ortalama']['F1']:.3f}"
    )


def _print_slice(res: dict) -> None:
    print(f"\n=== Dilim: {res['slice']} ({res['n_gaps']} boşluk / {res['n_scored_rows']} puanlı satır) ===")
    print("En iyi SRL ref dağılımı:", res["best_srl_ref_counts"])
    print("\n--- Sistem Ortalamaları (satır ort.) & SRL Mikro F1 ---")
    for mode in REF_MODES:
        print(f"[{mode}]")
        for s in SYSTEMS:
            m = res["system_summary"][s]
            rm = m["row_means"][mode]
            sm = m["srl_micro"][mode]
            hm = m["human_means"]
            print(
                f"  {s} | SRL(ort/mikro): {_fmt_opt(rm['srl_f1'], '.3f')}/{_fmt_opt(sm['F1'] if sm else None, '.3f')} "
                f"| BLEU: {_fmt_opt(rm['bleu'], '.3f')} | chrF3: {_fmt_opt(rm['chrf'], '.3f')} "
                f"| BS: {_fmt_opt(rm['bertscore_f1'], '.3f')} | İns D+Ö: {_fmt_opt(hm['Doğruluk+Önem'], '.3f')}"
            )
    rk = res["system_rankings"]
    print(
        "Sıralama | İns D+Ö:", ">".join(rk["human_Doğruluk+Önem"]),
        "| İns Önem:", ">".join(rk["human_Önem"]),
        "| tek_faruk SRL(ort/mikro):", ">".join(rk["tek_faruk_srl_f1"]), "/", ">".join(rk["tek_faruk_srl_micro_f1"]),
        "| tek_p2 SRL(ort/mikro):", ">".join(rk["tek_p2_srl_f1"]), "/", ">".join(rk["tek_p2_srl_micro_f1"]),
        "| coklu_max SRL(ort/mikro):", ">".join(rk["coklu_max_srl_f1"]), "/", ">".join(rk["coklu_max_srl_micro_f1"]),
    )

    print("\n--- Spearman Korelasyonları ---")
    for mode in REF_MODES:
        print(f"[{mode}]")
        print(f"  {'Metrik':14s} | {'Doğruluk':15s} | {'Önem':15s} | {'Anlaşılırlık':15s} | {'Doğ.+Önem':15s}")
        for mlabel, _ in METRIC_SPECS:
            cmap = res["correlations"][mode][mlabel]
            print(f"  {mlabel:14s} | " + " | ".join(_fmt_corr(cmap[h]) for h in HUMAN_DIMS))

    print("\n--- Kısmi Spearman (aynı modun chrF3'ü sabit) ---")
    for mode in REF_MODES:
        for mlabel in ("SRL V0 F1", "BLEU-4", "BERTScore F1"):
            ps_o = res["partial_spearman_controlling_chrf3"][mode][mlabel]["Önem"]
            ps_d = res["partial_spearman_controlling_chrf3"][mode][mlabel]["Doğruluk+Önem"]
            print(
                f"  {mode:9s} | {mlabel:12s} | "
                f"Önem: {_fmt_opt(ps_o['rho'], '+.4f')} (p={_fmt_opt(ps_o['p'], '.4f')}, n={ps_o['n']}) | "
                f"D+Ö: {_fmt_opt(ps_d['rho'], '+.4f')} (p={_fmt_opt(ps_d['p'], '.4f')}, n={ps_d['n']})"
            )

    print("\n--- Kümelemeli Bootstrap Δρ = ρ(coklu_max SRL) - ρ(tek_faruk SRL) ---")
    for hdim in TARGET_DIMS:
        b = res["bootstrap_delta_coklu_minus_faruk_srl"][hdim]
        print(
            f"  {hdim:14s}: obs={_fmt_opt(b['delta_obs'], '+.4f')} "
            f"[{_fmt_opt(b['ci_low'], '+.4f')}, {_fmt_opt(b['ci_high'], '+.4f')}] "
            f"(p={_fmt_opt(b['p_two_sided'], '.4f')}, >0:{_fmt_opt(b['prop_gt_zero'], '.1%')}, n_valid={b['n_valid']})"
        )


def main() -> None:
    faruk_ana = load_human_references(DEFAULT_REF_XLSX)
    faruk_ond = load_human_references(ONDENEME_REF_XLSX)
    p2_refs = load_human_references(P2_REF_XLSX)

    human_scores = {
        **load_human_scores(DEFAULT_HUMAN_XLSX),
        **load_human_scores(ONDENEME_HUMAN_XLSX),
    }

    faruk_ana_frames, faruk_ond_frames, p2_frames, cand_frames, new_keys = extract_frames_with_cache(
        faruk_ana, faruk_ond, p2_refs, cache_path=CACHE
    )

    print(f"=== P2 SRL Çıkarım Özeti (yeni önbellek anahtarı sayısı: {len(new_keys)}) ===")
    for clip in sorted(p2_refs):
        for gid in sorted(p2_refs[clip]):
            txt = p2_refs[clip][gid]
            frs = p2_frames[clip].get(gid, [])
            print(f"[{clip} #{gid}] {txt!r}")
            print("  ->", json.dumps(frs, ensure_ascii=False))

    ana_items = build_gap_items(faruk_ana, faruk_ana_frames, p2_refs, p2_frames)
    ond_items = build_gap_items(faruk_ond, faruk_ond_frames, p2_refs, p2_frames)
    birlesik_items = ana_items + ond_items
    ond_haric15 = [it for it in ond_items if (it["clip"], it["gap"]) != EMPTY_P2_GAP]
    birlesik_haric15 = [it for it in birlesik_items if (it["clip"], it["gap"]) != EMPTY_P2_GAP]

    cand_texts: dict[str, dict[str, dict[int, str]]] = {
        clip: {
            s: {
                g["id"]: (g.get("text") or "").strip()
                for g in json.loads(find(clip, s).read_text(encoding="utf-8"))["gaps"]
            }
            for s in SYSTEMS
        }
        for clip in CLIPS
    }

    # Tüm benzersiz (metin1, metin2) çiftleri için tek seferde çevrimdışı BERTurk BERTScore hesapla
    all_pairs: set[tuple[str, str]] = set()
    for it in birlesik_items:
        ft, pt = it["faruk_text"].strip(), it["p2_text"].strip()
        all_pairs.add((pt, ft))
        all_pairs.add((ft, pt))
        for s in SYSTEMS:
            ct = cand_texts[it["clip"]][s].get(it["gap"], "").strip()
            all_pairs.add((ct, ft))
            all_pairs.add((ct, pt))
    pair_list = sorted(all_pairs)
    bs_list = bertscore_pairs(pair_list, model_name=BERTURK_MODEL, layer=BERTURK_LAYER)
    bs_lookup = dict(zip(pair_list, bs_list))

    ceiling = {
        "ana": compute_ceiling(ana_items, bs_lookup),
        "ondeneme": compute_ceiling(ond_items, bs_lookup),
        "ondeneme_haric15": compute_ceiling(ond_haric15, bs_lookup),
        "birlesik": compute_ceiling(birlesik_items, bs_lookup),
        "birlesik_haric15": compute_ceiling(birlesik_haric15, bs_lookup),
    }

    slices = {
        "ana": evaluate_slice("ana", ana_items, cand_texts, cand_frames, human_scores, bs_lookup),
        "ondeneme": evaluate_slice("ondeneme", ond_items, cand_texts, cand_frames, human_scores, bs_lookup),
        "birlesik": evaluate_slice("birlesik", birlesik_items, cand_texts, cand_frames, human_scores, bs_lookup),
    }

    p2_srl_dump = {
        f"{clip}|{gid}": {
            "text": p2_refs[clip][gid],
            "frames": p2_frames[clip].get(gid, []),
        }
        for clip in sorted(p2_refs)
        for gid in sorted(p2_refs[clip])
    }

    output = {
        "config": {
            "faruk_ana_xlsx": str(DEFAULT_REF_XLSX).replace("\\", "/"),
            "faruk_ondeneme_xlsx": str(ONDENEME_REF_XLSX).replace("\\", "/"),
            "p2_xlsx": str(P2_REF_XLSX).replace("\\", "/"),
            "human_ana_xlsx": str(DEFAULT_HUMAN_XLSX).replace("\\", "/"),
            "human_ondeneme_xlsx": str(ONDENEME_HUMAN_XLSX).replace("\\", "/"),
            "bertscore_model": BERTURK_MODEL,
            "bertscore_layer": BERTURK_LAYER,
            "bootstrap_b": 10000,
            "bootstrap_seed": 42,
            "empty_p2_gap": list(EMPTY_P2_GAP),
            "new_srl_cache_keys": len(new_keys),
            "srl_tie_break": "Eşit per-gap F1 durumunda coklu_max mikro-toplamı için Faruk referansı seçilir.",
        },
        "p2_srl_frames": p2_srl_dump,
        "human_human_ceiling": ceiling,
        "slices": slices,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(output, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n=== #21 İnsan–İnsan Tavanı (Faruk ↔ P2) ===")
    for cname in ("ana", "ondeneme", "ondeneme_haric15", "birlesik", "birlesik_haric15"):
        _print_ceiling(cname, ceiling[cname])

    for sname in ("ana", "ondeneme", "birlesik"):
        _print_slice(slices[sname])

    print(f"\nKaydedildi: {OUT_JSON}")


if __name__ == "__main__":
    main()

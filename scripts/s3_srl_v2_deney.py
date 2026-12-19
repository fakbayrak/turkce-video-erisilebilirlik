"""SRL Metriği V2 ön kayıtlı deney betiği (docs/plans/2026-12-19-srl-metrik-v2.md).

Çalıştırma:
  Ana küme (12 boşluk / 36 satır, 0 API çağrısı):
    .\\.venv\\Scripts\\python.exe scripts/s3_srl_v2_deney.py
  Ön deneme bağımsız teyit kümesi (7 boşluk / 21 satır):
    .\\.venv\\Scripts\\python.exe scripts/s3_srl_v2_deney.py --ondeneme data/annotations/s3_referans_ondeneme_faruk.xlsx
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, t as student_t

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from s3_puanlama import CLIPS, find  # noqa: E402
from srl_score import CACHE, clip_frames, xlsx_frames  # noqa: E402

from tvacc import srl  # noqa: E402
from tvacc.ref_metrics import (  # noqa: E402
    bertscore_pairs,
    bleu_chrf_corpus,
    bleu_chrf_pair,
    load_human_references,
    read_xlsx_sheets,
    spearman,
)
from tvacc.srl_embed import (  # noqa: E402
    DEFAULT_MODEL,
    DEV_SRL_JSON,
    Embedder,
    compute_dev_baseline,
    make_rescaled_sim,
)
from tvacc.srl_metric import ROLLER, YUKLEM_ESIK, lower_tr, score  # noqa: E402

DEFAULT_REF_XLSX = Path("data/annotations/s3_referans_faruk.xlsx")
DEFAULT_HUMAN_XLSX = Path("data/annotations/s3_puanlama_faruk.xlsx")
ONDENEME_HUMAN_XLSX = Path("data/annotations/s3_ondeneme.xlsx")
KEY_JSON = Path("data/annotations/s3_sistem_anahtari.json")
REF_KOR_JSON = Path("data/processed/s3_ref_ve_korelasyon.json")
DEFAULT_BASELINE_JSON = Path("data/processed/srl_v2_dev_baseline.json")
DEFAULT_OUT_JSON = Path("data/processed/s3_srl_v2_deney.json")
DEFAULT_ONDENEME_OUT_JSON = Path("data/processed/s3_srl_v2_ondeneme.json")
SYSTEMS = ("S0", "S1", "S2")
HUMAN_DIMS = ("Doğruluk", "Önem", "Anlaşılırlık", "Doğruluk+Önem")
TARGET_DIMS = ("Önem", "Doğruluk+Önem")


def _opt_float(cell: str) -> float | None:
    s = (cell or "").strip()
    return float(s) if s else None


def _is_valid(val: float | None) -> bool:
    return val is not None and not math.isnan(float(val))


def load_human_scores(path: Path, key_path: Path = KEY_JSON) -> dict[tuple[str, int, str], dict[str, float | None]]:
    """s3_puanlama_faruk.xlsx veya s3_ondeneme.xlsx puanlarını {(clip, gap, sys): boyutlar} olarak okur."""
    key = json.loads(key_path.read_text(encoding="utf-8"))
    sheets = read_xlsx_sheets(path)
    out: dict[tuple[str, int, str], dict[str, float | None]] = {}
    for rows in sheets.values():
        if not rows or "Klip" not in [h.strip() for h in rows[0]]:
            continue
        for r in rows[1:]:
            if len(r) < 8 or not r[0].strip() or not r[1].strip() or not r[5].strip():
                continue
            d = _opt_float(r[6]) if len(r) > 6 else None
            o = _opt_float(r[7]) if len(r) > 7 else None
            a = _opt_float(r[8]) if len(r) > 8 else None
            if d is None and o is None and a is None:
                continue
            clip = r[0].strip()
            gap = int(float(r[1]))
            sysname = key[clip][r[5].strip()]
            out[(clip, gap, sysname)] = {
                "Doğruluk": d,
                "Önem": o,
                "Anlaşılırlık": a,
                "Doğruluk+Önem": ((d + o) / 2.0) if (d is not None and o is not None) else None,
            }
    return out


def _spearman_rho_fast(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3:
        return None
    rx = rankdata(x, method="average")
    ry = rankdata(y, method="average")
    xc = rx - rx.mean()
    yc = ry - ry.mean()
    denom = float(np.sqrt(np.dot(xc, xc) * np.dot(yc, yc)))
    if denom == 0.0:
        return None
    return max(-1.0, min(1.0, float(np.dot(xc, yc) / denom)))


def clustered_bootstrap_delta_rho(
    cluster_ids: list[tuple[str, int] | str],
    x_a: list[float | None],
    x_b: list[float | None],
    y: list[float | None],
    n_boot: int = 10000,
    seed: int = 42,
) -> dict[str, float | int | None]:
    """Boşluk düzeyinde kümelemeli bootstrap ile delta_rho = rho(x_b, y) - rho(x_a, y) %95 GA."""
    groups: dict[tuple[str, int] | str, list[tuple[float, float, float]]] = {}
    for cid, a, b, target in zip(cluster_ids, x_a, x_b, y):
        if _is_valid(a) and _is_valid(b) and _is_valid(target):
            groups.setdefault(cid, []).append((float(a), float(b), float(target)))

    cluster_keys = sorted(groups)
    n_clusters = len(cluster_keys)
    all_pts = [pt for ck in cluster_keys for pt in groups[ck]]
    n_rows = len(all_pts)
    if n_clusters < 2 or n_rows < 3:
        return {
            "rho_a": None,
            "rho_b": None,
            "delta_obs": None,
            "ci_low": None,
            "ci_high": None,
            "p_two_sided": None,
            "prop_gt_zero": None,
            "n_boot": n_boot,
            "n_valid": 0,
            "n_clusters": n_clusters,
            "n_rows": n_rows,
        }

    arr_all = np.asarray(all_pts, dtype=float)
    obs_a = _spearman_rho_fast(arr_all[:, 0], arr_all[:, 2])
    obs_b = _spearman_rho_fast(arr_all[:, 1], arr_all[:, 2])
    delta_obs = (obs_b - obs_a) if (obs_a is not None and obs_b is not None) else None

    cluster_arrays = [np.asarray(groups[ck], dtype=float) for ck in cluster_keys]
    rng = random.Random(seed)
    deltas: list[float] = []
    for _ in range(n_boot):
        picked = [cluster_arrays[idx] for idx in rng.choices(range(n_clusters), k=n_clusters)]
        sample = np.concatenate(picked, axis=0)
        ra = _spearman_rho_fast(sample[:, 0], sample[:, 2])
        rb = _spearman_rho_fast(sample[:, 1], sample[:, 2])
        if ra is not None and rb is not None:
            deltas.append(rb - ra)

    if not deltas:
        return {
            "rho_a": obs_a,
            "rho_b": obs_b,
            "delta_obs": delta_obs,
            "ci_low": None,
            "ci_high": None,
            "p_two_sided": None,
            "prop_gt_zero": None,
            "n_boot": n_boot,
            "n_valid": 0,
            "n_clusters": n_clusters,
            "n_rows": n_rows,
        }

    d_arr = np.asarray(deltas, dtype=float)
    lo, hi = np.percentile(d_arr, [2.5, 97.5])
    p_pos = float(np.mean(d_arr >= 0.0))
    p_neg = float(np.mean(d_arr <= 0.0))
    p_two = min(1.0, 2.0 * min(p_pos, p_neg))
    return {
        "rho_a": obs_a,
        "rho_b": obs_b,
        "delta_obs": delta_obs,
        "ci_low": float(lo),
        "ci_high": float(hi),
        "p_two_sided": p_two,
        "prop_gt_zero": float(np.mean(d_arr > 0.0)),
        "n_boot": n_boot,
        "n_valid": len(deltas),
        "n_clusters": n_clusters,
        "n_rows": n_rows,
    }


def partial_spearman(
    x: list[float | None],
    y: list[float | None],
    z: list[float | None],
) -> dict[str, float | int | None]:
    """z sabit tutulduğunda x ve y arasındaki kısmi Spearman korelasyonu (df = n - 3)."""
    pts = [
        (float(a), float(b), float(c))
        for a, b, c in zip(x, y, z)
        if _is_valid(a) and _is_valid(b) and _is_valid(c)
    ]
    n = len(pts)
    df = max(n - 3, 0)
    if n < 4:
        return {"rho": None, "p": None, "n": n, "df": df}

    arr = np.asarray(pts, dtype=float)
    rx = rankdata(arr[:, 0], method="average")
    ry = rankdata(arr[:, 1], method="average")
    rz = rankdata(arr[:, 2], method="average")

    rz_c = rz - rz.mean()
    denom_z = float(np.dot(rz_c, rz_c))
    if denom_z == 0.0:
        return {"rho": None, "p": None, "n": n, "df": df}

    rx_c = rx - rx.mean()
    ry_c = ry - ry.mean()
    norm_x = float(np.dot(rx_c, rx_c))
    norm_y = float(np.dot(ry_c, ry_c))
    if norm_x == 0.0 or norm_y == 0.0:
        return {"rho": None, "p": None, "n": n, "df": df}

    res_x = rx_c - (float(np.dot(rx_c, rz_c)) / denom_z) * rz_c
    res_y = ry_c - (float(np.dot(ry_c, rz_c)) / denom_z) * rz_c

    ss_x = float(np.dot(res_x, res_x))
    ss_y = float(np.dot(res_y, res_y))
    if ss_x <= 1e-12 * norm_x or ss_y <= 1e-12 * norm_y:
        return {"rho": None, "p": None, "n": n, "df": df}

    denom = math.sqrt(ss_x * ss_y)
    r = max(-1.0, min(1.0, float(np.dot(res_x, res_y) / denom)))
    if abs(r) >= 1.0 - 1e-15:
        p = 0.0
    else:
        t_stat = r * math.sqrt(df / (1.0 - r * r))
        p = float(2.0 * student_t.sf(abs(t_stat), df))
    return {"rho": r, "p": p, "n": n, "df": df}


def rank_order(values: dict[str, float | None]) -> list[str]:
    """Değerlere göre azalan sistem sırası (eşitlikte sistem adı artan)."""
    present = [(k, v) for k, v in values.items() if _is_valid(v)]
    present.sort(key=lambda kv: (-float(kv[1]), kv[0]))
    return [k for k, _ in present]


def load_or_compute_baseline(
    baseline_path: Path,
    embedder: Embedder,
    recompute: bool = False,
    dev_srl_json: Path = DEV_SRL_JSON,
) -> dict:
    if baseline_path.exists() and not recompute:
        return json.loads(baseline_path.read_text(encoding="utf-8"))
    info = compute_dev_baseline(dev_srl_json, embedder=embedder)
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return info


def extract_all_frames(
    refs: dict[str, dict[int, str]],
    cache_path: Path = CACHE,
    allow_api: bool = False,
) -> tuple[dict[str, dict[int, list[dict]]], dict[str, dict[str, dict[int, list[dict]]]]]:
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    orig_extract = srl.extract
    if not allow_api:
        def _forbid_api(sents, context=()):
            raise RuntimeError(
                f"Önbellekte eksik SRL çıkarımı var; API çağrısı kapalı ({len(sents)} cümle). İlk cümle: {sents[0]!r}"
            )
        srl.extract = _forbid_api

    ref_frames: dict[str, dict[int, list[dict]]] = {}
    cand_frames: dict[str, dict[str, dict[int, list[dict]]]] = {}
    before_len = len(cache)
    try:
        for clip in sorted(refs):
            if clip not in CLIPS:
                raise ValueError(f"Tanınmayan klip: {clip}")
            ref_frames[clip] = xlsx_frames(refs, clip, cache)
            cand_frames[clip] = {sysname: clip_frames(clip, sysname, cache) for sysname in SYSTEMS}
    finally:
        srl.extract = orig_extract
        if allow_api and len(cache) != before_len:
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return ref_frames, cand_frames


def collect_frame_texts(
    refs: dict[str, dict[int, str]],
    ref_frames: dict[str, dict[int, list[dict]]],
    cand_frames: dict[str, dict[str, dict[int, list[dict]]]],
) -> list[str]:
    texts: list[str] = []
    for clip, gmap in refs.items():
        for gid in gmap:
            groups = [ref_frames[clip].get(gid, [])] + [cand_frames[clip][s].get(gid, []) for s in SYSTEMS]
            for frames in groups:
                for fr in frames:
                    if fr.get("yuklem"):
                        texts.append(lower_tr(fr["yuklem"]).strip())
                    for role in ROLLER:
                        if fr.get(role):
                            texts.append(lower_tr(fr[role]).strip())
    return texts


def attach_ref_metrics(records: list[dict], use_cached_json: bool) -> dict[str, dict[str, float]]:
    """BLEU-4, chrF3, BERTScore F1 satır değerlerini ve derlem/sistem özetini ekler."""
    if use_cached_json and REF_KOR_JSON.exists():
        cached = json.loads(REF_KOR_JSON.read_text(encoding="utf-8"))
        row_map = {(r["clip"], int(r["gap"]), r["system"]): r for r in cached.get("rows", [])}
        if all((r["clip"], r["gap"], r["system"]) in row_map for r in records):
            for r in records:
                cr = row_map[(r["clip"], r["gap"], r["system"])]
                r["bleu"] = cr["bleu"]
                r["chrf"] = cr["chrf"]
                r["bertscore_p"] = cr["bertscore_p"]
                r["bertscore_r"] = cr["bertscore_r"]
                r["bertscore_f1"] = cr["bertscore_f1"]
            return {
                s: {
                    "corpus_bleu": cached["system_summary"][s]["corpus_bleu"],
                    "corpus_chrf": cached["system_summary"][s]["corpus_chrf"],
                    "bertscore_f1": cached["system_summary"][s]["bertscore_f1"],
                }
                for s in SYSTEMS
            }

    bs_list = bertscore_pairs([(r["cand"], r["ref"]) for r in records])
    for r, bs in zip(records, bs_list):
        bc = bleu_chrf_pair(r["cand"], r["ref"])
        r["bleu"] = bc["bleu"]
        r["chrf"] = bc["chrf"]
        r["bertscore_p"] = bs["P"]
        r["bertscore_r"] = bs["R"]
        r["bertscore_f1"] = bs["F1"]

    summary: dict[str, dict[str, float]] = {}
    for s in SYSTEMS:
        sub = [r for r in records if r["system"] == s]
        bc_all = bleu_chrf_corpus([(r["cand"], r["ref"]) for r in sub])
        summary[s] = {
            "corpus_bleu": bc_all["corpus_bleu"],
            "corpus_chrf": bc_all["corpus_chrf"],
            "bertscore_f1": sum(r["bertscore_f1"] for r in sub) / len(sub) if sub else 0.0,
        }
    return summary


def _is_strictly_best_s1(values: dict[str, float | None]) -> bool:
    s0, s1, s2 = values.get("S0"), values.get("S1"), values.get("S2")
    return all(_is_valid(v) for v in (s0, s1, s2)) and float(s1) > float(s0) and float(s1) > float(s2)


def evaluate_criteria(
    correlations: dict[str, dict[str, dict]],
    bootstrap: dict[str, dict],
    partial: dict[str, dict[str, dict]],
    system_rankings: dict[str, list[str]],
    system_values: dict[str, dict[str, float | None]],
) -> dict:
    v2_onem = correlations["V2 F1"]["Önem"]["rho"]
    bs_onem = correlations["BERTScore F1"]["Önem"]["rho"]
    chrf_onem = correlations["chrF3"]["Önem"]["rho"]
    ci_low_onem = bootstrap["Önem"]["ci_low"]

    v2_do = correlations["V2 F1"]["Doğruluk+Önem"]["rho"]
    bs_do = correlations["BERTScore F1"]["Doğruluk+Önem"]["rho"]
    chrf_do = correlations["chrF3"]["Doğruluk+Önem"]["rho"]
    ci_low_do = bootstrap["Doğruluk+Önem"]["ci_low"]

    part_onem_p = partial["V2 F1"]["Önem"]["p"]
    part_do_p = partial["V2 F1"]["Doğruluk+Önem"]["p"]

    def _ge(a, b):
        return (a is not None and b is not None and a >= b)

    def _gt(a, b):
        return (a is not None and b is not None and a > b)

    def _lt(a, b):
        return (a is not None and b is not None and a < b)

    return {
        "kabul_onem": {
            "v2_ge_bertscore": _ge(v2_onem, bs_onem),
            "bootstrap_ci_low_gt_0": _gt(ci_low_onem, 0.0),
            "passed": _ge(v2_onem, bs_onem) and _gt(ci_low_onem, 0.0),
        },
        "kabul_dogruluk_onem": {
            "v2_ge_bertscore": _ge(v2_do, bs_do),
            "bootstrap_ci_low_gt_0": _gt(ci_low_do, 0.0),
            "passed": _ge(v2_do, bs_do) and _gt(ci_low_do, 0.0),
        },
        "guclu_basari_onem_v2_gt_chrf3": _gt(v2_onem, chrf_onem),
        "guclu_basari_do_v2_gt_chrf3": _gt(v2_do, chrf_do),
        "katki_kismi_spearman_onem_p_lt_005": _lt(part_onem_p, 0.05),
        "katki_kismi_spearman_do_p_lt_005": _lt(part_do_p, 0.05),
        "sistem_siralamasi_eslesti_onem": system_rankings["V2_F1"] == system_rankings["human_Önem"],
        "sistem_siralamasi_eslesti_do": system_rankings["V2_F1"] == system_rankings["human_Doğruluk+Önem"],
        "ara_onde_mi_v2": _is_strictly_best_s1(system_values["V2_F1"]),
        "ara_onde_mi_human_onem": _is_strictly_best_s1(system_values["human_Önem"]),
    }


def _fmt_opt(val: float | None, spec: str) -> str:
    return "—" if val is None else format(val, spec)


def _fmt_corr(entry: dict) -> str:
    if entry["rho"] is None:
        return f"{'—':15s}"
    return f"{entry['rho']:+.3f} (p={entry['p']:.3f})"


def run_experiment(
    ref_xlsx: Path,
    human_xlsx: Path,
    out_json: Path,
    baseline_path: Path,
    recompute_baseline: bool,
    n_boot: int,
    seed: int,
    is_ondeneme: bool,
) -> dict:
    refs = load_human_references(ref_xlsx)
    if not refs:
        raise ValueError(f"Referans dosyasında doldurulmuş boşluk bulunamadı: {ref_xlsx}")
    human = load_human_scores(human_xlsx)

    embedder = Embedder(model_name=DEFAULT_MODEL)
    baseline = load_or_compute_baseline(baseline_path, embedder=embedder, recompute=recompute_baseline)
    b_base = float(baseline["b_base"])
    rescaled_emb = make_rescaled_sim(embedder.cosine, b_base)

    ref_frames, cand_frames = extract_all_frames(refs, cache_path=CACHE, allow_api=is_ondeneme)
    embedder.embed(collect_frame_texts(refs, ref_frames, cand_frames))

    variants = {
        "V0": {"pred_sim_fn": None, "role_sim_fn": None, "pred_threshold": YUKLEM_ESIK},
        "V1": {"pred_sim_fn": rescaled_emb, "role_sim_fn": None, "pred_threshold": 0.0},
        "V2": {"pred_sim_fn": rescaled_emb, "role_sim_fn": rescaled_emb, "pred_threshold": 0.0},
    }

    records: list[dict] = []
    for clip in sorted(refs):
        sys_gaps = {
            s: {g["id"]: (g.get("text") or "").strip() for g in json.loads(find(clip, s).read_text(encoding="utf-8"))["gaps"]}
            for s in SYSTEMS
        }
        for gap in sorted(refs[clip]):
            ref_text = refs[clip][gap]
            for s in SYSTEMS:
                rec = {
                    "clip": clip,
                    "gap": gap,
                    "system": s,
                    "cand": sys_gaps[s].get(gap, ""),
                    "ref": ref_text,
                    "human": human.get((clip, gap, s)),
                }
                for vname, cfg in variants.items():
                    sc = score([(cand_frames[clip][s].get(gap, []), ref_frames[clip].get(gap, []))], **cfg)
                    rec[f"{vname}_p"] = sc["P"] if sc is not None else None
                    rec[f"{vname}_r"] = sc["R"] if sc is not None else None
                    rec[f"{vname}_f1"] = sc["F1"] if sc is not None else None
                records.append(rec)

    ref_sys_summary = attach_ref_metrics(records, use_cached_json=not is_ondeneme)

    # Sistem bazlı ve klip bazlı P/R/F1 + insan ortalamaları
    system_summary: dict[str, dict] = {}
    by_clip_summary: dict[str, dict[str, dict]] = {}
    for s in SYSTEMS:
        sub = [r for r in records if r["system"] == s]
        all_pairs = [(cand_frames[r["clip"]][s].get(r["gap"], []), ref_frames[r["clip"]].get(r["gap"], [])) for r in sub]
        entry = {
            "n_gaps": len(sub),
            **ref_sys_summary[s],
        }
        for vname, cfg in variants.items():
            entry[vname] = score(all_pairs, **cfg)
        h_means: dict[str, float | None] = {}
        for hdim in HUMAN_DIMS:
            vals = [r["human"][hdim] for r in sub if r["human"] and _is_valid(r["human"].get(hdim))]
            h_means[hdim] = (sum(vals) / len(vals)) if vals else None
        entry["human_means"] = h_means
        system_summary[s] = entry

        for clip in sorted(refs):
            csub = [r for r in sub if r["clip"] == clip]
            cpairs = [(cand_frames[clip][s].get(r["gap"], []), ref_frames[clip].get(r["gap"], [])) for r in csub]
            by_clip_summary.setdefault(clip, {})[s] = {
                "n_gaps": len(csub),
                **{vname: score(cpairs, **cfg) for vname, cfg in variants.items()},
            }

    system_rankings = {
        "V0_F1": rank_order({s: (system_summary[s]["V0"] or {}).get("F1") for s in SYSTEMS}),
        "V1_F1": rank_order({s: (system_summary[s]["V1"] or {}).get("F1") for s in SYSTEMS}),
        "V2_F1": rank_order({s: (system_summary[s]["V2"] or {}).get("F1") for s in SYSTEMS}),
        "BLEU-4": rank_order({s: system_summary[s]["corpus_bleu"] for s in SYSTEMS}),
        "chrF3": rank_order({s: system_summary[s]["corpus_chrf"] for s in SYSTEMS}),
        "BERTScore_F1": rank_order({s: system_summary[s]["bertscore_f1"] for s in SYSTEMS}),
        **{f"human_{hdim}": rank_order({s: system_summary[s]["human_means"][hdim] for s in SYSTEMS}) for hdim in HUMAN_DIMS},
    }

    # Satır bazlı Spearman korelasyonları
    scored = [r for r in records if r["human"] is not None]
    metric_series: dict[str, list[float | None]] = {
        "V0 F1": [r["V0_f1"] for r in scored],
        "V0 P": [r["V0_p"] for r in scored],
        "V0 R": [r["V0_r"] for r in scored],
        "V1 F1": [r["V1_f1"] for r in scored],
        "V1 P": [r["V1_p"] for r in scored],
        "V1 R": [r["V1_r"] for r in scored],
        "V2 F1": [r["V2_f1"] for r in scored],
        "V2 P": [r["V2_p"] for r in scored],
        "V2 R": [r["V2_r"] for r in scored],
        "BLEU-4": [r["bleu"] for r in scored],
        "chrF3": [r["chrf"] for r in scored],
        "BERTScore F1": [r["bertscore_f1"] for r in scored],
    }
    correlations: dict[str, dict[str, dict]] = {
        mname: {hdim: spearman(xs, [r["human"][hdim] for r in scored]) for hdim in HUMAN_DIMS}
        for mname, xs in metric_series.items()
    }

    # Boşluk düzeyinde kümelemeli bootstrap (V2 - V0)
    clusters = [(r["clip"], r["gap"]) for r in scored]
    bootstrap_v2_v0 = {
        hdim: clustered_bootstrap_delta_rho(
            clusters,
            metric_series["V0 F1"],
            metric_series["V2 F1"],
            [r["human"][hdim] for r in scored],
            n_boot=n_boot,
            seed=seed,
        )
        for hdim in TARGET_DIMS
    }

    # Kısmi Spearman (chrF3 sabit tutulduğunda)
    chrf_vec = metric_series["chrF3"]
    partial_vs_chrf = {
        f"{vname} F1": {
            hdim: partial_spearman(metric_series[f"{vname} F1"], [r["human"][hdim] for r in scored], chrf_vec)
            for hdim in TARGET_DIMS
        }
        for vname in ("V0", "V1", "V2")
    }

    system_values = {
        "V2_F1": {s: (system_summary[s]["V2"] or {}).get("F1") for s in SYSTEMS},
        "human_Önem": {s: system_summary[s]["human_means"]["Önem"] for s in SYSTEMS},
    }
    criteria = evaluate_criteria(correlations, bootstrap_v2_v0, partial_vs_chrf, system_rankings, system_values)

    result = {
        "dataset": "ondeneme" if is_ondeneme else "asil",
        "ref_xlsx": str(ref_xlsx).replace("\\", "/"),
        "human_xlsx": str(human_xlsx).replace("\\", "/"),
        "n_reference_gaps": sum(len(v) for v in refs.values()),
        "n_scored_rows": len(scored),
        "baseline": {k: v for k, v in baseline.items() if k != "verbs"},
        "bootstrap_config": {"n_boot": n_boot, "seed": seed},
        "system_summary": system_summary,
        "by_clip_summary": by_clip_summary,
        "system_rankings": system_rankings,
        "correlations": correlations,
        "bootstrap_delta_v2_minus_v0": bootstrap_v2_v0,
        "partial_spearman_controlling_chrf3": partial_vs_chrf,
        "criteria": criteria,
        "rows": records,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    # Konsol özeti
    print(
        f"=== SRL Metriği V2 ({result['dataset']}) | "
        f"{result['n_reference_gaps']} boşluk / {result['n_scored_rows']} satır | "
        f"b_base={b_base:.6f} ({baseline['n_unique_verbs']} fiil, {baseline['n_pairs']} çift) ==="
    )
    print("\n--- Sistem Bazlı Özet (ALL) ---")
    print(f"{'Sis':3s} | {'V0 F1':6s} | {'V1 F1':6s} | {'V2 P':6s} | {'V2 R':6s} | {'V2 F1':6s} | {'İns.Önem':8s} | {'İns.D+Ö':7s}")
    for s in SYSTEMS:
        m = system_summary[s]
        print(
            f"{s:3s} | {(m['V0']['F1'] if m['V0'] else 0):.3f}  | {(m['V1']['F1'] if m['V1'] else 0):.3f}  | "
            f"{(m['V2']['P'] if m['V2'] else 0):.3f}  | {(m['V2']['R'] if m['V2'] else 0):.3f}  | "
            f"{(m['V2']['F1'] if m['V2'] else 0):.3f}  | "
            f"{(m['human_means']['Önem'] or 0):.3f}    | {(m['human_means']['Doğruluk+Önem'] or 0):.3f}"
        )
    print("\nSıralamalar:", {k: ">".join(v) for k, v in system_rankings.items()})

    print("\n--- Satır Bazlı Spearman Korelasyonları ---")
    print(f"{'Metrik':14s} | {'Doğruluk':15s} | {'Önem':15s} | {'Anlaşılırlık':15s} | {'Doğ.+Önem':15s}")
    for mname in ("V0 F1", "V1 F1", "V2 F1", "BLEU-4", "chrF3", "BERTScore F1"):
        cmap = correlations[mname]
        print(f"{mname:14s} | " + " | ".join(_fmt_corr(cmap[h]) for h in HUMAN_DIMS))

    print(f"\n--- Kümelemeli Bootstrap Δρ = ρ(V2) - ρ(V0) (B={n_boot}, seed={seed}) ---")
    for hdim in TARGET_DIMS:
        b = bootstrap_v2_v0[hdim]
        print(
            f"{hdim:14s}: obs={_fmt_opt(b['delta_obs'], '+.4f')} "
            f"[{_fmt_opt(b['ci_low'], '+.4f')}, {_fmt_opt(b['ci_high'], '+.4f')}] "
            f"(p={_fmt_opt(b['p_two_sided'], '.4f')}, >0:{_fmt_opt(b['prop_gt_zero'], '.1%')}, n_valid={b['n_valid']}/{n_boot})"
        )

    print("\n--- Kısmi Spearman (chrF3 sabit) ---")
    for vname in ("V0 F1", "V1 F1", "V2 F1"):
        parts = []
        for hdim in TARGET_DIMS:
            ps = partial_vs_chrf[vname][hdim]
            if ps["rho"] is None or ps["p"] is None:
                parts.append(f"{hdim}: —")
            else:
                parts.append(f"{hdim}: {_fmt_opt(ps['rho'], '+.4f')} (p={_fmt_opt(ps['p'], '.4f')}, n={ps['n']}, df={ps['df']})")
        print(f"{vname:6s} | " + " | ".join(parts))

    print("\n--- Ön Kayıtlı Başarı Ölçütleri ---")
    print(json.dumps(criteria, ensure_ascii=False, indent=2))
    print(f"\nKaydedildi: {out_json}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="SRL Metriği V2 ön kayıtlı deneyi")
    parser.add_argument("--ondeneme", type=Path, default=None, help="Ön deneme referans .xlsx yolu")
    parser.add_argument("--human-xlsx", type=Path, default=None, help="İnsan puanlama .xlsx yolu (opsiyonel)")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE_JSON, help="Dev tabanı JSON yolu")
    parser.add_argument("--recompute-baseline", action="store_true", help="Dev tabanını yeniden hesapla")
    parser.add_argument("--out", type=Path, default=None, help="Çıktı JSON yolu")
    parser.add_argument("--bootstrap-b", type=int, default=10000, help="Bootstrap tekrar sayısı")
    parser.add_argument("--seed", type=int, default=42, help="Bootstrap rastgelelik tohumu")
    args = parser.parse_args()

    is_ondeneme = args.ondeneme is not None
    ref_xlsx = args.ondeneme if is_ondeneme else DEFAULT_REF_XLSX
    human_xlsx = args.human_xlsx or (ONDENEME_HUMAN_XLSX if is_ondeneme else DEFAULT_HUMAN_XLSX)
    out_json = args.out or (DEFAULT_ONDENEME_OUT_JSON if is_ondeneme else DEFAULT_OUT_JSON)

    run_experiment(
        ref_xlsx=ref_xlsx,
        human_xlsx=human_xlsx,
        out_json=out_json,
        baseline_path=args.baseline,
        recompute_baseline=args.recompute_baseline,
        n_boot=args.bootstrap_b,
        seed=args.seed,
        is_ondeneme=is_ondeneme,
    )


if __name__ == "__main__":
    main()

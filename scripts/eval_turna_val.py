"""Eğitilmiş TURNA adaptörünü compress_val.jsonl üzerinde değerlendirir (#39b)."""
from __future__ import annotations

import argparse
import gc
import json
import time
from pathlib import Path

import torch

from tvacc.compress_data import has_tense_shift, kept_verb, load_allowed_clips
from tvacc.ref_metrics import bertscore_pairs
from tvacc.turna_compress import DEFAULT_ADAPTER_DIR, _patch_hf, compress_turna, load_turna


def _mean_bs(scores: list[dict[str, float]]) -> dict[str, float]:
    n = len(scores) or 1
    return {
        "P": round(sum(s["P"] for s in scores) / n, 4),
        "R": round(sum(s["R"] for s in scores) / n, 4),
        "F1": round(sum(s["F1"] for s in scores) / n, 4),
    }


def _pick_samples(rows: list[dict], limit: int = 8) -> list[dict]:
    if len(rows) <= limit:
        return rows
    # Kısa/orta/uzun + varsa sığmayan veya kip kayan örnekleri dengeli seç.
    ordered = sorted(rows, key=lambda r: (r["hedef_hece"], r["kaynak"]))
    picked: list[dict] = []
    seen: set[int] = set()
    for pred in (lambda r: not r["fits"], lambda r: r["kip_kaymasi"]):
        for i, r in enumerate(ordered):
            if i not in seen and pred(r):
                seen.add(i)
                picked.append(r)
                break
    need = limit - len(picked)
    if need > 0:
        idxs = [round(k * (len(ordered) - 1) / max(need - 1, 1)) for k in range(need)]
        for i in idxs:
            if i not in seen:
                seen.add(i)
                picked.append(ordered[i])
    for i, r in enumerate(ordered):
        if len(picked) >= limit:
            break
        if i not in seen:
            seen.add(i)
            picked.append(r)
    return picked[:limit]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--val", default="data/processed/compress_val.jsonl")
    ap.add_argument("--splits", default="data/annotations/splits.json")
    ap.add_argument("--adapter", default=str(DEFAULT_ADAPTER_DIR))
    ap.add_argument("--out", default="data/processed/turna_val_eval.json")
    ap.add_argument("--num-beams", type=int, default=4)
    ap.add_argument("--retry-step", type=int, default=2)
    ap.add_argument("--max-new-tokens", type=int, default=96)
    a = ap.parse_args()

    allowed, test_clips = load_allowed_clips(Path(a.splits))
    val_rows = [
        json.loads(line)
        for line in Path(a.val).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for r in val_rows:
        clip = r.get("klip")
        if clip in test_clips or clip not in allowed:
            raise ValueError(f"val içinde izin verilmeyen/test klibi: {clip}")

    t0 = time.perf_counter()
    model, tokenizer = load_turna(a.adapter)
    results: list[dict] = []
    for idx, r in enumerate(val_rows, start=1):
        target = int(r["etiket_hece"])
        res = compress_turna(
            r["kaynak"],
            target,
            model=model,
            tokenizer=tokenizer,
            num_beams=a.num_beams,
            retry_step=a.retry_step,
            max_new_tokens=a.max_new_tokens,
        )
        out_text = (res["text"] or "").strip()
        out_syl = int(res["syl"])
        results.append({
            "klip": r.get("klip"),
            "kaynak": r["kaynak"],
            "kaynak_hece": int(r["kaynak_hece"]),
            "hedef_hece": target,
            "deepseek_cikti": r["cikti"],
            "turna_cikti": out_text,
            "turna_syl": out_syl,
            "fits": bool(res["fits"] and out_text and out_syl <= target),
            "attempts": int(res["attempts"]),
            "skipped": res["skipped"],
            "tuttu": bool(out_text and abs(out_syl - target) <= 1),
            "kept_verb": bool(out_text and kept_verb(r["kaynak"], out_text)),
            "kip_kaymasi": bool(out_text and has_tense_shift(r["kaynak"], out_text)),
            "invalid": not bool(out_text and out_syl > 0 and res["skipped"] is None),
            "candidates": res["candidates"],
        })
        if idx % 20 == 0 or idx == len(val_rows):
            print(f"Eval {idx}/{len(val_rows)} ({time.perf_counter() - t0:.1f}s)")
    gen_sec = time.perf_counter() - t0

    # BERTurk öncesi TURNA'yı bellekten boşalt.
    del model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    _patch_hf()
    src_pairs = [(r["turna_cikti"], r["kaynak"]) for r in results]
    ds_pairs = [(r["turna_cikti"], r["deepseek_cikti"]) for r in results]
    all_bs = bertscore_pairs(src_pairs + ds_pairs)
    n = len(results)
    bs_src = all_bs[:n]
    bs_ds = all_bs[n:]
    for r, s_src, s_ds in zip(results, bs_src, bs_ds):
        r["bertscore_vs_kaynak"] = {k: round(v, 4) for k, v in s_src.items()}
        r["bertscore_vs_deepseek"] = {k: round(v, 4) for k, v in s_ds.items()}

    denom = n or 1
    summary = {
        "val_file": a.val,
        "adapter": a.adapter,
        "n": n,
        "num_beams": a.num_beams,
        "retry_step": a.retry_step,
        "max_new_tokens": a.max_new_tokens,
        "generation_sec": round(gen_sec, 2),
        "fits_rate": round(sum(r["fits"] for r in results) / denom, 4),
        "fits_attempt1_rate": round(sum(r["fits"] and r["attempts"] <= 1 for r in results) / denom, 4),
        "tuttu_rate": round(sum(r["tuttu"] for r in results) / denom, 4),
        "mae_syl": round(sum(abs(r["turna_syl"] - r["hedef_hece"]) for r in results) / denom, 4),
        "kept_verb_rate": round(sum(r["kept_verb"] for r in results) / denom, 4),
        "kip_kaymasi_rate": round(sum(r["kip_kaymasi"] for r in results) / denom, 4),
        "avg_attempts": round(sum(r["attempts"] for r in results) / denom, 4),
        "empty_or_invalid_count": sum(r["invalid"] for r in results),
        "bertscore_vs_kaynak": _mean_bs(bs_src),
        "bertscore_vs_deepseek": _mean_bs(bs_ds),
        "samples_8": [
            {
                "kaynak": r["kaynak"],
                "kaynak_hece": r["kaynak_hece"],
                "hedef_hece": r["hedef_hece"],
                "deepseek_cikti": r["deepseek_cikti"],
                "turna_cikti": r["turna_cikti"],
                "turna_syl": r["turna_syl"],
                "fits": r["fits"],
                "attempts": r["attempts"],
                "kip_kaymasi": r["kip_kaymasi"],
            }
            for r in _pick_samples(results, limit=8)
        ],
        "rows": results,
    }
    out_path = Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"VAL n={n} | fits={summary['fits_rate']:.3f} (attempt1={summary['fits_attempt1_rate']:.3f}) "
        f"| tuttu={summary['tuttu_rate']:.3f} | MAE={summary['mae_syl']:.3f} "
        f"| kept_verb={summary['kept_verb_rate']:.3f} | kip_kaymasi={summary['kip_kaymasi_rate']:.3f} "
        f"| invalid={summary['empty_or_invalid_count']} | gen={gen_sec:.1f}s"
    )
    print("BERTScore vs kaynak:", summary["bertscore_vs_kaynak"])
    print("BERTScore vs deepseek:", summary["bertscore_vs_deepseek"])
    print("\n8 ÖRNEK:")
    for i, s in enumerate(summary["samples_8"], 1):
        print(
            f"  {i}. [{s['kaynak_hece']}->hedef {s['hedef_hece']}] {s['kaynak']}\n"
            f"     DS:    {s['deepseek_cikti']}\n"
            f"     TURNA: {s['turna_cikti']} (hece={s['turna_syl']}, fits={s['fits']}, deneme={s['attempts']})"
        )


if __name__ == "__main__":
    main()

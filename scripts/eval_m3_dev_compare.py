"""M3 dev karşılaştırması: tts_only, llm_fit, llm_best_of_n ve eğitilmiş turna_m3 (Adım 5).

Yeni DeepSeek çağrısı yapmaz; data/processed/m3_baselines_dev.json içindeki hazır çıktıları okur.
"""
from __future__ import annotations

import argparse
import gc
import json
import tempfile
import time
from pathlib import Path

import torch

from tvacc.compress_data import has_tense_shift, kept_verb, load_allowed_clips
from tvacc.gaps import MAX_TTS_RATE, count_syllables
from tvacc.m3_baselines import measure_tts_fit
from tvacc.ref_metrics import bertscore_pairs
from tvacc.turna_compress import DEFAULT_ADAPTER_DIR, _patch_hf, compress_turna, load_turna

METHODS = ("tts_only", "llm_fit", "llm_best_of_n", "turna_m3")


def _summarize(items: list[dict], method: str) -> dict:
    n = len(items)
    if n == 0:
        return {"count": 0}
    recs = [it[method] for it in items]
    return {
        "count": n,
        "syl_fit_rate": round(sum(bool(r["syl_fits"]) for r in recs) / n, 4),
        "tts_1x_fit_rate": round(sum(bool(r["fits_1x"]) for r in recs) / n, 4),
        "tts_fast_fit_rate": round(sum(bool(r["fits_fast"]) for r in recs) / n, 4),
        "avg_applied_rate": round(sum(float(r["applied_rate"]) for r in recs) / n, 4),
        "avg_syllables": round(sum(int(r["syl"]) for r in recs) / n, 4),
        "avg_dur_1x": round(sum(float(r["dur_1x"]) for r in recs) / n, 4),
        "avg_dur_final": round(sum(float(r["dur_final"]) for r in recs) / n, 4),
        "kept_verb_rate": round(sum(bool(r["kept_verb"]) for r in recs) / n, 4),
        "kip_kaymasi_rate": round(sum(bool(r["kip_kaymasi"]) for r in recs) / n, 4),
        "bertscore_P": round(sum(float(r["bertscore"]["P"]) for r in recs) / n, 4),
        "bertscore_R": round(sum(float(r["bertscore"]["R"]) for r in recs) / n, 4),
        "bertscore_F1": round(sum(float(r["bertscore"]["F1"]) for r in recs) / n, 4),
        "empty_outputs": sum(not (r.get("text") or "").strip() for r in recs),
        "llm_attempts_total": 0 if method in ("tts_only", "turna_m3") else sum(int(r.get("attempts", 0)) for r in recs),
        "turna_attempts_total": sum(int(r.get("attempts", 0)) for r in recs) if method == "turna_m3" else 0,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baselines", default="data/processed/m3_baselines_dev.json")
    ap.add_argument("--splits", default="data/annotations/splits.json")
    ap.add_argument("--adapter", default=str(DEFAULT_ADAPTER_DIR))
    ap.add_argument("--out", default="data/processed/m3_dev_compare.json")
    ap.add_argument("--num-beams", type=int, default=4)
    ap.add_argument("--retry-step", type=int, default=2)
    ap.add_argument("--max-new-tokens", type=int, default=96)
    a = ap.parse_args()

    allowed, test_clips = load_allowed_clips(Path(a.splits))
    data = json.loads(Path(a.baselines).read_text(encoding="utf-8"))
    meta = data["meta"]
    engine = meta.get("engine", "edge")
    voice = meta.get("voice", "kadin")
    max_rate = float(meta.get("max_rate", MAX_TTS_RATE))
    src_items = data["items"]

    for it in src_items:
        clip = it.get("clip")
        if clip in test_clips or clip not in allowed:
            raise ValueError(f"Karşılaştırmada izin verilmeyen/test klibi: {clip}")

    # 1) TURNA çıkarımı
    t0 = time.perf_counter()
    model, tokenizer = load_turna(a.adapter)
    turna_raw: list[dict] = []
    for it in src_items:
        res = compress_turna(
            it["original"],
            int(it["max_syl"]),
            model=model,
            tokenizer=tokenizer,
            num_beams=a.num_beams,
            retry_step=a.retry_step,
            max_new_tokens=a.max_new_tokens,
        )
        turna_raw.append(res)
    gen_sec = time.perf_counter() - t0
    del model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    # 2) Gerçek edge TTS ölçümü (turna_m3)
    t_tts = time.perf_counter()
    items: list[dict] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for idx, (it, tres) in enumerate(zip(src_items, turna_raw)):
            out_text = (tres["text"] or "").strip()
            out_syl = count_syllables(out_text)
            wav_path = tmp / f"turna_{idx}.wav"
            tts_m = measure_tts_fit(
                out_text,
                float(it["avail_sec"]),
                wav_path,
                engine=engine,
                voice=voice,
                max_rate=max_rate,
            )
            turna_rec = {
                **tres,
                "text": out_text,
                "syl": out_syl,
                **tts_m,
                "syl_fits": bool(out_text and out_syl <= int(it["max_syl"])),
                "fits": bool(tts_m["fits_fast"]),
            }
            merged = {
                "clip": it["clip"],
                "id": it["id"],
                "avail_sec": it["avail_sec"],
                "max_syl": it["max_syl"],
                "original": it["original"],
                "original_syl": it["original_syl"],
                "is_overflow": bool(it["is_overflow"]),
                "tts_only": dict(it["tts_only"]),
                "llm_fit": dict(it["llm_fit"]),
                "llm_best_of_n": dict(it["llm_best_of_n"]),
                "turna_m3": turna_rec,
            }
            for m in METHODS:
                rec = merged[m]
                txt = (rec.get("text") or "").strip()
                orig = it["original"]
                rec["kept_verb"] = bool(txt and kept_verb(orig, txt))
                rec["kip_kaymasi"] = bool(txt and has_tense_shift(orig, txt))
            items.append(merged)
    tts_sec = time.perf_counter() - t_tts

    # 3) BERTurk BERTScore (original'a karşı anlam korunumu) — tek model yüklemesi
    _patch_hf()
    pairs: list[tuple[str, str]] = []
    for m in METHODS:
        for it in items:
            pairs.append(((it[m].get("text") or "").strip(), it["original"]))
    all_scores = bertscore_pairs(pairs)
    n_items = len(items)
    for mi, m in enumerate(METHODS):
        chunk = all_scores[mi * n_items : (mi + 1) * n_items]
        for it, sc in zip(items, chunk):
            it[m]["bertscore"] = {k: round(v, 4) for k, v in sc.items()}

    overflow_items = [it for it in items if it["is_overflow"]]
    report = {
        "meta": {
            "baselines_file": a.baselines,
            "adapter": a.adapter,
            "engine": engine,
            "voice": voice,
            "max_rate": max_rate,
            "num_beams": a.num_beams,
            "retry_step": a.retry_step,
            "max_new_tokens": a.max_new_tokens,
            "evaluated_count": len(items),
            "overflow_count": len(overflow_items),
            "turna_gen_sec": round(gen_sec, 2),
            "turna_tts_sec": round(tts_sec, 2),
        },
        "summary": {
            "all": {m: _summarize(items, m) for m in METHODS},
            "overflow": {m: _summarize(overflow_items, m) for m in METHODS},
        },
        "items": items,
    }
    out_path = Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for scope in ("all", "overflow"):
        print(f"\n=== {scope.upper()} (n={report['summary'][scope]['tts_only']['count']}) ===")
        for m in METHODS:
            s = report["summary"][scope][m]
            print(
                f"  {m:14s} | syl_fit={s['syl_fit_rate']:.3f} | tts1x={s['tts_1x_fit_rate']:.3f} "
                f"| tts1.2x={s['tts_fast_fit_rate']:.3f} | rate={s['avg_applied_rate']:.3f} "
                f"| syl={s['avg_syllables']:.2f} | kv={s['kept_verb_rate']:.3f} "
                f"| kip={s['kip_kaymasi_rate']:.3f} | BS={s['bertscore_P']:.3f}/{s['bertscore_R']:.3f}/{s['bertscore_F1']:.3f}"
            )
    print(f"\nturna_gen={gen_sec:.1f}s, turna_tts={tts_sec:.1f}s -> {out_path}")


if __name__ == "__main__":
    main()

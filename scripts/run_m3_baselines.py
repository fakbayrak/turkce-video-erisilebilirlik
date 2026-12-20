"""M3 taban karşılaştırması (dev klipleri): tts_only vs llm_fit vs llm_best_of_n.

Kullanım:
  python scripts/run_m3_baselines.py [--inputs ...] [--engine edge] [--provider deepseek]
      [--n 5] [--limit 0] [--out data/processed/m3_baselines_dev.json] [--only-overflow]
"""
from __future__ import annotations

import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from tvacc.fit import MIN_CAPACITY, fit
from tvacc.gaps import MAX_TTS_RATE, capacity, count_syllables
from tvacc.llm import default_model
from tvacc.m3_baselines import llm_best_of_n, measure_tts_fit, tts_only_fit
from tvacc.mix import LEAD, TAIL

DEFAULT_INPUTS = [
    "data/interim/sivas_bzOjtoGhtqM_900.desc.qwen3-vl-plus.json",
    "data/interim/yerdekiler_huqBz7K8REQ_180.desc.2a-qwen3-vl-plus.json",
]
METHODS = ("tts_only", "llm_fit", "llm_best_of_n")
FIT_MAX_RETRIES = 2


def _round_metrics(m: dict) -> dict:
    out = dict(m)
    for key in ("dur_1x", "dur_final", "applied_rate", "needed_rate", "avail_sec"):
        if isinstance(out.get(key), float):
            out[key] = round(out[key], 4)
    return out


def summarize(items: list[dict]) -> dict:
    """Değerlendirilen öğelerden yöntem bazlı özet istatistikler üretir."""
    n = len(items)
    out = {}
    for method in METHODS:
        if n == 0:
            out[method] = {
                "count": 0,
                "syl_fit_rate": 0.0,
                "tts_1x_fit_rate": 0.0,
                "tts_fast_fit_rate": 0.0,
                "avg_applied_rate": 0.0,
                "avg_syllables": 0.0,
                "avg_dur_1x": 0.0,
                "avg_dur_final": 0.0,
                "empty_outputs": 0,
                "llm_attempts_total": 0,
            }
            continue
        ms = [it[method] for it in items]
        out[method] = {
            "count": n,
            "syl_fit_rate": round(sum(1 for m in ms if m["syl_fits"]) / n, 4),
            "tts_1x_fit_rate": round(sum(1 for m in ms if m["fits_1x"]) / n, 4),
            "tts_fast_fit_rate": round(sum(1 for m in ms if m["fits_fast"]) / n, 4),
            "avg_applied_rate": round(sum(m["applied_rate"] for m in ms) / n, 4),
            "avg_syllables": round(sum(m["syl"] for m in ms) / n, 4),
            "avg_dur_1x": round(sum(m["dur_1x"] for m in ms) / n, 4),
            "avg_dur_final": round(sum(m["dur_final"] for m in ms) / n, 4),
            "empty_outputs": sum(1 for m in ms if not (m["text"] or "").strip()),
            "llm_attempts_total": sum(m.get("attempts", 0) for m in ms),
        }
    return out


def _print_summary(title: str, summary: dict) -> None:
    print(f"\n=== {title} ===")
    print(
        f"{'Yöntem':<15} {'N':>3} {'Hece Sığ':>9} {'TTS 1.0x':>9} {'TTS 1.2x':>9} "
        f"{'Ort. Hız':>9} {'Ort. Hece':>10} {'LLM Çağrı':>10}"
    )
    for method in METHODS:
        s = summary[method]
        print(
            f"{method:<15} {s['count']:>3} {s['syl_fit_rate'] * 100:>8.1f}% "
            f"{s['tts_1x_fit_rate'] * 100:>8.1f}% {s['tts_fast_fit_rate'] * 100:>8.1f}% "
            f"{s['avg_applied_rate']:>9.3f} {s['avg_syllables']:>10.2f} {s['llm_attempts_total']:>10}"
        )


def _measure_with_reuse(
    text: str,
    avail_sec: float,
    wav_path: Path,
    engine: str,
    voice: str,
    max_rate: float,
    cache: dict[str, dict],
) -> dict:
    key = (text or "").strip()
    if key in cache:
        return dict(cache[key])
    m = measure_tts_fit(key, avail_sec, wav_path, engine=engine, voice=voice, max_rate=max_rate)
    cache[key] = dict(m)
    return m


def main() -> None:
    ap = argparse.ArgumentParser(description="M3 tabanlarını dev kliplerinde çalıştırır.")
    ap.add_argument("--inputs", nargs="+", default=DEFAULT_INPUTS)
    ap.add_argument("--engine", default="edge")
    ap.add_argument("--voice", default="kadin")
    ap.add_argument("--provider", default="deepseek")
    ap.add_argument("--model", default=None)
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--limit", type=int, default=0, help="İşlenecek azami boşluk sayısı (0=hepsi)")
    ap.add_argument("--out", default="data/processed/m3_baselines_dev.json")
    ap.add_argument("--only-overflow", action="store_true")
    ap.add_argument("--max-llm-calls", type=int, default=60)
    args = ap.parse_args()

    model = args.model or default_model(args.provider)
    items: list[dict] = []
    skipped_items: list[dict] = []
    total_llm_calls = 0
    processed = 0
    stopped_budget = False

    with tempfile.TemporaryDirectory(prefix="m3_baselines_") as tmp:
        wav_dir = Path(tmp)
        for inp in args.inputs:
            src = Path(inp)
            clip_id = src.name.split(".desc.")[0]
            data = json.loads(src.read_text(encoding="utf-8"))

            for gap in data["gaps"]:
                if args.limit > 0 and processed >= args.limit:
                    break
                gid = gap["id"]
                desc = (gap.get("betimleme") or "").strip()
                priority = gap.get("onemli_an", "")
                avail_sec = gap["end"] - gap["start"] - LEAD - TAIL
                max_syl = capacity(gap["duration"], engine=args.engine, fast=True)
                orig_syl = count_syllables(desc)
                is_overflow = bool(desc) and orig_syl > max_syl

                if not desc:
                    skipped_items.append({"clip": clip_id, "id": gid, "reason": "betimleme yok"})
                    continue
                if max_syl < MIN_CAPACITY:
                    skipped_items.append({"clip": clip_id, "id": gid, "reason": f"kapasite < {MIN_CAPACITY}"})
                    continue
                if args.only_overflow and not is_overflow:
                    continue
                if is_overflow and total_llm_calls + (FIT_MAX_RETRIES + 2) > args.max_llm_calls:
                    print(
                        f"UYARI: DeepSeek çağrı tavanına ({args.max_llm_calls}) yaklaşıldı "
                        f"(kullanılan={total_llm_calls}); {clip_id} #{gid:02d} öncesinde durduruldu."
                    )
                    stopped_budget = True
                    break

                # Aynı boşlukta birebir aynı metni tekrar sentezlememek için küçük önbellek
                tts_cache: dict[str, dict] = {}
                prefix = f"{clip_id}_g{gid:02d}"

                res_tts = tts_only_fit(
                    desc, avail_sec, wav_dir / f"{prefix}_tts.wav",
                    engine=args.engine, voice=args.voice, max_rate=MAX_TTS_RATE,
                )
                tts_cache[res_tts["text"]] = {
                    k: res_tts[k]
                    for k in ("dur_1x", "dur_final", "applied_rate", "needed_rate", "fits_1x", "fits_fast", "skipped")
                }
                res_tts["syl_fits"] = res_tts["syl"] <= max_syl
                res_tts["attempts"] = 0

                res_fit_raw = fit(
                    desc, max_syl, provider=args.provider, model=model,
                    max_retries=FIT_MAX_RETRIES, priority=priority,
                )
                fit_tts = _measure_with_reuse(
                    res_fit_raw["text"], avail_sec, wav_dir / f"{prefix}_fit.wav",
                    args.engine, args.voice, MAX_TTS_RATE, tts_cache,
                )
                res_fit = {
                    **res_fit_raw,
                    **fit_tts,
                    "syl_fits": bool(res_fit_raw["text"].strip()) and res_fit_raw["syl"] <= max_syl,
                }
                total_llm_calls += res_fit_raw["attempts"]

                res_bon_raw = llm_best_of_n(
                    desc, max_syl, n=args.n, provider=args.provider, model=model, priority=priority,
                )
                bon_tts = _measure_with_reuse(
                    res_bon_raw["text"], avail_sec, wav_dir / f"{prefix}_bon.wav",
                    args.engine, args.voice, MAX_TTS_RATE, tts_cache,
                )
                res_bon = {
                    **res_bon_raw,
                    **bon_tts,
                    "syl_fits": bool(res_bon_raw["text"].strip()) and res_bon_raw["syl"] <= max_syl,
                }
                total_llm_calls += res_bon_raw["attempts"]

                item = {
                    "clip": clip_id,
                    "source": str(src),
                    "id": gid,
                    "start": gap["start"],
                    "end": gap["end"],
                    "duration": gap["duration"],
                    "avail_sec": round(avail_sec, 4),
                    "max_syl": max_syl,
                    "original": desc,
                    "original_syl": orig_syl,
                    "is_overflow": is_overflow,
                    "tts_only": _round_metrics(res_tts),
                    "llm_fit": _round_metrics(res_fit),
                    "llm_best_of_n": _round_metrics(res_bon),
                }
                items.append(item)
                processed += 1

                tag = "OVER" if is_overflow else "fit "
                print(
                    f"[{tag}] {clip_id} #{gid:02d} ({avail_sec:.2f}s, {orig_syl}/{max_syl} hece) | "
                    f"tts:{res_tts['dur_final']:.2f}s({res_tts['applied_rate']:.2f}x) "
                    f"fit:{res_fit['syl']}h/{res_fit['dur_final']:.2f}s({res_fit['applied_rate']:.2f}x,c={res_fit['attempts']}) "
                    f"bon:{res_bon['syl']}h/{res_bon['dur_final']:.2f}s({res_bon['applied_rate']:.2f}x,k={res_bon['n_valid_fitting']})"
                )

            if (args.limit > 0 and processed >= args.limit) or stopped_budget:
                break

    overflow_items = [it for it in items if it["is_overflow"]]
    summary_all = summarize(items)
    summary_over = summarize(overflow_items)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "inputs": args.inputs,
            "engine": args.engine,
            "voice": args.voice,
            "provider": args.provider,
            "model": model,
            "n": args.n,
            "limit": args.limit,
            "only_overflow": args.only_overflow,
            "max_rate": MAX_TTS_RATE,
            "lead_sec": LEAD,
            "tail_sec": TAIL,
            "evaluated_count": len(items),
            "overflow_count": len(overflow_items),
            "skipped_count": len(skipped_items),
            "total_llm_attempts": total_llm_calls,
            "stopped_due_to_budget": stopped_budget,
        },
        "summary": {
            "all": summary_all,
            "overflow": summary_over,
        },
        "items": items,
        "skipped": skipped_items,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    _print_summary("TÜM DEĞERLENDİRİLEN BOŞLUKLAR", summary_all)
    _print_summary("YALNIZ HECE TAŞAN (OVERFLOW) BOŞLUKLAR", summary_over)
    print(f"\nToplam LLM çağrı denemesi: {total_llm_calls} (tavan: {args.max_llm_calls})")
    print(f"Kaydedildi: {out_path}")


if __name__ == "__main__":
    main()

"""AS3 deneyi (3 test klibi): tts_only, llm_fit, llm_best_of_n ve turna_m3 adil karşılaştırma.

Tüm modeller ve ayarlar dondurulmuştur. Hiçbir yönteme ekstra priority/onemli_an verilmez.
"""
from __future__ import annotations

import argparse
import gc
import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import torch

from tvacc.as3_eval import METHODS, compute_turkish_fluency, summarize_as3
from tvacc.compress_data import has_format_or_content_defect, has_tense_shift, kept_verb
from tvacc.fit import fit
from tvacc.gaps import MAX_TTS_RATE, capacity, count_syllables
from tvacc.llm import default_model
from tvacc.m3_baselines import llm_best_of_n, measure_tts_fit
from tvacc.mix import LEAD, TAIL
from tvacc.ref_metrics import bertscore_pairs
from tvacc.turna_compress import DEFAULT_ADAPTER_DIR, _patch_hf, compress_turna, load_turna

FIT_MAX_RETRIES = 2
TTS_MAX_RETRIES = 3


def _round_metrics(rec: dict) -> dict:
    out = dict(rec)
    for key in ("dur_1x", "dur_final", "applied_rate", "needed_rate", "avail_sec", "gen_sec"):
        if isinstance(out.get(key), float):
            out[key] = round(out[key], 4)
    return out


def _measure_tts_with_retry(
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
    last_err: Exception | None = None
    for attempt in range(1, TTS_MAX_RETRIES + 1):
        try:
            res = measure_tts_fit(key, avail_sec, wav_path, engine=engine, voice=voice, max_rate=max_rate)
            cache[key] = dict(res)
            return res
        except Exception as exc:
            last_err = exc
            if attempt < TTS_MAX_RETRIES:
                time.sleep(2.0 * attempt)
    raise RuntimeError(f"TTS ölçümü {TTS_MAX_RETRIES} denemede başarısız: {key!r}") from last_err


def _annotate_quality(original: str, max_syl: int, method: str, rec: dict) -> dict:
    txt = (rec.get("text") or "").strip()
    syl = count_syllables(txt) if txt else 0
    syl_fits = bool(txt and syl <= max_syl)
    attempts = int(rec.get("attempts", 0) or 0)
    if method == "tts_only":
        attempt1_fits = None
    elif attempts == 0:
        attempt1_fits = syl_fits
    else:
        attempt1_fits = attempts == 1 and syl_fits

    defect_reason = has_format_or_content_defect(original, txt) if (txt and original) else None
    out = dict(rec)
    out.update(
        {
            "text": txt,
            "syl": syl,
            "syl_fits": syl_fits,
            "attempt1_fits": attempt1_fits,
            "kept_verb": bool(txt and original and kept_verb(original, txt)),
            "kip_kaymasi": bool(txt and original and has_tense_shift(original, txt)),
            "bozuk_bicim": defect_reason is not None,
            "bozuk_bicim_nedeni": defect_reason,
            "is_copy": bool(txt and txt == original),
            "is_empty": not bool(txt),
        }
    )
    return _round_metrics(out)


def _load_checkpoint(path: Path) -> dict[tuple[str, int], dict]:
    done: dict[tuple[str, int], dict] = {}
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        done[(str(row["clip"]), int(row["id"]))] = row
    return done


def _append_checkpoint(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()


def _llm_calls_in_row(row: dict) -> int:
    return int(row["llm_fit"].get("attempts", 0) or 0) + int(row["llm_best_of_n"].get("attempts", 0) or 0)


def main() -> None:
    ap = argparse.ArgumentParser(description="AS3 dondurulmuş test deneyi.")
    ap.add_argument("--splits", default="data/annotations/splits.json")
    ap.add_argument("--adapter", default=str(DEFAULT_ADAPTER_DIR))
    ap.add_argument("--engine", default="edge")
    ap.add_argument("--voice", default="kadin")
    ap.add_argument("--provider", default="deepseek")
    ap.add_argument("--model", default=None)
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--max-llm-calls", type=int, default=200)
    ap.add_argument("--num-beams", type=int, default=4)
    ap.add_argument("--retry-step", type=int, default=2)
    ap.add_argument("--max-new-tokens", type=int, default=96)
    ap.add_argument("--checkpoint", default="data/processed/as3_test_checkpoint.jsonl")
    ap.add_argument("--out", default="data/processed/as3_test_results.json")
    ap.add_argument("--fluency-model", default="ytu-ce-cosmos/turkish-gpt2")
    ap.add_argument("--fluency-fallback", default="redrussianarmy/gpt2-turkish-cased")
    args = ap.parse_args()

    t_start = time.perf_counter()
    splits = json.loads(Path(args.splits).read_text(encoding="utf-8"))
    test_clips: list[str] = list(splits["test"])
    model_name = args.model or default_model(args.provider)

    # 1) Tüm dolu test boşluklarını sabit sırada topla
    tasks: list[dict] = []
    for clip in test_clips:
        desc_path = Path("data/interim") / f"{clip}.desc.qwen3-vl-plus.json"
        data = json.loads(desc_path.read_text(encoding="utf-8"))
        for g in data["gaps"]:
            original = (g.get("betimleme") or g.get("original") or "").strip()
            if not original:
                continue
            max_syl = capacity(float(g["duration"]), engine=args.engine, fast=True)
            avail_sec = float(g["end"]) - float(g["start"]) - LEAD - TAIL
            orig_syl = count_syllables(original)
            tasks.append(
                {
                    "clip": clip,
                    "source": str(desc_path),
                    "id": int(g["id"]),
                    "start": float(g["start"]),
                    "end": float(g["end"]),
                    "duration": float(g["duration"]),
                    "avail_sec": avail_sec,
                    "max_syl": max_syl,
                    "original": original,
                    "original_syl": orig_syl,
                    "is_overflow": orig_syl > max_syl,
                }
            )

    ckpt_path = Path(args.checkpoint)
    ckpt = _load_checkpoint(ckpt_path)
    total_llm_calls = sum(_llm_calls_in_row(r) for r in ckpt.values())
    pending = [t for t in tasks if (t["clip"], t["id"]) not in ckpt]
    print(
        f"Test boşlukları: toplam={len(tasks)}, overflow={sum(t['is_overflow'] for t in tasks)}, "
        f"checkpoint={len(ckpt)}, kalan={len(pending)}, mevcut_llm_cagri={total_llm_calls}"
    )

    turna_model = None
    turna_tok = None
    stopped_budget = False

    if pending:
        # TURNA adaptörünü bir kez yükle (GPU varsa CUDA üzerinde).
        if any(t["is_overflow"] for t in pending):
            t_load = time.perf_counter()
            turna_model, turna_tok = load_turna(args.adapter)
            print(f"TURNA yüklendi: {args.adapter} ({time.perf_counter() - t_load:.1f}s)")

        try:
            with tempfile.TemporaryDirectory(prefix="as3_tts_") as tmpdir:
                wav_dir = Path(tmpdir)
                for idx, t in enumerate(pending, start=1):
                    clip, gid = t["clip"], t["id"]
                    orig = t["original"]
                    max_syl = t["max_syl"]
                    avail_sec = t["avail_sec"]
                    is_ov = t["is_overflow"]

                    if is_ov and total_llm_calls + (FIT_MAX_RETRIES + 2) > args.max_llm_calls:
                        print(
                            f"UYARI: DeepSeek çağrı tavanına ({args.max_llm_calls}) yaklaşıldı "
                            f"(kullanılan={total_llm_calls}); {clip} #{gid:02d} öncesinde duruldu."
                        )
                        stopped_budget = True
                        break

                    tts_cache: dict[str, dict] = {}
                    prefix = f"{clip}_g{gid:02d}"

                    # 1) tts_only
                    tts_m = _measure_tts_with_retry(
                        orig, avail_sec, wav_dir / f"{prefix}_tts.wav",
                        args.engine, args.voice, MAX_TTS_RATE, tts_cache,
                    )
                    rec_tts = _annotate_quality(
                        orig, max_syl, "tts_only",
                        {
                            "original": orig,
                            "original_syl": t["original_syl"],
                            "text": orig,
                            "max_syl": max_syl,
                            "avail_sec": avail_sec,
                            "attempts": 0,
                            "gen_sec": 0.0,
                            "skipped": tts_m.get("skipped"),
                            **tts_m,
                            "fits": bool(tts_m["fits_fast"]),
                        },
                    )

                    # 2) llm_fit (priority="" — adil kıyaslama)
                    t_gen = time.perf_counter()
                    fit_raw = fit(
                        orig, max_syl, provider=args.provider, model=model_name,
                        max_retries=FIT_MAX_RETRIES, priority="",
                    )
                    fit_gen_sec = time.perf_counter() - t_gen
                    fit_tts = _measure_tts_with_retry(
                        fit_raw["text"], avail_sec, wav_dir / f"{prefix}_fit.wav",
                        args.engine, args.voice, MAX_TTS_RATE, tts_cache,
                    )
                    rec_fit = _annotate_quality(
                        orig, max_syl, "llm_fit",
                        {
                            **fit_raw,
                            **fit_tts,
                            "fits": bool(fit_tts["fits_fast"]),
                            "gen_sec": fit_gen_sec,
                        },
                    )

                    # 3) llm_best_of_n (priority="" — adil kıyaslama)
                    t_gen = time.perf_counter()
                    bon_raw = llm_best_of_n(
                        orig, max_syl, n=args.n, provider=args.provider, model=model_name, priority="",
                    )
                    bon_gen_sec = time.perf_counter() - t_gen
                    bon_tts = _measure_tts_with_retry(
                        bon_raw["text"], avail_sec, wav_dir / f"{prefix}_bon.wav",
                        args.engine, args.voice, MAX_TTS_RATE, tts_cache,
                    )
                    rec_bon = _annotate_quality(
                        orig, max_syl, "llm_best_of_n",
                        {
                            **bon_raw,
                            **bon_tts,
                            "fits": bool(bon_tts["fits_fast"]),
                            "gen_sec": bon_gen_sec,
                        },
                    )

                    # 4) turna_m3 (dondurulmuş LoRA adaptör)
                    t_gen = time.perf_counter()
                    turna_raw = compress_turna(
                        orig, max_syl, model=turna_model, tokenizer=turna_tok,
                        num_beams=args.num_beams, retry_step=args.retry_step,
                        max_new_tokens=args.max_new_tokens,
                    )
                    turna_gen_sec = time.perf_counter() - t_gen
                    turna_tts = _measure_tts_with_retry(
                        turna_raw["text"], avail_sec, wav_dir / f"{prefix}_turna.wav",
                        args.engine, args.voice, MAX_TTS_RATE, tts_cache,
                    )
                    rec_turna = _annotate_quality(
                        orig, max_syl, "turna_m3",
                        {
                            **turna_raw,
                            **turna_tts,
                            "fits": bool(turna_tts["fits_fast"]),
                            "gen_sec": turna_gen_sec,
                        },
                    )

                    row = {
                        **t,
                        "avail_sec": round(avail_sec, 4),
                        "tts_only": rec_tts,
                        "llm_fit": rec_fit,
                        "llm_best_of_n": rec_bon,
                        "turna_m3": rec_turna,
                    }
                    _append_checkpoint(ckpt_path, row)
                    ckpt[(clip, gid)] = row
                    total_llm_calls += _llm_calls_in_row(row)

                    tag = "OVER" if is_ov else "fit "
                    print(
                        f"[{idx:02d}/{len(pending):02d} {tag}] {clip} #{gid:02d} "
                        f"({t['duration']:.2f}s, {t['original_syl']}/{max_syl}h) | "
                        f"fit:{rec_fit['syl']}h(c={rec_fit['attempts']},12x={int(rec_fit['fits_fast'])}) "
                        f"bon:{rec_bon['syl']}h(k={rec_bon.get('n_valid_fitting', 0)},12x={int(rec_bon['fits_fast'])}) "
                        f"tur:{rec_turna['syl']}h(a={rec_turna['attempts']},12x={int(rec_turna['fits_fast'])}) "
                        f"| llm_top={total_llm_calls}"
                    )
        finally:
            if turna_model is not None:
                del turna_model
                turna_model = None
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    if stopped_budget:
        raise RuntimeError(
            f"DeepSeek bütçe sınırı ({args.max_llm_calls}) nedeniyle deney tamamlanmadan durdu; "
            f"tamamlanan={len(ckpt)}/{len(tasks)}"
        )

    rows = [ckpt[(t["clip"], t["id"])] for t in tasks]
    total_llm_calls = sum(_llm_calls_in_row(r) for r in rows)

    # 2) Toplu BERTurk BERTScore (orijinal kaynağa karşı)
    t_bs = time.perf_counter()
    _patch_hf()
    pairs: list[tuple[str, str]] = []
    for m in METHODS:
        for row in rows:
            pairs.append(((row[m].get("text") or "").strip(), row["original"]))
    all_bs = bertscore_pairs(pairs)
    n_rows = len(rows)
    for mi, m in enumerate(METHODS):
        chunk = all_bs[mi * n_rows : (mi + 1) * n_rows]
        for row, sc in zip(rows, chunk):
            row[m]["bertscore"] = {k: round(float(v), 4) for k, v in sc.items()}
    bs_sec = time.perf_counter() - t_bs
    print(f"BERTurk BERTScore tamamlandı: {len(pairs)} çift ({bs_sec:.1f}s)")

    # 3) Toplu yerel Türkçe GPT-2 akıcılık (original + 4 yöntem)
    t_fl = time.perf_counter()
    fluency_texts: list[str] = [r["original"] for r in rows]
    for m in METHODS:
        fluency_texts.extend((r[m].get("text") or "").strip() for r in rows)
    used_fluency_model, all_fl = compute_turkish_fluency(
        fluency_texts,
        model_id=args.fluency_model,
        fallback_model_id=args.fluency_fallback,
    )
    for idx, row in enumerate(rows):
        fl_orig = all_fl[idx]
        row["original_fluency"] = {
            "nll": round(fl_orig["nll"], 4) if fl_orig["nll"] is not None else None,
            "ppl": round(fl_orig["ppl"], 4) if fl_orig["ppl"] is not None else None,
            "tokens": fl_orig["tokens"],
        }
    for mi, m in enumerate(METHODS, start=1):
        chunk = all_fl[mi * n_rows : (mi + 1) * n_rows]
        for row, fl in zip(rows, chunk):
            nll_r = round(fl["nll"], 4) if fl["nll"] is not None else None
            ppl_r = round(fl["ppl"], 4) if fl["ppl"] is not None else None
            row[m]["nll"] = nll_r
            row[m]["ppl"] = ppl_r
            row[m]["fluency"] = {"nll": nll_r, "ppl": ppl_r, "tokens": fl["tokens"]}
    fl_sec = time.perf_counter() - t_fl
    print(f"Türkçe akıcılık tamamlandı: model={used_fluency_model} ({fl_sec:.1f}s)")

    # 4) Özet ve anlamlılık testleri
    stats = summarize_as3(rows, n_boot=5000, seed=42)
    total_sec = time.perf_counter() - t_start

    payload = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "splits_file": args.splits,
            "test_clips": test_clips,
            "adapter": args.adapter,
            "engine": args.engine,
            "voice": args.voice,
            "provider": args.provider,
            "llm_model": model_name,
            "best_of_n": args.n,
            "max_retries_fit": FIT_MAX_RETRIES,
            "max_llm_calls": args.max_llm_calls,
            "total_llm_calls": total_llm_calls,
            "priority_given": False,
            "max_rate": MAX_TTS_RATE,
            "lead_sec": LEAD,
            "tail_sec": TAIL,
            "num_beams": args.num_beams,
            "retry_step": args.retry_step,
            "max_new_tokens": args.max_new_tokens,
            "fluency_model_id": used_fluency_model,
            "n_all": len(rows),
            "n_overflow": sum(bool(r["is_overflow"]) for r in rows),
            "bertscore_sec": round(bs_sec, 2),
            "fluency_sec": round(fl_sec, 2),
            "total_elapsed_sec": round(total_sec, 2),
        },
        **stats,
        "items": rows,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for scope in ("overflow", "all"):
        print(f"\n=== {scope.upper()} (n={stats['summary'][scope]['tts_only']['n']}) ===")
        for m in METHODS:
            s = stats["summary"][scope][m]
            print(
                f"  {m:14s} | syl={s['syl_fit_rate']:.3f} | a1={s['attempt1_fit_rate']} "
                f"| 1x={s['tts_1x_fit_rate']:.3f} | 1.2x={s['tts_12x_fit_rate']:.3f} "
                f"| rate={s['mean_rate']:.3f} | h={s['mean_syl']:.2f} "
                f"| kv={s['kept_verb_rate']:.3f} | kip={s['kip_kaymasi_rate']:.3f} "
                f"| bozuk={s['bozuk_bicim_rate']:.3f} | BS={s['bertscore_P']:.3f}/{s['bertscore_R']:.3f}/{s['bertscore_F1']:.3f} "
                f"| nll={s['mean_nll']} | ppl={s['median_ppl']} | llm={s['total_llm_calls']}"
            )
    print(f"\nToplam LLM çağrısı: {total_llm_calls} | Süre: {total_sec:.1f}s -> {out_path}")


if __name__ == "__main__":
    main()

"""TURNA tabanlı yerel hece kontrollü metin sıkıştırma (M3, #39b)."""
from __future__ import annotations

from pathlib import Path

import torch

from tvacc.compress_data import format_turna_input, kept_verb
from tvacc.fit import MIN_CAPACITY
from tvacc.gaps import count_syllables

MODEL_ID = "boun-tabi-LMG/TURNA"
DEFAULT_ADAPTER_DIR = Path("models/turna-m3-lora")


def _patch_hf() -> None:
    """Windows SSL ve symlink uyum yamaları (HF indirme öncesi)."""
    import huggingface_hub.file_download as fd
    import truststore

    truststore.inject_into_ssl()
    fd.are_symlinks_supported = lambda *a, **k: False


def load_turna(
    adapter_dir: str | Path | None = DEFAULT_ADAPTER_DIR,
    device: str | None = None,
    dtype=torch.bfloat16,
):
    """TURNA taban modelini ve varsa LoRA adaptörünü eval modunda yükler."""
    from peft import PeftModel
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    _patch_hf()
    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    base = AutoModelForSeq2SeqLM.from_pretrained(MODEL_ID, dtype=dtype)
    if adapter_dir is not None and Path(adapter_dir).exists():
        model = PeftModel.from_pretrained(base, str(adapter_dir))
    else:
        model = base
    return model.to(dev).eval(), tokenizer


def _dedupe_nonempty(candidates: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in candidates:
        text = (raw or "").strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def select_best_candidate(
    candidates: list[str],
    max_syl: int,
    src: str,
) -> tuple[str, int, bool]:
    """Adaylar içinden hece sınırına sığan ve hedefe en yakın en iyi adayı seçer.

    Dönüş: (seçilen_metin, hece_sayısı, sığdı_mı).
    """
    src_s = (src or "").strip()
    scored: list[tuple[int, str, int, bool, bool]] = []
    for idx, text in enumerate(_dedupe_nonempty(candidates)):
        syl = count_syllables(text)
        if syl <= 0:
            continue
        is_copy = text == src_s
        kv = kept_verb(src_s, text) if src_s else False
        scored.append((idx, text, syl, is_copy, kv))

    if not scored:
        return "", 0, False

    fitting = [item for item in scored if item[2] <= max_syl]
    if fitting:
        best = max(fitting, key=lambda x: (not x[3], x[2], x[4], -x[0]))
        return best[1], best[2], True

    best = min(scored, key=lambda x: (x[2], x[3], not x[4], x[0]))
    return best[1], best[2], False


def _infer_device(model, device: str | None) -> str:
    if device is not None:
        return device
    try:
        return str(next(model.parameters()).device)
    except (StopIteration, AttributeError, TypeError):
        return "cpu"


def ensure_eos(ids: list[int], eos_id: int | None, max_length: int | None = None) -> list[int]:
    """Token dizisinin eos_id ile bitmesini sağlar (TURNA T5TokenizerFast post_processor içermez)."""
    out = list(ids)
    if max_length is not None and len(out) > max_length:
        out = out[:max_length]
    if eos_id is None:
        return out
    if not out or out[-1] != eos_id:
        if max_length is not None and len(out) >= max_length:
            out = out[: max(0, max_length - 1)]
        out.append(eos_id)
    return out


def _generate_candidates(
    desc: str,
    target_syl: int,
    model,
    tokenizer,
    dev: str,
    num_beams: int,
    max_new_tokens: int,
) -> list[str]:
    prompt = format_turna_input(desc, target_syl)
    eos_id = getattr(tokenizer, "eos_token_id", None)
    pad_id = getattr(tokenizer, "pad_token_id", None)
    enc = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=160)
    raw_ids = enc["input_ids"][0]
    id_list = raw_ids.tolist() if hasattr(raw_ids, "tolist") else list(raw_ids)
    fixed_ids = ensure_eos(id_list, eos_id, max_length=160)
    if fixed_ids != id_list:
        fixed_mask = [1] * len(fixed_ids)
        if isinstance(raw_ids, torch.Tensor):
            enc["input_ids"] = torch.tensor([fixed_ids], dtype=raw_ids.dtype)
            enc["attention_mask"] = torch.tensor([fixed_mask], dtype=enc["attention_mask"].dtype)
        else:
            enc["input_ids"] = [fixed_ids]
            enc["attention_mask"] = [fixed_mask]
    if hasattr(enc, "to"):
        enc = enc.to(dev)
    with torch.no_grad():
        out_ids = model.generate(
            **enc,
            num_beams=num_beams,
            num_return_sequences=num_beams,
            do_sample=False,
            early_stopping=True,
            max_new_tokens=max_new_tokens,
            eos_token_id=eos_id,
            pad_token_id=pad_id,
        )
    return [s.strip() for s in tokenizer.batch_decode(out_ids, skip_special_tokens=True)]


def compress_turna(
    desc: str,
    max_syl: int,
    model=None,
    tokenizer=None,
    device: str | None = None,
    num_beams: int = 4,
    retry_step: int = 2,
    max_new_tokens: int = 96,
) -> dict:
    """fit.py sözleşmesiyle uyumlu yerel TURNA sıkıştırma çıkarımı."""
    orig = desc or ""
    orig_syl = count_syllables(orig)
    base = {"original": orig, "original_syl": orig_syl, "max_syl": max_syl}

    if not orig.strip():
        return {**base, "text": "", "syl": 0, "fits": True, "attempts": 0, "skipped": "betimleme yok", "candidates": []}
    if max_syl < MIN_CAPACITY:
        return {
            **base,
            "text": "",
            "syl": 0,
            "fits": True,
            "attempts": 0,
            "skipped": f"kapasite < {MIN_CAPACITY}",
            "candidates": [],
        }
    if orig_syl <= max_syl:
        return {**base, "text": orig, "syl": orig_syl, "fits": True, "attempts": 0, "skipped": None, "candidates": []}

    if model is None or tokenizer is None:
        model, tokenizer = load_turna(device=device)
    dev = _infer_device(model, device)

    all_cands = _generate_candidates(orig, max_syl, model, tokenizer, dev, num_beams, max_new_tokens)
    best_text, best_syl, fits = select_best_candidate(all_cands, max_syl, orig)
    attempts = 1

    if not fits and (max_syl - retry_step) >= MIN_CAPACITY:
        retry_target = max(MIN_CAPACITY, max_syl - retry_step)
        retry_cands = _generate_candidates(orig, retry_target, model, tokenizer, dev, num_beams, max_new_tokens)
        all_cands = all_cands + retry_cands
        best_text, best_syl, fits = select_best_candidate(all_cands, max_syl, orig)
        attempts = 2

    return {
        **base,
        "text": best_text,
        "syl": best_syl,
        "fits": fits,
        "attempts": attempts,
        "skipped": None,
        "candidates": _dedupe_nonempty(all_cands),
    }

"""M3 sıkıştırma tabanları: yalnız TTS hızlandırma ve tek çağrı Best-of-N LLM + gerçek TTS ölçümü."""
from __future__ import annotations

import math
from pathlib import Path

from tvacc.fit import MIN_CAPACITY
from tvacc.gaps import MAX_TTS_RATE, count_syllables
from tvacc.llm import chat, parse_json
from tvacc.tts import synthesize

BEST_OF_N_SYSTEM_PROMPT = """Sen Türkçe sesli betimleme editörüsün. Verilen betimlemeyi, belirtilen hece sınırını aşmayacak biçimde farklı kısalık ve sıkıştırma düzeylerinde yeniden yazarsın.
Kurallar:
- En önemli görsel eylemi ya da değişikliği koru; ayrıntıları at.
- Yer birden fazla olaya yetmiyorsa yalnız önemli anı anlat; diğer olayları tamamen at.
- Korunması gereken an bir tepkiyse (ani şaşkınlık, ağlama, gülme) onu koru; aksi halde eylemi öne al, ifadeyi at.
- Film terimi kullanma (kamera, kare, çekim).
- Yeni bilgi ekleme; yalnız verilen betimlemedeki bilgiyi kullan.
- Şimdiki zaman, nesnel dil. Gerekirse özneyi düşür, zarf-fiil (-arak, -ıp) kullan, sıfatları azalt.
- Dilbilgisi doğru, doğal Türkçe yaz.
- Türkçede hece sayısı ünlü sayısıdır; adayların bir kısmı sınıra çok yakın, bir kısmı güvenlik payı bırakacak kadar kısa olsun ama tamamı anlamlı kalsın.
Yanıtı yalnız JSON olarak ver: {"adaylar": ["...", "..."]}"""


def measure_tts_fit(
    text: str,
    avail_sec: float,
    wav_path: str | Path,
    engine: str = "edge",
    voice: str = "kadin",
    max_rate: float = MAX_TTS_RATE,
) -> dict:
    """Metni gerçek TTS ile seslendirir; 1.0x ve gerekirse hızlandırılmış (<= max_rate) sığmayı ölçer."""
    cleaned = (text or "").strip()
    if not cleaned:
        return {
            "dur_1x": 0.0,
            "dur_final": 0.0,
            "applied_rate": 1.0,
            "needed_rate": 0.0,
            "fits_1x": True,
            "fits_fast": True,
            "skipped": "betimleme yok",
        }
    if avail_sec <= 0:
        return {
            "dur_1x": 0.0,
            "dur_final": 0.0,
            "applied_rate": 1.0,
            "needed_rate": None,
            "fits_1x": False,
            "fits_fast": False,
            "skipped": "avail_sec <= 0",
        }

    wav_path = Path(wav_path)
    dur_1x = float(synthesize(cleaned, wav_path, engine=engine, voice=voice, rate=1.0))
    needed_rate = dur_1x / avail_sec
    if dur_1x <= avail_sec:
        return {
            "dur_1x": dur_1x,
            "dur_final": dur_1x,
            "applied_rate": 1.0,
            "needed_rate": needed_rate,
            "fits_1x": True,
            "fits_fast": True,
            "skipped": None,
        }

    # Süre hızla ters orantılı; %5'lik adımlara yuvarla (mix.voice_gaps ile aynı kural)
    applied_rate = min(max_rate, math.ceil(needed_rate * 20) / 20)
    if applied_rate > 1.0:
        dur_final = float(synthesize(cleaned, wav_path, engine=engine, voice=voice, rate=applied_rate))
    else:
        dur_final = dur_1x
    return {
        "dur_1x": dur_1x,
        "dur_final": dur_final,
        "applied_rate": applied_rate,
        "needed_rate": needed_rate,
        "fits_1x": False,
        "fits_fast": dur_final <= avail_sec,
        "skipped": None,
    }


def tts_only_fit(
    desc: str,
    avail_sec: float,
    wav_path: str | Path,
    engine: str = "edge",
    voice: str = "kadin",
    max_rate: float = MAX_TTS_RATE,
) -> dict:
    """Taban A: Metni hiç kısaltmadan yalnız TTS hızlandırmasıyla (<= max_rate) sığdırmayı ölçer."""
    cleaned = (desc or "").strip()
    syl = count_syllables(cleaned)
    m = measure_tts_fit(cleaned, avail_sec, wav_path, engine=engine, voice=voice, max_rate=max_rate)
    return {
        "original": desc,
        "original_syl": syl,
        "text": cleaned,
        "syl": syl,
        "avail_sec": avail_sec,
        **m,
        "fits": m["fits_fast"],
    }


def llm_best_of_n(
    desc: str,
    max_syl: int,
    n: int = 5,
    provider: str = "deepseek",
    model: str | None = None,
    priority: str = "",
) -> dict:
    """Taban B: Tek LLM çağrısıyla n aday üretir; sığanlardan en çok heceliyi, hiçbiri sığmazsa en kısayı seçer."""
    if n < 1:
        raise ValueError(f"n >= 1 olmalı; verilen: {n}")

    base = {"original": desc, "original_syl": count_syllables(desc or ""), "max_syl": max_syl}
    if not (desc or "").strip():
        return {
            **base, "text": "", "syl": 0, "fits": True, "attempts": 0,
            "skipped": "betimleme yok", "candidates": [], "n_valid_fitting": 0,
        }
    if max_syl < MIN_CAPACITY:
        return {
            **base, "text": "", "syl": 0, "fits": True, "attempts": 0,
            "skipped": f"kapasite < {MIN_CAPACITY}", "candidates": [], "n_valid_fitting": 0,
        }
    if base["original_syl"] <= max_syl:
        return {
            **base, "text": desc, "syl": base["original_syl"], "fits": True, "attempts": 0,
            "skipped": None, "candidates": [{"text": desc, "syl": base["original_syl"], "fits": True}],
            "n_valid_fitting": 1,
        }

    user = (
        f"Hece sınırı: {max_syl}\n"
        f"Aday sayısı: {n}\n"
        f"Betimleme: {desc}"
        + (f"\nKorunması gereken önemli an (tepki ve yüz ifadesi dahil): {priority}" if priority else "")
        + f"\nFarklı kısalık ve sıkıştırma düzeylerinde tam {n} aday üret."
    )
    messages = [
        {"role": "system", "content": BEST_OF_N_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    raw = chat(provider, messages, model=model, json_mode=True)
    parsed = parse_json(raw) or {}
    raw_candidates = parsed.get("adaylar") if isinstance(parsed, dict) else None
    if not isinstance(raw_candidates, list):
        raw_candidates = []

    candidates: list[dict] = []
    seen: set[str] = set()
    for item in raw_candidates:
        if not isinstance(item, str):
            continue
        text = item.strip()
        if not text or text in seen:
            continue
        seen.add(text)
        syl = count_syllables(text)
        candidates.append({"text": text, "syl": syl, "fits": syl <= max_syl})

    fitting = [c for c in candidates if c["fits"]]
    if fitting:
        chosen = max(fitting, key=lambda c: c["syl"])
        chosen_text, chosen_syl, chosen_fits = chosen["text"], chosen["syl"], True
    elif candidates:
        chosen = min(candidates, key=lambda c: c["syl"])
        chosen_text, chosen_syl, chosen_fits = chosen["text"], chosen["syl"], False
    else:
        chosen_text, chosen_syl, chosen_fits = "", 0, False

    return {
        **base,
        "text": chosen_text,
        "syl": chosen_syl,
        "fits": chosen_fits,
        "attempts": 1,
        "skipped": None,
        "candidates": candidates,
        "n_valid_fitting": len(fitting),
    }

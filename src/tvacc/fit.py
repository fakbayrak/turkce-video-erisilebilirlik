"""Betimlemeyi boşluğun hece kapasitesine sığdırma tabanı (M3 tabanı): LLM + sayaçla doğrulama."""
from __future__ import annotations

from tvacc.describe import _parse_json
from tvacc.gaps import count_syllables
from tvacc.llm import chat

MIN_CAPACITY = 4  # bundan az hecelik boşluğa betimleme konmaz

SYSTEM_PROMPT = """Sen Türkçe sesli betimleme editörüsün. Verilen betimlemeyi, belirtilen hece sınırını aşmayacak biçimde kısaltırsın.
Kurallar:
- En önemli görsel eylemi ya da değişikliği koru; ayrıntıları at.
- Yer birden fazla olaya yetmiyorsa yalnız önemli anı anlat; diğer olayları tamamen at.
- Korunması gereken an bir tepkiyse (ani şaşkınlık, ağlama, gülme) onu koru; aksi halde eylemi öne al, ifadeyi at.
- Film terimi kullanma (kamera, kare, çekim).
- Yeni bilgi ekleme; yalnız verilen betimlemedeki bilgiyi kullan.
- Şimdiki zaman, nesnel dil. Gerekirse özneyi düşür, zarf-fiil (-arak, -ıp) kullan, sıfatları azalt.
- Dilbilgisi doğru, doğal Türkçe yaz.
- Türkçede hece sayısı ünlü sayısıdır; sınırı aşma.
Yanıtı yalnız JSON olarak ver: {"metin": "..."}"""


def fit(desc: str, max_syl: int, provider: str = "deepseek", model: str | None = None, max_retries: int = 2,
        priority: str = "") -> dict:
    """Sığdırılmış metni, hece sayısını, sığıp sığmadığını ve deneme sayısını döndürür."""
    base = {"original": desc, "original_syl": count_syllables(desc), "max_syl": max_syl}
    if not desc:
        return {**base, "text": "", "syl": 0, "fits": True, "attempts": 0, "skipped": "betimleme yok"}
    if max_syl < MIN_CAPACITY:
        return {**base, "text": "", "syl": 0, "fits": True, "attempts": 0, "skipped": f"kapasite < {MIN_CAPACITY}"}
    if base["original_syl"] <= max_syl:
        return {**base, "text": desc, "syl": base["original_syl"], "fits": True, "attempts": 0, "skipped": None}

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Hece sınırı: {max_syl}\nBetimleme: {desc}"
                                    + (f"\nKorunması gereken önemli an (tepki ve yüz ifadesi dahil): {priority}" if priority else "")},
    ]
    text, syl = "", 0
    for attempt in range(1, max_retries + 2):
        raw = chat(provider, messages, model=model, json_mode=True)
        text = ((_parse_json(raw) or {}).get("metin") or "").strip()
        syl = count_syllables(text)
        if text and syl <= max_syl:
            return {**base, "text": text, "syl": syl, "fits": True, "attempts": attempt, "skipped": None}
        messages += [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": f"Bu metin {syl} hece; sınır {max_syl}. Daha da kısalt."},
        ]
    return {**base, "text": text, "syl": syl, "fits": False, "attempts": max_retries + 1, "skipped": None}

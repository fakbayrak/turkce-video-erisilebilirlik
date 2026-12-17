"""Türkçe betimleme cümlelerinden LLM ile anlamsal rol (SRL) çerçevesi çıkarımı (DeepSeek, toplu çağrı).

"-e" hâli kuralı: canlı -> alici, cansız/yön -> yer.
Rol eşlemesi (PropBank): ozne=ARG0 (etken) / ARG1 (edilgen-geçişsiz), nesne=ARG1, alici=ARG2,
arac=ARGM-MNR/INS, yer=ARGM-LOC/DIR, zaman=ARGM-TMP, olumsuz=ARGM-NEG.
"""
from __future__ import annotations

import json

from tvacc.llm import chat, parse_json

BATCH = 15
ALANLAR = ("yuklem", "yuklem_yuzey", "ozne", "ozne_dusuk", "nesne", "alici", "arac", "yer", "zaman", "olumsuz", "kip", "bagli", "edilgen")

SISTEM = """Türkçe sesli betimleme cümlelerinden anlamsal rol çerçevesi çıkarırsın. Yalnız JSON döndür.
Her cümle için bir ya da birkaç çerçeve ver: ana yüklem + zarf-fiil (-ıp, -arak, -ınca...) yüklemleri (bunlarda "bagli": true).
Çerçeve alanları:
- yuklem: sözlük biçimi, mastar ("açmak"); yardımcı fiilli birleşiklerde tamamı ("fark etmek", "yardım etmek")
- yuklem_yuzey: cümledeki çekimli/ek almış hali ("açıyor")
- ozne: özne metni ya da null
- ozne_dusuk: özne cümlede yazılı değilse true. Bu durumda "ozne"ye önceki cümlelerden (BAĞLAM ve önceki cümleler) taşınan özneyi yaz; bulunamazsa null.
- nesne, alici (kime/neye), arac (neyle/nasıl), yer (nerede/nereye/nereden), zaman: metin ya da null. Metni cümledeki ifadeyle yaz, kısa tut.
- olumsuz: yüklem olumsuzsa (-me/-ma, değil, yok) true
- kip: "bildirme" | "emir" | "soru" | "şart" | "diğer"
- bagli: zarf-fiil yüklemiyse true, ana yüklemde false
- edilgen: yüklem edilgen/geçişsiz-edilgen ise true (-ıl/-ın/-n: ekleniyor, yıkanıyor, bölünüyor). Edilgende etken özne yoktur: ozne_dusuk=false, ozne=null (özne cümlede yazılıysa o, yani nesne gibi davranan varlık) ve önceki cümleden özne TAŞIMA.
- Özne cümlede yazılıysa ozne_dusuk her zaman false.
- "-e/-a" hâlli tümleç tek kurala bağlı: canlı/insan ise (adama, çocuğa, kıza) alici; cansız ya da yön/yer ise (paraya, etrafa, eve, karşıya) nesne değil yer. Bu kural bakmak, vermek gibi tüm fiillerde aynıdır.
Cümleler birbirinin devamıdır; "o", "adam" gibi gönderimleri önceki cümlenin öznesine bağlama. Çıktı:
{"cumleler":[{"i":0,"cerceveler":[{...}]}]}  (i = girdi sırası, her cümle tam bir kez)
Örnekler:
"Adam kapıyı açıyor." -> {"yuklem":"açmak","yuklem_yuzey":"açıyor","ozne":"Adam","ozne_dusuk":false,"nesne":"kapıyı","alici":null,"arac":null,"yer":null,"zaman":null,"olumsuz":false,"kip":"bildirme","bagli":false,"edilgen":false}
(önceki cümle öznesi "Kadın") "Çantasını alıp sokağa çıkıyor." -> iki çerçeve: {"yuklem":"almak","yuklem_yuzey":"alıp","ozne":"Kadın","ozne_dusuk":true,"nesne":"çantasını",...,"bagli":true} ve {"yuklem":"çıkmak","yuklem_yuzey":"çıkıyor","ozne":"Kadın","ozne_dusuk":true,"yer":"sokağa",...,"bagli":false}
"Çocuk babasına cevap vermiyor." -> {"yuklem":"cevap vermek","yuklem_yuzey":"vermiyor","ozne":"Çocuk","ozne_dusuk":false,"nesne":"cevap","alici":"babasına","olumsuz":true,...}
"Eldivene para ekleniyor." -> {"yuklem":"eklemek","yuklem_yuzey":"ekleniyor","ozne":null,"ozne_dusuk":false,"nesne":"para","alici":null,"yer":"Eldivene","edilgen":true,...}
"Akşam elleriyle yüzünü kapatıyor." -> {"yuklem":"kapatmak","ozne":null,"ozne_dusuk":true,"nesne":"yüzünü","arac":"elleriyle","zaman":"Akşam",...}"""


def _bos(c: dict) -> dict:
    """Eksik alanları doldurur, bilinmeyenleri atar."""
    return {k: c.get(k) for k in ALANLAR} | {
        "ozne_dusuk": bool(c.get("ozne_dusuk")), "olumsuz": bool(c.get("olumsuz")), "bagli": bool(c.get("bagli")),
        "edilgen": bool(c.get("edilgen"))}


def parse_response(text: str, n: int) -> list[list[dict]]:
    """Yanıt metnini n cümlelik çerçeve listesine çevirir; eksik/bozuk cümle -> []."""
    out: list[list[dict]] = [[] for _ in range(n)]
    data = parse_json(text) or {}
    for item in data.get("cumleler", []):
        i = item.get("i") if isinstance(item, dict) else None
        if isinstance(i, int) and 0 <= i < n:
            out[i] = [_bos(c) for c in item.get("cerceveler", []) if isinstance(c, dict)]
    return out


def carry_subjects(frames: list[list[dict]]) -> list[list[dict]]:
    """Düşük özne alanı boş kalan çerçevelere önceki cümlenin (varsa ana) çerçevesinin öznesini taşır.
    LLM'in kaçırdığı durumlar için güvenlik ağı; zaten dolu öznelere dokunmaz."""
    last = None
    for sent in frames:
        for f in sent:
            if f["edilgen"]:
                f["ozne_dusuk"] = False  # edilgende özne taşınmaz
                continue
            if f["ozne_dusuk"] and not f["ozne"]:
                f["ozne"] = last
            if f["ozne"]:
                last = f["ozne"]
    return frames


def extract(sentences: list[str], context: list[str] | None = None, provider: str = "deepseek") -> list[dict]:
    """Her cümle için {"cumle", "cerceveler": [...]} döndürür (girdi sırası korunur).
    `context`: ilk cümleden önceki cümleler (düşük özne taşıma için)."""
    frames: list[list[dict]] = []
    for s in range(0, len(sentences), BATCH):
        part = sentences[s:s + BATCH]
        prev = ((context or []) + sentences[:s])[-3:]  # shortcut: yalnız son 3 önceki cümle bağlam, uzun gönderim zincirleri kaçabilir
        user = ("BAĞLAM (önceki cümleler, çıkarım yapma):\n" + "\n".join(prev) + "\n\n" if prev else "")
        user += "CÜMLELER:\n" + "\n".join(f"{i}: {t}" for i, t in enumerate(part))
        if provider == "claude":  # Claude Code başsız modu (abonelik); ikinci bağımsız etiketçi
            from tvacc.evaluate import _claude
            text = _claude(f"{SISTEM}\n\n{user}")
        else:
            text = chat(provider, [{"role": "system", "content": SISTEM}, {"role": "user", "content": user}],
                        json_mode=True, max_tokens=8000)
        frames += parse_response(text, len(part))
    carry_subjects(frames)
    for t, fs in zip(sentences, frames):  # özne cümlede yazılıysa düşük değildir (shortcut: yüzey eşlemesi, ek almış özne kaçabilir)
        for f in fs:
            if f["ozne"] and f["ozne"].lower() in t.lower():
                f["ozne_dusuk"] = False
    return [{"cumle": t, "cerceveler": f} for t, f in zip(sentences, frames)]


if __name__ == "__main__":
    print(json.dumps(extract(["Adam kapıyı açıyor.", "Çıkıp gidiyor."]), ensure_ascii=False, indent=1))

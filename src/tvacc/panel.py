"""S3 LLM puanlama paneli: istem + yanıt ayrıştırma/doğrulama (API çağrısı yok)."""
from __future__ import annotations

from tvacc.llm import parse_json

DIMS = ("Doğruluk", "Önem", "Anlaşılırlık", "Zamanlama")
_ALIAS = {"dogruluk": "Doğruluk", "onem": "Önem", "anlasilirlik": "Anlaşılırlık", "zamanlama": "Zamanlama"}

RUBRIC = """Sen Türkçe sesli betimleme (görme engelliler için görüntü anlatımı) puanlayıcısısın. Aynı diyalog boşluğu için 3 farklı betimleme (A, B, C) verilecek; hangi sistemden geldikleri bilinmiyor. Her biri için 4 boyutu 1-5 tam sayıyla puanla, her boyutu ayrı değerlendir (biri düşük diye hepsini düşürme). 2 ve 4 ara durumdur.
- Doğruluk: söylenen ekranda gerçekten var mı? 5: her söylenen ekranda var (kişi, eylem, nesne doğru). 3: çoğu doğru, bir parça yanlış ya da kesin olmayan tahmin. 1: ana içerik uydurma ya da yanlış kişi/eylem.
- Önem: o anda anlatılması gereken en önemli görsel bilgi seçilmiş mi? 5: hikâyeyi/anlamı belirleyen olay anlatılmış. 3: sahneyle ilgili ama ikincil bilgi; asıl olay anlatılmamış ya da kısmen. 1: önemsiz ayrıntı; asıl olay kaçmış.
- Anlaşılırlık: görmeyen dinleyici kimin ne yaptığını anlıyor mu? 5: özne ve eylem açık, Türkçe doğal, tek dinlemede anlaşılır. 3: anlaşılır ama özne belirsiz, cümle ağır ya da biraz yapay. 1: kimin ne yaptığı anlaşılmıyor; bozuk Türkçe.
- Zamanlama: anlatılan olay bu boşluğun zamanına (Başlangıç-Bitiş arası ya da hemen çevresi) mi ait? 5: tam bu boşlukta ya da hemen ardından. 3: belirgin erken/geç ama ilişki kurulabilir. 1: olay boşluktan çok önce/sonra; yanıltır. Betimlemenin boşluk içindeki saniyesine bakma, yalnız olayın zamanına bak.
Kurallar: "kadın/adam" demek hata değil (kimin kim olduğu belirsizse yalnız Anlaşılırlık). Metnin süreye sığıp sığmadığı konu dışı. Kısmen doğru cümlede Doğruluk 2-3. Doğru ama önemsiz cümlede Doğruluk 5, Önem 1-2.
"(boş)" betimleme: boşlukta anlatılacak önemli bir şey yoksa yalnız Önem 5, önemli olay kaçmışsa yalnız Önem 1; diğer boyutlar null.
"en_iyi": boşluk için A, B ya da C (eşitlikte birini seç).
Yalnız şu JSON'u döndür: {"A": {"Doğruluk": 1-5, "Önem": 1-5, "Anlaşılırlık": 1-5, "Zamanlama": 1-5}, "B": {...}, "C": {...}, "en_iyi": "A"}"""


def build_prompt(start: float, end: float, items: dict[str, str]) -> str:
    """items: kod -> betimleme metni (boş string = '(boş)')."""
    lines = "\n".join(f'{k}: {t.strip() or "(boş)"}' for k, t in items.items())
    return (f"{RUBRIC}\n\nBoşluk: klip içi {start:.1f}-{end:.1f} sn (görsel bu aralığın çevresini gösterir).\n"
            f"Betimlemeler:\n{lines}")


def _score(v) -> int | None:
    # bool int alt sınıfıdır; 4.0 gibi tam sayı değerli float kabul, 4.5 ve metin reddedilir
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or not 1 <= v <= 5:
        return None
    return int(v)


def parse_response(raw: str, codes: list[str], empty: set[str] = frozenset()) -> dict:
    """{kod: {boyut: 1-5 | None}, 'en_iyi': kod | None}. Boş betimlemede yalnız Önem tutulur. Ayrışmazsa None döner."""
    d = parse_json(raw or "")
    if not isinstance(d, dict):
        return {}
    d = {str(k).strip().upper() if len(str(k)) == 1 else k: v for k, v in d.items()}
    out: dict = {}
    for c in codes:
        row = d.get(c)
        row = {_ALIAS.get(str(k).lower().translate(str.maketrans("ğüşıöçĞÜŞİÖÇ", "gusiocgusioc")), k): v
               for k, v in row.items()} if isinstance(row, dict) else {}
        out[c] = {m: _score(row.get(m)) for m in DIMS}
        if c in empty:
            out[c] = {m: (v if m == "Önem" else None) for m, v in out[c].items()}
    best = str(d.get("en_iyi", "")).strip().upper()
    out["en_iyi"] = best if best in codes else None
    return out

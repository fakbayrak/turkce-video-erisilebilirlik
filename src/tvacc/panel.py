"""S3 LLM puanlama paneli: istem + yanıt ayrıştırma/doğrulama (API çağrısı yok)."""
from __future__ import annotations

from tvacc.llm import parse_json

DIMS = ("Doğruluk", "Önem", "Anlaşılırlık")
_ALIAS = {"dogruluk": "Doğruluk", "onem": "Önem", "anlasilirlik": "Anlaşılırlık"}

# docs/s3_puanlama_rubrigi.md ile eş (2026-12-17 sürümü: 3 boyut, videoyla doğrulanmış çapalar)
RUBRIC = """Sen Türkçe sesli betimleme (görme engelliler için görüntü anlatımı) puanlayıcısısın. Aynı diyalog boşluğu için 3 farklı betimleme (A, B, C) verilecek; hangi sistemden geldikleri bilinmiyor. Her biri için 3 boyutu 1-5 tam sayıyla puanla, her boyutu ayrı değerlendir (biri düşük diye hepsini düşürme). 2 ve 4 ara durumdur: iki çapa arasında kalıyorsa ara değeri ver.
- Doğruluk: söylenen ekranda gerçekten var mı?
  5: her söylenen ekranda var; kişi, eylem, nesne doğru. Örn. "Bıyıklı adam kahverengi bir atın yanından geçiyor." (adam bıyıklı ve atın yanından geçiyor)
  4: küçük bir ayrıntı abartılmış. Örn. "Adam yıkık duvarların arasında yürüyor." (adam yürüyor ama duvarlar yıkık değil, yalnız dış cephe hasarlı)
  3: çoğu doğru, bir parça yanlış ya da kesin olmayan tahmin. Örn. "Sakallı adam pencereden dışarı bakıp çocuğa yöneliyor." (adam çocuğa yöneliyor ama avludan bakıyor ve bıyıklı)
  1: ana içerik uydurma ya da yanlış kişi/eylem (ör. kızı oğlan, koyunu köpek sanmak; sahnede olmayan eylem).
- Önem: o anda anlatılması gereken en önemli görsel bilgi seçilmiş mi?
  5: hikâyeyi/anlamı belirleyen olay anlatılmış. Örn. "Bıyıklı adam ceketini asıyor." (eve dönen adamın yerleşmesi)
  3: sahneyle ilgili ama ikincil; asıl olay anlatılmamış ya da kısmen. Örn. atın yanından geçtiği söylenmiş ama ata eliyle hafifçe vurduğu (yakınlığı) söylenmemiş.
  1: önemsiz ayrıntı; asıl olay kaçmış. Örn. "İnek yeri eşeliyor, at başı eğik." (aynı anda çocuk bahçeden bir şey alıyor, adam ceketini asıyor; bunlar söylenmemiş)
- Anlaşılırlık: görmeyen dinleyici kimin ne yaptığını anlıyor mu?
  5: özne ve eylem açık, Türkçe doğal, tek dinlemede anlaşılır. Örn. "Bıyıklı adam içeri giriyor, at dışarıda bekliyor."
  3: anlaşılır ama özne belirsiz, cümle ağır ya da biraz yapay. Örn. "Karanlıkta sobada ateş yakan el seçilir." (kimin eli belirsiz, "seçilir" yapay)
  1: kimin ne yaptığı anlaşılmıyor; bozuk ya da çevrilmiş gibi Türkçe.
Kurallar:
- Kısmen doğru cümlede Doğruluk 2-3; Önem yalnız doğru aktarılan kısma göre.
- Tamamen yanlış cümlede (Doğruluk 1) Önem 1.
- Anlaşılırlık yalnız dil ve açıklıktır, doğruluk ve önemden bağımsız: ekranda köpek varken "Çocuklar koyunu tutuyor." -> Doğruluk 1, Önem 1, Anlaşılırlık 5.
- Doğru ama önemsiz cümlede Doğruluk 5 olabilir, Önem 1-2.
- Boşlukta anlatılacak önemli görsel bir şey yoksa ama betimleme yazılmışsa Önem en fazla 2.
- "kadın/adam" demek hata değil; kimin kim olduğu belirsizse yalnız Anlaşılırlık'ta değerlendir.
- Metnin süreye sığıp sığmadığı ve zamanlama konu dışı.
"(boş)" betimleme: boşlukta anlatılacak önemli bir şey yoksa yalnız Önem 5, önemli olay kaçmışsa yalnız Önem 1; diğer boyutlar null.
"en_iyi": boşluk için A, B ya da C (eşitlikte birini seç; hepsi kötüyse en az kötüsü).
Yalnız şu JSON'u döndür: {"A": {"Doğruluk": 1-5, "Önem": 1-5, "Anlaşılırlık": 1-5}, "B": {...}, "C": {...}, "en_iyi": "A"}"""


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

"""İki aşamalı sesli betimleme (AutoAD-Zero tarzı).
Aşama 1: VLM klibi pencereler halinde ~1 kare/sn görür, zaman damgalı olay günlüğü çıkarır (uzunluk sınırı yok).
Aşama 2: LLM olay günlüğü + diyalog + boşluklardan, her boşluk için son betimlemeden beri en önemli olayı yazar."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tvacc.describe import _parse_json
from tvacc.fit import fit
from tvacc.gaps import count_syllables, video_duration
from tvacc.llm import _image_part, chat

WINDOW = 20.0  # aşama 1 pencere uzunluğu (sn)
FPS = 1.0
FRAME_WIDTH = 512

EVENTS_PROMPT = """Sen bir film izleme asistanısın. Görme engelliler için sesli betimleme hazırlanacak; senin görevin yalnız GÖRÜLENİ eksiksiz kaydetmek.
Sana bir filmin ardışık, zaman damgalı kareleri ve o aralıktaki diyalog verilecek. Zaman damgalı bir olay günlüğü çıkar.
Kurallar:
- Her görünür eylemi, giriş-çıkışı, yer değişikliğini ve arka plandaki dikkat çekici şeyleri (hayvanlar, araçlar, nesnelerle etkileşim) ayrı olay olarak yaz; küçük ama anlamlı olayları atlama.
- Kişileri kalıcı kimliklerle an (K1, K2...). Yeni kişiyi ilk gördüğünde yalnız karelerde açıkça görülen özelliklerle tanımla (yaş, giysi, saç). Sakal/bıyık gibi yüz ayrıntısını yalnız yüz yakından ve net görülüyorsa yaz; bıyık ile sakalı karıştırma.
- Çekim değişince (farklı açı, farklı mekân) bir kişiyi önceki kimlikle eşleştirmeyi yalnız yüz, giysi ve mekân açıkça aynıysa yap; emin değilsen YENİ kimlik ver. Yanlış birleştirme, fazladan kimlikten daha kötüdür.
- Konuşmayı, dudak hareketini ve ekrandaki altyazıyı olay olarak YAZMA; bunlar zaten duyuluyor. Konuşurken yapılan eylemleri (yürüme, bir şey alma, giyme, çıkarma) yaz.
- Çekim yeni bir mekâna ya da yeni kişilere geçtiğinde bunu ayrı olay olarak yaz: mekânı, oradaki kişileri ve ne yaptıklarını tanıt.
- Yalnız karelerde görüleni yaz; tahmin, yorum, iç dünya yok. Görünür yüz ifadesini yalnız belirginse yaz.
- Zamanları kare damgalarından ver (sn).
Yanıtı yalnız JSON ver:
{"kisiler": {"K1": "tanım"}, "olaylar": [{"t": 12.0, "t_bitis": 15.0, "olay": "K1 ... yapıyor", "kisiler": ["K1"]}]}"""

CLASSIFY_PROMPT = """Sesli betimleme için bir olay günlüğünün olaylarını önem sınıfına ayır. Sınıflar:
1 = yeni bir kişi ya da hayvanın ilk kez görünmesi, birinin girmesi/çıkması, yer değiştirmesi (yürüyüp bir yere gitmesi);
2 = nesneyle etkileşim (alma, bırakma, giyme, çıkarma, asma, açma, kapama) ya da kişiler arası fiziksel eylem;
3 = yeni mekân ya da ortam bilgisi (iç-dış geçişi, oda, dumanlı ortam);
4 = küçük hareket: baş çevirme, bakış, göz, yüz ifadesi, konuşma, duruş;
0 = anlatmaya değmez: daha önce söylenenin tekrarı ("hâlâ duruyor"), yalnız görüntü/çekim bilgisi, karanlık ekran, altyazı.
Yanıtı yalnız JSON ver: {"siniflar": [{"i": 0, "s": 1}]}"""

WRITE_PROMPT = """Sen Türkçe sesli betimleme yazarısın. Görme engelli izleyiciler için diyalog aralarındaki boşluklara okunacak cümleleri yazarsın.
Her boşluk için önceden seçilmiş olaylar, önem sırasıyla ve olay başına hece bütçesiyle verilir.
- HER OLAY İÇİN TAM OLARAK BİR cümle yaz; cümle sayısı olay sayısına eşit olsun, sırayı koru. Olayı bölme.
- Cümle o olayın hece bütçesini aşmasın (Türkçede hece = ünlü sayısı); olayın özünü (kim, ne yapıyor) koru, ayrıntıyı at.
- Doğal Türkçe, şimdiki zaman; renk, yön, sağ/sol gibi ayrıntı yalnız ayırt etmek için gerekiyorsa. Konuşma ve altyazı alıntılama.
- Kişileri kısa tanımlarıyla an ("çocuk", "ceketli adam"); K1 gibi kimlikleri ve karakter adlarını yazma. Kişi tanımları benzerse aynı kişi say.
- Bir kişiyi ilk anışta kısaca tanıt, sonra kısalt ("adam", "çocuk").
- Olayda olmayan bilgi ekleme. Film terimi kullanma (kamera, kadraj, çekim, profil, ön plan yok).
Yanıtı yalnız JSON ver: {"betimlemeler": [{"id": 0, "cumleler": ["...", "..."]}]}"""

CARRY_MAX = 45.0  # anlatılamayan önemli olay en çok bu kadar sn sonra anlatılabilir
MIN_SENT_SYL = 7  # cümle başına en az hece bütçesi
# Boşluk başına küçük hareket (sınıf 4) sayısı. Dev: 0 yapınca yakalama 0.59->0.26 düştü (bakış da temel olay olabiliyor).
SMALL_PER_GAP = 1


def classify(log: dict, provider: str = "deepseek", model: str | None = None) -> list[int]:
    lines = "\n".join(f'{i}: [{e["t"]:.1f}] {e["olay"]}' for i, e in enumerate(log["olaylar"]))
    raw = chat(provider, [{"role": "system", "content": CLASSIFY_PROMPT}, {"role": "user", "content": lines}],
               model=model, json_mode=True, max_tokens=4096)
    cls = {int(c["i"]): int(c["s"]) for c in (_parse_json(raw) or {}).get("siniflar", []) if "i" in c and "s" in c}
    return [cls.get(i, 4) for i in range(len(log["olaylar"]))]


def select_events(events: list[dict], classes: list[int], gaps: list[dict]) -> list[list[int]]:
    """Her boşluk için anlatılacak olayların indeksleri (önem sırasıyla). Önemli olaylar (1-3) anlatılana dek devreder."""
    told, prev_end, plan = set(), 0.0, []
    for g in gaps:
        n = max(1, min(3, g["max_syl"] // 9))
        pool = [i for i, e in enumerate(events) if i not in told and classes[i] > 0 and e["t"] < g["end"]
                and (e["t"] >= prev_end or (classes[i] <= 3 and g["start"] - e["t"] <= CARRY_MAX))]
        pool.sort(key=lambda i: (classes[i], events[i]["t"]))
        important = [i for i in pool if classes[i] <= 3]
        small = [i for i in pool if classes[i] == 4]
        pick = important[:n] + small[:SMALL_PER_GAP if len(important) < n else 0]
        pick.sort(key=lambda i: (classes[i], events[i]["t"]))
        told.update(pick)
        told.update(i for i in pool if classes[i] == 4)  # anlatılmayan küçük hareketler devretmez
        plan.append(pick)
        prev_end = g["end"]
    return plan


def pack(sentences: list[str], max_syl: int) -> str:
    """Önem sırasındaki cümlelerden sığanları sırayla seçer; hiçbiri sığmazsa ilkini döndürür (fit kısaltır)."""
    sentences = [s.strip() for s in sentences if s and s.strip()]
    if sentences and count_syllables(sentences[0]) > max_syl:
        return sentences[0]  # en önemlisi sığmıyorsa onu kısaltmak (fit) daha iyi
    chosen, used = [], 0
    for s in sentences:
        n = count_syllables(s)
        if used + n <= max_syl:
            chosen.append(s)
            used += n
    if not chosen and sentences:
        return sentences[0].strip()
    return " ".join(chosen)


def _frames(video: str | Path, t0: float, t1: float, out_dir: Path) -> list[tuple[float, Path]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    res, t = [], t0 + 0.5 / FPS
    while t < t1:
        p = out_dir / f"s{t:08.2f}.jpg"
        if not p.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                            "-vf", f"scale={FRAME_WIDTH}:-2", "-q:v", "4", str(p)], check=True)
        res.append((t, p))
        t += 1.0 / FPS
    return res


def _dialogue(segments: list[dict], t0: float, t1: float) -> str:
    lines = [f'[{s["start"]:.1f}-{s["end"]:.1f}] {s.get("speaker", "?")}: {s["text"].strip()}'
             for s in segments if s["end"] > t0 and s["start"] < t1]
    return "\n".join(lines) or "(diyalog yok)"


def event_log(video: str | Path, segments: list[dict], frame_dir: Path, provider: str = "qwen",
              model: str | None = None) -> dict:
    """Aşama 1. Pencereler arası kişi kimlikleri, önceki pencerenin kişi listesi verilerek korunur."""
    dur = video_duration(video)
    people: dict[str, str] = {}
    events: list[dict] = []
    t0 = 0.0
    while t0 < dur:
        t1 = min(dur, t0 + WINDOW)
        content = [{"type": "text", "text":
                    f"Aralık: {t0:.0f}-{t1:.0f} sn.\nŞimdiye kadar görülen kişiler: "
                    f"{json.dumps(people, ensure_ascii=False) if people else 'yok'} (aynı kişiyse aynı kimliği kullan)\n"
                    f"Bu aralıktaki diyalog:\n{_dialogue(segments, t0, t1)}\nKareler:"}]
        for t, p in _frames(video, t0, t1, frame_dir):
            content += [{"type": "text", "text": f"t={t:.1f}"}, _image_part(p)]
        raw = chat(provider, [{"role": "system", "content": EVENTS_PROMPT}, {"role": "user", "content": content}],
                   model=model, max_tokens=4096)
        parsed = _parse_json(raw) or {}
        people.update(parsed.get("kisiler", {}))
        events += [e for e in parsed.get("olaylar", []) if isinstance(e, dict) and "t" in e]
        t0 = t1
    events.sort(key=lambda e: e["t"])
    return {"kisiler": people, "olaylar": events}


def write_descriptions(log: dict, segments: list[dict], gaps: list[dict], provider: str = "deepseek",
                       model: str | None = None) -> list[dict]:
    """Aşama 2: sınıflandır (LLM) -> boşluk başına olay seç (kod) -> kısa cümlelere çevir (LLM, tek çağrı)."""
    events = log["olaylar"]
    classes = classify(log, provider, model)
    plan = select_events(events, classes, gaps)
    people = "\n".join(f"{k}: {v}" for k, v in log["kisiler"].items())
    blocks = []
    for g, pick in zip(gaps, plan):
        budget = g["max_syl"] // max(1, len(pick))
        lines = "\n".join(f'  - (en çok {budget} hece) {events[i]["olay"]}' for i in pick) or "  (yok)"
        blocks.append(f'id={g["id"]}:\n{lines}')
    user = f"Kişiler:\n{people}\n\nBoşluklar ve seçilen olaylar:\n" + "\n".join(blocks)
    raw = chat(provider, [{"role": "system", "content": WRITE_PROMPT}, {"role": "user", "content": user}],
               model=model, json_mode=True, max_tokens=4096)
    by_id = {d.get("id"): d for d in (_parse_json(raw) or {}).get("betimlemeler", [])}
    out = []
    for g, pick in zip(gaps, plan):
        sents = [str(x) for x in (by_id.get(g["id"], {}).get("cumleler") or [])] if pick else []
        budget = max(MIN_SENT_SYL, g["max_syl"] // max(1, len(sents)))
        # LLM heceyi sayamıyor: bütçeyi aşan her cümleyi geri bildirimli kısaltıcıdan geçir
        sents = [s if count_syllables(s) <= budget else (fit(s, budget, provider, model)["text"] or s) for s in sents]
        desc = pack(sents, g["max_syl"])
        syl = count_syllables(desc)
        out.append({"betimleme": desc, "onemli_an": sents[0] if sents else "", "cumleler": sents,
                    "olay_zamanlari": [events[i]["t"] for i in pick], "olay_siniflari": [classes[i] for i in pick],
                    "syllables": syl, "fits": syl <= g["max_syl"], "raw": None})
    return out

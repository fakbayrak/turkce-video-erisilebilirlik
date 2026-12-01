"""İki aşamalı sesli betimleme (AutoAD-Zero tarzı).
Aşama 1: VLM klibi pencereler halinde ~1 kare/sn görür, zaman damgalı olay günlüğü çıkarır (uzunluk sınırı yok).
Aşama 2: LLM olay günlüğü + diyalog + boşluklardan, her boşluk için son betimlemeden beri en önemli olayı yazar."""
from __future__ import annotations

import json
from pathlib import Path

from tvacc.fit import fit
from tvacc.gaps import count_syllables, video_duration
from tvacc.llm import _image_part, chat, parse_json
from tvacc.media import extract_frame

WINDOW = 20.0  # aşama 1 pencere uzunluğu (sn)
FPS = 1.0
FRAME_WIDTH = 512

EVENTS_PROMPT = """Sen bir film izleme asistanısın. Görme engelliler için sesli betimleme hazırlanacak; senin görevin yalnız GÖRÜLENİ eksiksiz kaydetmek.
Sana bir filmin ardışık, zaman damgalı kareleri ve o aralıktaki diyalog verilecek. Zaman damgalı bir olay günlüğü çıkar.
Kurallar:
- Her anlamlı eylemi, giriş-çıkışı, yer değişikliğini ve arka plandaki dikkat çekici şeyleri (hayvanlar, araçlar, nesnelerle etkileşim) ayrı olay olarak yaz; küçük ama anlamlı olayları atlama.
- Olay = anlamlı bir eylem, kare tasviri değil. Aynı eylem birkaç kare sürüyorsa tek olay yaz (t - t_bitis aralığıyla); bir eylemin adımlarını tek olayda birleştir ("çöpleri toplayıp çuvala koyuyor, çuvalı omzuna alıyor"). "Ayakları görünüyor", "kadrajdan çıkıyor" gibi görüntü bilgisini olay yapma.
- Kişileri kalıcı kimliklerle an (K1, K2...). Yeni kişiyi ilk gördüğünde yalnız karelerde açıkça görülen özelliklerle tanımla (yaş, giysi, saç). Sakal/bıyık gibi yüz ayrıntısını yalnız yüz yakından ve net görülüyorsa yaz; bıyık ile sakalı karıştırma.
- Çekim değişince (farklı açı, farklı mekân) bir kişiyi önceki kimlikle eşleştirmeyi yalnız yüz, giysi ve mekân açıkça aynıysa yap; emin değilsen YENİ kimlik ver. Yanlış birleştirme, fazladan kimlikten daha kötüdür.
- Konuşmayı ve dudak hareketini olay olarak YAZMA; bunlar zaten duyuluyor. Konuşurken yapılan eylemleri (yürüme, bir şey alma, giyme, çıkarma) yaz.
- Ekranda okunabilir yazı varsa (tabela, tahta, not, mesaj, ekran ve yazı kartı, alt yazı) ayrı olay yaz: "tur": "yazi" (sahnedeki yazı) ya da "altyazi" (görüntünün altındaki konuşma alt yazısı), "yazi": metnin kendisi (yabancı dildeyse Türkçeye çevir; iki dilliyse yalnız Türkçesi), "olay": yazının nerede olduğu ("tabelada", "tahtada"). Jenerik, kanal logosu, filigran, plaka, marka ve ürün yazısını yazma.
- Çekim yeni bir mekâna ya da yeni kişilere geçtiğinde bunu ayrı olay olarak yaz: mekânı, oradaki kişileri ve ne yaptıklarını tanıt.
- Yalnız karelerde görüleni yaz; tahmin, yorum, iç dünya yok. Görünür yüz ifadesini yalnız belirginse yaz.
- Zamanları kare damgalarından ver (sn).
Yanıtı yalnız JSON ver:
{"kisiler": {"K1": "tanım"}, "olaylar": [{"t": 12.0, "t_bitis": 15.0, "olay": "K1 ... yapıyor", "kisiler": ["K1"]},
 {"t": 20.0, "t_bitis": 23.0, "tur": "yazi", "yazi": "Seni seviyorum", "olay": "tahtada"}]}"""

WRITE_PROMPT = """Sen Türkçe sesli betimleme yazarısın. Görme engelli izleyici diyaloğu duyuyor ama görüntüyü göremiyor; diyalog aralarındaki boşluklara okunacak betimlemeyi yazarsın.
Boşluklar film sırasıyla verilir. Her boşluk için, önceki boşluktan bu yana olan olaylar zaman sırasıyla ve bir hece hedefi verilir.
- Bu olaylardan izleyicinin hikâyeyi izlemesi için bilmesi gerekeni anlat: kim, nerede, ne yapıyor. Saniyelik ayrıntıyı, tekrarı ve küçük hareketleri at; aynı eylemin adımlarını tek eylem olarak anlat ("çöpleri toplayıp çuvalı omzuna alıyor").
- 1, en çok 2 kısa cümle; hece hedefini aşma (hece = ünlü sayısı). Kısaltırken anlamı taşıyan sözcüğü atma.
- Olayları zaman sırasıyla anlat; hepsi sığmıyorsa boşluğun sonuna yakın olana, yani o an ekranda olana öncelik ver.
- YAZI satırları ekrandaki yazıdır ve kodla ayrıca okunur: onları metne yazma, yazıdan söz etme; yalnız eylemleri anlat.
- Önceki boşluklarda anlattığını tekrarlama. Anlatmaya değer yeni bir şey yoksa boş metin ver.
- Bakış, baş çevirme, yüz ifadesi, dinleme, konuşma gibi küçük hareketleri yalnız hikâye için gerekliyse yaz. Mekân ve kişiler tanıtılmış bir diyalog sahnesinde boşluğu boş bırakmak çoğu zaman en iyisidir.
- Doğal Türkçe, şimdiki zaman; renk, yön, sağ/sol gibi ayrıntı yalnız ayırt etmek için gerekiyorsa. Konuşmayı alıntılama.
- Kişileri kısa tanımlarıyla an ("sakallı adam", "çocuk"); K1 gibi kimlikleri ve karakter adlarını yazma. Kişi tanımları benzerse aynı kişi say.
- Bir kişiyi ilk anışta kısaca tanıt, sonra kısalt ("adam", "çocuk").
- Olayda olmayan bilgi ekleme. Film terimi kullanma (kamera, kadraj, çekim, profil, ön plan yok).
Yanıtı yalnız JSON ver: {"betimlemeler": [{"id": 0, "metin": "..."}]}"""

CARRY_MAX = 10.0  # diyalog sırasında olan olay en çok bu kadar sn sonra anlatılabilir; daha geçi yanlış sahnenin üstüne düşer
TARGET = 0.7  # hece hedefi = kapasitenin bu oranı; boşluğu doldurmak amaç değil
MIN_TARGET = 8  # kısa boşlukta hedef bundan aşağı inmez ("Adam kapıyı açıyor" ~7 hece)


def target_syl(max_syl: int) -> int:
    return min(max_syl, max(MIN_TARGET, int(max_syl * TARGET)))


def gap_events(events: list[dict], gaps: list[dict]) -> list[list[int]]:
    """Her boşluk için anlatılabilecek olaylar (zaman sırasıyla): önceki boşluğun sonundan
    (en çok CARRY_MAX sn geriye) bu boşluğun sonuna kadar başlayanlar."""
    plan, prev_end = [], 0.0
    for g in gaps:
        lo = max(prev_end, g["start"] - CARRY_MAX)
        plan.append(sorted((i for i, e in enumerate(events) if lo <= e["t"] < g["end"]), key=lambda i: events[i]["t"]))
        prev_end = g["end"]
    return plan


SUB_SLACK = 1.5  # alt yazı konuşmadan biraz önce/sonra da ekranda; kareler de yarım sn kaydırılmış


def drop_heard_subtitles(events: list[dict], segments: list[dict]) -> list[dict]:
    """Alt yazı olayını, aralığında konuşma duyuluyorsa at: duyulan diyaloğun çevirisini okumak tekrar olur."""
    def heard(e):
        t0, t1 = e["t"], e.get("t_bitis", e["t"])
        return any(s["end"] > t0 - SUB_SLACK and s["start"] < t1 + SUB_SLACK for s in segments)
    return [e for e in events if not (e.get("tur") == "altyazi" and heard(e))]


def _tr_lower(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _tr_cap(s: str) -> str:
    return {"i": "İ", "ı": "I"}.get(s[:1], s[:1].upper()) + s[1:]


def with_text(desc: str, picked: list[dict], max_syl: int, seen: set) -> str:
    """Ekran yazısını kod okur (LLM yazıyı "okul adı yazıyor" diye geçiyor ya da atlıyor); aynı yazı bir kez okunur.
    Sığmazsa betimleme atılır, yazı kalır."""
    parts = []
    for e in picked:
        text = str(e.get("yazi") or "").strip().rstrip(".!?")
        if e.get("tur") not in ("yazi", "altyazi") or not text or _tr_lower(text) in seen:
            continue
        seen.add(_tr_lower(text))
        if text.isupper():  # BÜYÜK HARFLİ tabela: TTS harf harf okumasın
            text = " ".join(_tr_cap(_tr_lower(w)) for w in text.split())
        where = "Yazı" if e["tur"] == "altyazi" else _tr_cap(str(e.get("olay") or "ekranda").strip().rstrip(":"))
        parts.append(f"{where}: {text}.")
    if not parts:
        return desc
    head = " ".join(parts)
    both = f"{head} {desc}".strip()
    return both if count_syllables(both) <= max_syl else head


def _line(e: dict) -> str:
    if e.get("tur") in ("yazi", "altyazi") and e.get("yazi"):
        return f'YAZI ({e.get("olay", "ekranda")}): "{e["yazi"]}"'
    return e["olay"]


def _frames(video: str | Path, t0: float, t1: float, out_dir: Path) -> list[tuple[float, Path]]:
    res, t = [], t0 + 0.5 / FPS
    while t < t1:
        res.append((t, extract_frame(video, t, out_dir / f"s{t:08.2f}.jpg", FRAME_WIDTH, quality=4)))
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
        msgs = [{"role": "system", "content": EVENTS_PROMPT}, {"role": "user", "content": content}]
        # Düşünen modellerde düşünme token'ları da sınıra sayılır; düşük sınır JSON'u yarıda keser
        parsed = None
        for _ in range(2):
            parsed = parse_json(chat(provider, msgs, model=model, max_tokens=16384))
            if parsed is not None:
                break
        if parsed is None:
            print(f"UYARI: {t0:.0f}-{t1:.0f} sn penceresinde olay günlüğü okunamadı; bu aralık betimlenmeyecek")
        parsed = parsed or {}
        people.update(parsed.get("kisiler", {}))
        events += [e for e in parsed.get("olaylar", []) if isinstance(e, dict) and "t" in e and ("olay" in e or "yazi" in e)]
        t0 = t1
    events.sort(key=lambda e: e["t"])
    return {"kisiler": people, "olaylar": drop_heard_subtitles(events, segments)}


def write_descriptions(log: dict, segments: list[dict], gaps: list[dict], provider: str = "deepseek",
                       model: str | None = None) -> list[dict]:
    """Aşama 2: boşluk başına zaman pencereli olaylar (kod) -> boşluk başına 1-2 cümlelik özet (LLM, tek çağrı)."""
    events = log["olaylar"]
    plan = gap_events(events, gaps)
    people = "\n".join(f"{k}: {v}" for k, v in log["kisiler"].items())
    blocks = []
    for g, pick in zip(gaps, plan):
        lines = "\n".join(f'  - [{events[i]["t"]:.1f}] {_line(events[i])}' for i in pick) or "  (yeni olay yok)"
        blocks.append(f'id={g["id"]} ({g["start"]:.1f}-{g["end"]:.1f} sn, hedef en çok {target_syl(g["max_syl"])} hece):\n{lines}')
    user = f"Kişiler:\n{people}\n\nBoşluklar ve olaylar:\n" + "\n".join(blocks)
    raw = chat(provider, [{"role": "system", "content": WRITE_PROMPT}, {"role": "user", "content": user}],
               model=model, json_mode=True, max_tokens=16384)  # düşünen modellerde düşünme de sınıra sayılır
    parsed = parse_json(raw)
    if parsed is None:
        print(f"UYARI: {provider} yazarının yanıtı okunamadı; tüm boşluklar boş kalacak")
    by_id = {d.get("id"): d for d in (parsed or {}).get("betimlemeler", [])}
    out, seen = [], set()
    for g, pick in zip(gaps, plan):
        desc = str(by_id.get(g["id"], {}).get("metin") or "").strip() if pick else ""
        # LLM heceyi sayamıyor: hedefi aşanı geri bildirimli kısaltıcıdan geçir (gereksiz ayrıntıyı kod keser)
        limit = target_syl(g["max_syl"])
        if count_syllables(desc) > limit:
            desc = fit(desc, limit, provider, model)["text"] or desc
        desc = with_text(desc, [events[i] for i in pick], g["max_syl"], seen)
        syl = count_syllables(desc)
        out.append({"betimleme": desc, "onemli_an": desc, "cumleler": [desc] if desc else [],
                    "olay_zamanlari": [events[i]["t"] for i in pick],
                    "syllables": syl, "fits": syl <= g["max_syl"], "raw": None})
    return out

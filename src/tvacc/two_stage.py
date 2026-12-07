"""İki aşamalı sesli betimleme (AutoAD-Zero tarzı).
Aşama 1: VLM klibi pencereler halinde ~1 kare/sn görür, zaman damgalı olay günlüğü çıkarır (uzunluk sınırı yok).
Aşama 2: LLM olay günlüğü + diyalog + boşluklardan, her boşluk için son betimlemeden beri en önemli olayı yazar."""
from __future__ import annotations

import json
import re
from pathlib import Path

from tvacc.fit import fit
from tvacc.gaps import ENGINE_SYL_PER_SEC, MAX_TTS_RATE, PAD, SYL_PER_SEC, capacity, count_syllables, video_duration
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

WRITE_PROMPT = """Sen Türkçe sesli betimleme yazarısın. Görme engelli izleyici diyaloğu duyuyor ama görüntüyü göremiyor; diyalog aralarındaki boşluğa okunacak betimlemeyi yazarsın.
Her çağrıda tek boşluk verilir: kişiler, yakın diyalog, bu boşluğa kadar okunan betimlemeler, boşluğun olayları ve hece hedefi.
- Hikâyeyi izlemek için bilinmesi gerekeni anlat: kim, nerede, ne yapıyor. Hikâyeyi değiştiren eylemi (suç, şiddet, polis, bir şeyi alıp verme, mekân değişimi) küçük hareketlere tercih et; saniyelik ayrıntıyı ve yüz ifadesi/bakış gibi küçük hareketleri yalnız gerekiyorsa yaz.
- 1, en çok 2 kısa cümle; hece hedefini aşma (hece = ünlü sayısı). Hepsi sığmıyorsa boşluğun sonuna yakın olana öncelik ver.
- Olay günlüğünde ayrı kimlikli kişileri birleştirme; kimden kime olduğunu koru (alıcıyı da yaz). "ikisi", "o" gibi muallak gönderim kullanma; kişiyi tanımıyla an.
- Metinde K1, K2 gibi kimlik kodu ASLA geçmesin: Kişiler listesindeki tanımı kullan ("kırmızı eldivenli adam", "polis").
- Köşeli parantezdeki zaman olayın anıdır; olay boşluktan önceyse (az önce) diye anlatabilirsin.
- [KRİTİK] işaretli olay varsa önce onu anlat, ayırt edici ayrıntısıyla (kelepçe, bıçak, yükseklik, kim kime); hece yetmezse diğerlerini at.
- Her cümlenin öznesi açık olsun: "Biri", öznesiz "Bıçaklayıp kaçıyor" yok; kişiyi görünüşüyle ya da ilişkisiyle an ("siyah ceketli adam", "babası"). Günlükte olmayan bilgi ekleme.
- Daha önce okunan betimlemelerde anlatılan olayı tekrarlama; yeni bir şey yoksa metni boş ver. Olayda olmayan bilgi ekleme, anlamsız cümle kurma.
- İlişkiyi diyalogdaki hitaptan çıkar ("Baba!" diyen çocuk -> "babası", "oğlu"); kişiyi ilk anışta kısaca tanıt, sonra kısalt. Karakter adı yazma.
- YAZI satırları (Y1, Y2...) kodla okunur, metne yazma. Yalnız hikâyeyi taşıyanları (okul/yer adı, anlamlı söz, mesaj) "oku" listesine ekle; plaka, reklam, marka, etiket, çöp kutusu yazısı gibi katkısızları ekleme.
- Hece hedefi yetiyorsa tam, bilgilendirici cümle kur (kim, ne yapıyor, kime/neyle); "Adam çömeliyor" gibi eksik, telgraf cümle yazma.
- "İpucu" satırları diyalogdaki hitaplardır; sahnedeki kişiyle eşleştirebiliyorsan o kişiyi ilişkisiyle an (babası, oğlu, annesi).
- Doğal Türkçe, şimdiki zaman; konuşmayı alıntılama; film terimi (kamera, kadraj, çekim) kullanma.
Yanıtı yalnız JSON ver: {"metin": "...", "t": betimlemede ilk anlattığın olayın köşeli parantezdeki zamanı, "oku": [1]}"""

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


def is_critical(e: dict) -> bool:
    return e.get("onem") == "kritik"


def gap_limit(max_syl: int, picked: list[dict]) -> int:
    """Hece hedefi: kritik olay varsa tam kapasite (ayırt edici ayrıntı sığsın), yoksa TARGET oranı."""
    return max_syl if any(is_critical(e) for e in picked) else target_syl(max_syl)


def _line(e: dict, n: int = 0) -> str:
    if is_critical(e):
        return "[KRİTİK] " + _line({k: v for k, v in e.items() if k != "onem"}, n)
    if e.get("tur") in ("yazi", "altyazi") and e.get("yazi"):
        return f'YAZI{f" Y{n}" if n else ""} ({e.get("olay", "ekranda")}): "{e["yazi"]}"'
    return e["olay"]


ADDRESS = re.compile(r"\b(baba|babacığım|anne|annecim|abi|abla|oğlum|kızım|evladım|hocam|komiserim|amca|dede|nine|anneanne|babaanne)\b", re.I)


def address_hints(segments: list[dict], t0: float, t1: float) -> str:
    """Diyalogdaki hitaplar (baba, oğlum...) kişi ilişkisi için ipucu olarak."""
    return NL.join(f'{s["start"]:.1f} sn: biri "{m.group(1)}" diye sesleniyor/söz ediyor'
                   for s in segments if s["end"] > t0 and s["start"] < t1 for m in [ADDRESS.search(s["text"])] if m)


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


NL = chr(10)  # f-string ifadesinde ters eğik çizgi kullanmamak için
WRITER_MODEL = "google/gemini-3.1-pro-preview"  # varsayılan yazar (vertex)


def stage1_tag(stage1: str, vlm: str, vlm_model: str | None = None, dense: bool = True) -> str:
    """Çıktı dosya etiketi: video ve kare günlüğü ayrı dosyalara yazılır."""
    from tvacc.llm import default_model
    if stage1 == "video":
        from tvacc.video_events import MODEL
        return ("2v5-" if dense else "2v-") + re.sub(r"[^A-Za-z0-9.-]", "_", MODEL)
    return "2a-" + re.sub(r"[^A-Za-z0-9.-]", "_", vlm_model or default_model(vlm, vision=True))


MIN_SYL = 6  # kapasite bundan darsa betimleme yazılmaz (anlamlı cümle sığmaz)


def capacity_rate(engine: str) -> float:
    return ENGINE_SYL_PER_SEC.get(engine, SYL_PER_SEC) * MAX_TTS_RATE  # capacity(fast=True) ile aynı


def read_time(syl: int, engine: str = "eleven") -> float:
    """Betimlemenin tahmini okuma süresi (sn): capacity()'nin tersi (aynı hız ve pay)."""
    return syl / capacity_rate(engine) + PAD


LEAD_EVENT = 0.5  # betimleme anlattığı ana olaydan en çok bu kadar sn önce başlar
MIN_BUDGET = 8  # bütçe bundan azsa başlangıç 1 sn daha öne alınır; hâlâ azsa olay sonraki boşluğa devredilir
EXTRA_EARLY = 1.0


def key_event(events: list[dict], pick: list[int]) -> dict:
    """Betimlemenin başlayacağı olay: boşlukta ilk kritik olay, yoksa ilk olay."""
    return next((events[i] for i in pick if is_critical(events[i])), events[pick[0]])


def plan_start(g: dict, t_event: float, engine: str = "eleven") -> tuple[float, int]:
    """Hedef başlangıç s = max(boşluk başı, olay - LEAD_EVENT) ve o başlangıca göre hece bütçesi. Bütçe MIN_BUDGET'tan
    azsa s en çok EXTRA_EARLY sn öne alınır (boşluk başından önce değil)."""
    s = max(g["start"], t_event - LEAD_EVENT)
    budget = capacity(g["end"] - s, engine)
    if budget < MIN_BUDGET:
        s = max(g["start"], s - EXTRA_EARLY)
        budget = capacity(g["end"] - s, engine)
    return s, budget


def final_start(g: dict, s: float, syl: int, engine: str = "eleven") -> float:
    """Güvenlik: yazılan metin s'den okununca boşluğu aşıyorsa başlangıcı öne al (boşluk başından önce değil)."""
    return max(g["start"], min(s, g["end"] - read_time(syl, engine)))


def earliness_summary(descs: list[dict]) -> str:
    v = [d["erkenlik"] for d in descs if d.get("erkenlik") is not None and d["betimleme"]]
    if not v:
        return "erkenlik: veri yok"
    return f"erkenlik (olay - başlangıç, + = erken): ort {sum(v) / len(v):.2f} sn, en kötü {max(v):.2f} sn, >1,5 sn: {sum(x > 1.5 for x in v)}/{len(v)}"


def write_descriptions(log: dict, segments: list[dict], gaps: list[dict], provider: str = "deepseek",
                       model: str | None = None, engine: str = "eleven", fit_provider: str | None = None, use_cache: bool = True) -> list[dict]:
    """Aşama 2: boşluk başına zaman pencereli olaylar (kod) -> boşluk başına 1-2 cümlelik özet (LLM, boşluk başına
    bir çağrı; önceki betimlemeler bağlam olarak verilir). Başlangıç ana olaya göre seçilir (plan_start); bütçe
    dar kalırsa olaylar sonraki boşluğa devredilir."""
    events = log["olaylar"]
    plan = gap_events(events, gaps)
    people = NL.join(f"{k}: {v}" for k, v in log["kisiler"].items())
    out, seen, said, deferred = [], set(), [], []
    for gi, (g, pick) in enumerate(zip(gaps, plan)):
        pick = sorted(set(pick) | set(deferred), key=lambda i: events[i]["t"])
        deferred = []
        desc, parsed, ytxt, s0, key_t = "", {}, [], g["start"], None
        max_syl = capacity(g["duration"], engine)
        if pick:
            key = key_event(events, pick)
            key_t = key["t"]
            s0, max_syl = plan_start(g, key_t, engine)
        if pick and max_syl < MIN_BUDGET and gi + 1 < len(gaps):
            nxt = gaps[gi + 1]  # telgraf yazma: olayları sonraki boşluğa devret (<=CARRY_MAX sn geride kalanlar)
            deferred = [i for i in pick if events[i]["t"] >= nxt["start"] - CARRY_MAX and not events[i].get("yazi")]
            pick_text = [i for i in pick if i not in deferred]
        else:
            pick_text = pick
        if pick_text and max_syl >= MIN_SYL:
            ytxt = [i for i in pick if events[i].get("tur") in ("yazi", "altyazi") and events[i].get("yazi")]
            lines = NL.join(f'  - [{events[i]["t"]:.1f}] {_line(events[i], ytxt.index(i) + 1 if i in ytxt else 0)}' for i in pick_text)
            hint = address_hints(segments, g["start"] - 20, g["end"] + 10)
            hist = NL.join(said[-6:]) or "(yok)"
            near = _dialogue(segments, g["start"] - 20, g["end"] + 10)
            lim = gap_limit(max_syl, [events[i] for i in pick_text])
            user = (f"Kişiler:{NL}{people}{NL}{NL}Yakın diyalog:{NL}{near}{NL}{NL}İpucu:{NL}{hint or '(yok)'}{NL}{NL}Şimdiye kadar okunan betimlemeler:{NL}{hist}"
                    f"{NL}{NL}Boşluk ({g['start']:.1f}-{g['end']:.1f} sn); betimleme [{key_t:.1f}] olayıyla başlasın ve bu an okunacak, "
                    f"hedef en çok {lim} hece. Olaylar:{NL}{lines}")
            raw = chat(provider, [{"role": "system", "content": WRITE_PROMPT}, {"role": "user", "content": user}],
                       model=model, json_mode=True, max_tokens=16384, use_cache=use_cache)  # düşünen modellerde düşünme de sınıra sayılır
            parsed = parse_json(raw)
            if parsed is None:
                print(f"UYARI: {provider} yazarının yanıtı #{g['id']} için okunamadı; boşluk boş kalacak")
            parsed = parsed or {}
            desc = str(parsed.get("metin") or "").strip()
        # LLM heceyi sayamıyor: hedefi aşanı geri bildirimli kısaltıcıdan geçir (gereksiz ayrıntıyı kod keser)
        limit = gap_limit(max_syl, [events[i] for i in pick_text])
        if count_syllables(desc) > limit:
            desc = fit(desc, limit, fit_provider or provider, None if fit_provider else model)["text"] or desc
        # yalnız yazarın "oku" dediği yazılar okunur
        oku = {int(x) for x in re.findall(r"\d+", str(parsed.get("oku")))}
        keep = [events[i] for i in pick if i not in ytxt or ytxt.index(i) + 1 in oku]
        desc = with_text(desc, keep, max_syl, seen)
        if desc:
            said.append(f"[{g['start']:.0f} sn] {desc}")
        syl = count_syllables(desc)
        t0 = final_start(g, s0, syl, engine) if pick else g["start"]
        max_syl = capacity(g["end"] - t0 + 0.01, engine)  # +0.01: kayan nokta int() kesmesi syl-1 vermesin
        out.append({"betimleme": desc, "onemli_an": desc, "cumleler": [desc] if desc else [],
                    "olay_zamanlari": [events[i]["t"] for i in pick],
                    "erkenlik": round(key_t - t0, 2) if desc and key_t is not None else None,
                    "devredilen": len(deferred),
                    "start": round(t0, 2), "duration": round(g["end"] - t0, 2), "max_syl": max_syl,
                    "syllables": syl, "fits": syl <= max_syl, "raw": None})
    return out

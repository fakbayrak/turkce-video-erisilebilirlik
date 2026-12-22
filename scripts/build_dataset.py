"""Veri seti paketi (#52): dataset/tvacc-tr-ad-v1/ üretir (video/ses/fotoğraf yok, yalnız zaman damgalı etiketler).

Kaynaklar yalnız okunur: data/annotations/*, data/cast/*/cast.json, data/interim/<klip>.wav (yalnız süre için).
Kullanım: .venv\\Scripts\\python.exe scripts/build_dataset.py
"""
from __future__ import annotations

import json
import math
import sys
import wave
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tvacc.gold_io import load_cast_entries, load_s3_references, parse_clip, youtube_url  # noqa: E402

ANN = ROOT / "data" / "annotations"
OUT = ROOT / "dataset" / "tvacc-tr-ad-v1"
P2_PATH = ANN / "s3_referans_puanlayici2.xlsx"
REPO = "https://github.com/fakbayrak/turkce-video-erisilebilirlik"
SOURCES = ("human", "silver_vlm")
SILVER_MODEL = "gemini-3.1-pro-preview"
CAST_KEYS = ("ad", "oyuncu", "hitaplar", "gorunum", "kaynak")  # fotolar/foto_yok bilerek atılır


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def clip_duration(clip: str, last_end: float) -> float:
    """Klip süresi: data/interim/<klip>.wav varsa onun süresi, yoksa son etiket bitişinin üst tamsayısı."""
    wav = ROOT / "data" / "interim" / f"{clip}.wav"
    if wav.exists():
        with wave.open(str(wav)) as w:
            return round(w.getnframes() / w.getframerate(), 3)
    return float(math.ceil(last_end))  # shortcut: wav yoksa süre tahmini, klip videosu elde edilince ffprobe ile doğrula


def _t(offset: int, start: float, end: float) -> dict:
    return {"start": start, "end": end, "yt_start": round(offset + start, 3), "yt_end": round(offset + end, 3)}


def build_clip(clip: str, split: str, p2: dict) -> tuple[dict, dict]:
    show, video_id, offset = parse_clip(clip)
    cast_path = ROOT / "data" / "cast" / show / "cast.json"
    cast = _load(cast_path)
    if cast["youtube_id"] != video_id:
        raise ValueError(f"{clip}: cast.json youtube_id uyuşmuyor")
    # Ofset varsayımı: klip adındaki sayı = YouTube başlangıç sn; gold_io ofset hesabıyla (film saati = ofset + klip sn) çapraz kontrol.
    if f"&t={max(0, offset - 3)}s" not in youtube_url(video_id, offset + 0.0):
        raise ValueError(f"{clip}: ofset doğrulanamadı")

    tr = _load(ANN / f"{clip}.transcript_gold.json")
    ra = _load(ANN / f"{clip}.ref_ad.json")
    ch = _load(ANN / f"{clip}.characters.json")
    sounds = _load(ANN / f"{clip}.sounds_gold.json")
    spk = {s["segment_id"]: s for s in ch["konusmacilar"]}
    gch = {g["gap_id"]: g for g in ch["bosluklar"]}

    transcript = []
    for s in tr["segments"]:
        c = spk[s["segment_id"]]
        transcript.append({
            "segment_id": s["segment_id"], **_t(offset, s["start"], s["end"]),
            "whisper_text": s["whisper_text"], "gold_text": s["gold_text"], "hallucination": s["halusinasyon"],
            "speaker": c["konusmaci"], "addressee": c["muhatap"], "visible": c["gorunuyor"],
            "note": s["not"], "source": s.get("source", "human"), "speaker_source": c.get("source", "human"),
        })
    ad_refs = []
    for g in ra["gaps"]:
        c = gch[g["gap_id"]]
        rec = {
            "gap_id": g["gap_id"], **_t(offset, g["start"], g["end"]), "duration": g["duration"],
            "max_syllables": g["max_syl"], "text": g["text"], "is_empty": g["is_empty"], "syllables": g["syllables"],
            "visible_characters": c["gorunen_karakterler"], "focus_characters": c["odak_karakterler"],
            "note": g["not"], "source": g.get("source", "human"), "characters_source": c.get("source", "human"),
        }
        p = p2.get((clip, g["gap_id"]))
        if p:  # ikinci insan referansı (P2) yalnız alt kümede var; puanlayıcı adı/not alınmaz
            rec["second_reference"] = {"text": p["text"], "source": "human"}
        ad_refs.append(rec)
    sound_events = [{
        **_t(offset, e["start"], e["end"]), "label": e["label"], "overlaps_speech": e["konusma_ile_cakisiyor"],
        "importance": e["onem"], "note": e["not"], "source": e.get("source", "human"),
    } for e in sounds]

    last_end = max([x["end"] for x in transcript + ad_refs + sound_events])
    doc = {
        "clip_id": clip, "youtube_id": video_id, "youtube_url": f"https://www.youtube.com/watch?v={video_id}",
        "start_s": offset, "duration_s": clip_duration(clip, last_end),
        "production": {"id": show, "title": cast["baslik"], "year": cast["yil"]},
        "split": split, "guideline_version": tr["kilavuz_surumu"],
        "time_note": "start/end = klip içi saniye; yt_start/yt_end = YouTube video saati (start_s + klip içi).",
        "transcript": transcript, "ad_refs": ad_refs,
        "characters": {"cast": [{k: e.get(k) for k in CAST_KEYS} for e in load_cast_entries(show)],
                       "out_of_cast_notes": ch["kadro_disi_notlari"]},
        "sound_events": sound_events,
    }
    return doc, {"offset": offset}


def make_stats(docs: list[dict]) -> dict:
    def layer(items, key="source"):
        c = Counter(i[key] for i in items)
        return {s: c.get(s, 0) for s in SOURCES}

    def summarize(ds: list[dict]) -> dict:
        tr = [x for d in ds for x in d["transcript"]]
        ad = [x for d in ds for x in d["ad_refs"]]
        snd = [x for d in ds for x in d["sound_events"]]
        return {
            "clips": len(ds), "duration_s": round(sum(d["duration_s"] for d in ds), 1),
            "segments": len(tr), "hallucination_segments": sum(x["hallucination"] for x in tr),
            "gaps": len(ad), "empty_gaps": sum(x["is_empty"] for x in ad), "second_reference_gaps": sum("second_reference" in x for x in ad),
            "sound_events": len(snd),
            "source": {"transcript_text": layer(tr), "speaker": layer(tr, "speaker_source"), "ad_text": layer(ad),
                       "ad_characters": layer(ad, "characters_source"), "sound_events": layer(snd)},
        }

    out = {"total": summarize(docs), "by_split": {}, "by_clip": {d["clip_id"]: summarize([d]) for d in docs}}
    for sp in sorted({d["split"] for d in docs}):
        out["by_split"][sp] = summarize([d for d in docs if d["split"] == sp])
    return out


def _rec(extra_required: list[str], props: dict) -> dict:
    return {"type": "object", "required": extra_required, "properties": props, "additionalProperties": False}


def make_schema() -> dict:
    num, nul_str = {"type": "number", "minimum": 0}, {"type": ["string", "null"]}
    src = {"enum": list(SOURCES)}
    times = {"start": num, "end": num, "yt_start": num, "yt_end": num}
    strs = {"type": "array", "items": {"type": "string"}}

    def rec(props):
        return _rec(list(props), props)

    cast = rec({"ad": {"type": "string"}, "oyuncu": nul_str, "hitaplar": strs, "gorunum": nul_str, "kaynak": strs})
    props = {
        "clip_id": {"type": "string"}, "youtube_id": {"type": "string"}, "youtube_url": {"type": "string"},
        "start_s": {"type": "integer", "minimum": 0}, "duration_s": num,
        "production": rec({"id": {"type": "string"}, "title": {"type": "string"}, "year": {"type": "integer"}}),
        "split": {"enum": ["dev", "test", "reserve"]}, "guideline_version": {"type": "string"}, "time_note": {"type": "string"},
        "transcript": {"type": "array", "items": rec({
            "segment_id": {"type": "integer"}, **times, "whisper_text": {"type": "string"}, "gold_text": {"type": "string"},
            "hallucination": {"type": "boolean"}, "speaker": {"type": "string"}, "addressee": nul_str,
            "visible": {"enum": ["evet", "hayir", "kismi"]}, "note": nul_str, "source": src, "speaker_source": src})},
        "ad_refs": {"type": "array", "items": _rec(
            ["gap_id", "start", "end", "yt_start", "yt_end", "duration", "max_syllables", "text", "is_empty", "syllables",
             "visible_characters", "focus_characters", "note", "source", "characters_source"],
            {"gap_id": {"type": "integer"}, **times, "duration": num, "max_syllables": {"type": "integer"},
             "text": {"type": "string"}, "is_empty": {"type": "boolean"}, "syllables": {"type": "integer"},
             "visible_characters": strs, "focus_characters": strs, "note": nul_str, "source": src, "characters_source": src,
             "second_reference": rec({"text": {"type": "string"}, "source": src})})},
        "characters": rec({"cast": {"type": "array", "items": cast}, "out_of_cast_notes": {"type": "object"}}),
        "sound_events": {"type": "array", "items": rec({
            **times, "label": {"type": "string"}, "overlaps_speech": {"type": "boolean"},
            "importance": {"enum": ["yuksek", "orta", "dusuk"]}, "note": nul_str, "source": src})},
    }
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "tvacc-tr-ad-v1 klip kaydı",
            **_rec(list(props), props)}


def readme(docs: list[dict], st: dict) -> str:
    t, s = st["total"], st["total"]["source"]
    rows = "\n".join(
        f"| `{d['clip_id']}` | {d['split']} | {d['production']['title']} | {d['duration_s']:g} | "
        f"{st['by_clip'][d['clip_id']]['segments']} | {st['by_clip'][d['clip_id']]['gaps']} | {st['by_clip'][d['clip_id']]['sound_events']} |"
        for d in docs)
    def dist(k):
        return f"{s[k]['human']} insan / {s[k]['silver_vlm']} gümüş"
    cmds = "\n".join(
        f'yt-dlp -f "bv*[height<=720]+ba/b" --merge-output-format mp4 --download-sections "*{d["start_s"]}-{d["start_s"] + math.ceil(d["duration_s"])}" '
        f'--force-keyframes-at-cuts -o "data/raw/{d["clip_id"]}.mp4" "{d["youtube_url"]}"' for d in docs)
    return f"""# tvacc-tr-ad-v1: Türkçe film/dizi kliplerinde zaman damgalı betimleme, altyazı ve ses olayı etiketleri

**English summary.** Annotation-only dataset (no video, audio or photos) for Turkish audio description (AD) and subtitling research. It covers {t['clips']} clips from Turkish films/TV series, each given as a YouTube video ID plus start offset, with timestamped speech transcripts and speaker labels, reference audio descriptions for dialogue gaps, character annotations and sound events. Every record carries a `source` field: `human` (annotated by the author) or `silver_vlm` (pre-filled by Gemini 3.1 Pro, not fully human-verified; evaluating a Gemini-based system against these labels is circular). Labels are released under CC BY-NC 4.0; the videos belong to their rights holders and are not included. Download the clips yourself with the `yt-dlp` commands below.

## Kapsam

Proje: Türk film/dizi kliplerinden Türkçe sesli betimleme ve altyazı üretimi (DDİ dersi projesi, Faruk Akbayrak). Kod ve deneyler: {REPO}

| Sayı | Değer |
|---|---|
| Klip | {t['clips']} (dev {st['by_split']['dev']['clips']}, test {st['by_split']['test']['clips']}) |
| Toplam süre | {t['duration_s']:g} sn |
| Transkript segmenti | {t['segments']} ({t['hallucination_segments']} Whisper halüsinasyonu) |
| Betimleme boşluğu | {t['gaps']} ({t['empty_gaps']} tanesi `(boş)`, yani betimlenecek bir şey yok) |
| Ses olayı | {t['sound_events']} |
| İkinci insan referansı (P2) olan boşluk | {t['second_reference_gaps']} |

İnsan / gümüş dağılımı (kayıt sayısı): transkript metni {dist('transcript_text')}; konuşmacı {dist('speaker')}; betimleme metni {dist('ad_text')}; boşluk karakterleri {dist('ad_characters')}; ses olayları {dist('sound_events')}. Klip başına ayrıntı `stats.json` içindedir.

| Klip | Küme | Yapım | Süre (sn) | Segment | Boşluk | Ses olayı |
|---|---|---|---|---|---|---|
{rows}

`dev` kliplerinde ayar yapılır, `test` klipleri yalnız ölçüm içindir.

## Dosyalar

- `clips/<klip>.json`: klip başına tek kayıt (`schema.json` ile doğrulanır). Alanlar: `clip_id`, `youtube_id`, `start_s` (YouTube'daki başlangıç saniyesi), `duration_s`, `production`, `split`, ardından `transcript`, `ad_refs`, `characters`, `sound_events`.
- Zamanlar iki biçimdedir: `start`/`end` klip içi saniye, `yt_start`/`yt_end` YouTube saati (`start_s` + klip içi). Klip adındaki son sayı başlangıç saniyesidir (`<yapım>_<YouTubeID>_<başlangıç sn>`); bu, her klip için betikte `tvacc.gold_io` ofset hesabıyla çapraz kontrol edilir.
- `cast/<yapım>.json`: karakter listesi (ad, oyuncu, hitaplar, görünüm, kaynak bağlantıları). Kadro fotoğrafları telif nedeniyle yoktur.
- `schema.json`, `stats.json`, bu README.
- Üretim: `scripts/build_dataset.py` (depodaki kaynak etiketlerden yeniden üretir).

## Videoları indirme

Videolar pakette yoktur. Her klip, YouTube videosunun bir kesitidir; ana depodaki indirme komutuyla aynı biçimde (`yt-dlp`; depo ortamında `.venv\\Scripts\\yt-dlp.exe`):

```
{cmds}
```

`*başlangıç-bitiş` saniye cinsindendir. Yeniden kodlama ve sürüm farkları saniye düzeyinde kayma yaratabilir; videolar kaldırılmış veya sürümü değişmiş olabilir.

## Etiket kılavuzu

Etiket tanımları, karakter kodları (`KadroDisi_N`, `DisSes`, `Kalabalik`, `Belirsiz`), `(boş)` kuralı ve ses olayı listesi: {REPO}/blob/master/docs/etiketleme_kilavuzu.md (sürüm v1.0).

## Gümüş etiketler ve öz-referans uyarısı

`source: "silver_vlm"` kayıtları insan etiketleyici yerine **Gemini 3.1 Pro** (`{SILVER_MODEL}`) ile ön-doldurulmuştur; kılavuza göre üretilmiş, ancak tamamen insan doğrulamasından geçmemiştir. Proje hattında da Gemini kullanıldığı için, gümüş etiketlere karşı Gemini tabanlı bir sistemi değerlendirmek **öz-referans** (döngüsel) ölçüm yapar ve başarımı olduğundan iyi gösterebilir. Karşılaştırmalı sonuçlar için `source == "human"` alt kümesini kullanın veya iki sonucu ayrı raporlayın. `second_reference` alanı, bağımsız ikinci insan etiketleyicinin referansıdır (yalnız bir alt kümede).

## Lisans

- Etiketler (bu paketteki JSON dosyaları): **CC BY-NC 4.0** (https://creativecommons.org/licenses/by-nc/4.0/).
- Videolar, ses ve görüntüler hak sahiplerine aittir ve pakette **yoktur**. Karakter/oyuncu adları ve kaynak bağlantıları yalnız kimliklendirme amaçlıdır.

## Atıf

Akbayrak, F. (2026). *tvacc-tr-ad-v1: Türkçe film/dizi kliplerinde zaman damgalı sesli betimleme, altyazı ve ses olayı etiketleri.* DDİ dersi projesi. {REPO}
"""


def main() -> None:
    splits = _load(ANN / "splits.json")
    p2 = load_s3_references([P2_PATH])
    (OUT / "clips").mkdir(parents=True, exist_ok=True)
    (OUT / "cast").mkdir(exist_ok=True)
    docs = []
    for split in ("dev", "test"):
        for clip in splits[split]:
            doc, _ = build_clip(clip, split, p2)
            docs.append(doc)
            (OUT / "clips" / f"{clip}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for d in docs:
        pid = d["production"]["id"]
        (OUT / "cast" / f"{pid}.json").write_text(
            json.dumps({"production": d["production"], "characters": d["characters"]["cast"]}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
    st = make_stats(docs)
    unused = set(p2) - {(d["clip_id"], g["gap_id"]) for d in docs for g in d["ad_refs"]}
    if unused:
        raise ValueError(f"P2 kayıtları eşleşmedi: {sorted(unused)}")
    (OUT / "schema.json").write_text(json.dumps(make_schema(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "stats.json").write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(readme(docs, st), encoding="utf-8")
    print(json.dumps(st["total"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

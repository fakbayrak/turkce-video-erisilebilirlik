"""Kalan boş altın etiket hücrelerini Vertex AI Gemini (video + ses + kadro fotoğrafları) ile doldurur.

Kurallar:
- İnsan tarafından doldurulmuş hiçbir hücreye dokunulmaz (source: "human").
- VLM ile doldurulan her hücre E3F2FD açık mavi dolguyla işaretlenir (source: "silver_vlm").
- openpyxl yalnızca Excel yazma aşamasında (lazy import) yüklenir.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import mimetypes
import re
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import requests

from tvacc.audio_events import MAX_GAP_S, MIN_EVENT_S, WHITELIST
from tvacc.gaps import capacity, count_syllables, video_duration
from tvacc.gold_io import (
    DEFAULT_CAST_ROOT,
    DEFAULT_INTERIM_DIR,
    DEFAULT_SILVER_MODEL,
    EMPTY_MARK,
    KADRO_DISI_RE,
    SHEET_AD,
    SHEET_GUIDE,
    SHEET_SOUNDS,
    SHEET_TRANSCRIPT,
    SILVER_FILL_COLOR,
    SPECIAL_CODES_FIXED,
    _clean_text,
    _dedupe_preserve,
    _header_index_map,
    _load_clip_inputs,
    _none_if_empty,
    _norm_evet_hayir,
    _parse_int,
    format_film_time,
    load_cast_entries,
    load_cast_names,
    parse_clip,
    read_workbook,
    restore_workbook_validations,
    validate_gold,
)

CACHE = Path("data/interim/llm_cache/silver_vlm")
DEFAULT_RAW_DIR = Path("data/raw")
DEFAULT_WORK_DIR = Path("data/interim/frames")
SILVER_MODEL = DEFAULT_SILVER_MODEL

CHUNK_SPLIT_START = 85.0
CHUNK_END_FIRST = 95.0
CHUNK_ASSIGN_MID = 90.0
MAX_CAST_PHOTOS = 2
DEFAULT_VIDEO_FPS = 2
TIME_EPS = 1e-6

_IMPORTANCE_RANK = {"dusuk": 0, "orta": 1, "yuksek": 2}
_ASCII_TR_MAP = str.maketrans("çğıöşüâîû", "cgiosuaiu")

SYSTEM_PROMPT = """Sen Türkçe film veri kümesi için gümüş referans (silver_vlm) etiketleyicisisin.
Etiketleme Kılavuzu v1.0 kurallarına birebir uyacaksın.

1. KARAKTER ADLARI (Kanonik):
- Yalnızca verilen cast.json karakter adlarını birebir (Türkçe harf ve büyük/küçük harf koruyarak) veya şu özel kodları kullan:
  KadroDisi_1, KadroDisi_2, ... (kadro dışı tekrar eden/görünen kişi; her biri için kadro_disi_notlari alanında kısa görsel tanım yaz),
  DisSes (ekranda görünmeyen ve kadroda olmayan konuşmacı),
  Kalabalik (bireyselleştirilemeyen grup),
  Belirsiz (görüntü/ses kesin ayırt edilemiyorsa; not alanında gerekçe yaz).
- Kadroda olmayan sıradan hayvanları (at, inek, sokak kedisi vb.) karakter listesine EKLEME; yalnızca AD metninde an.

2. TRANSKRİPT & KONUŞMACI (yalnız istenen segment_id'ler):
- Videodaki sesi dinleyerek gerçekte söylenen Türkçe metni gold_text olarak düzelt.
- Whisper uydurması/halüsinasyonu (örn. "abone ol", "Altyazı M.K.", sessizlik/müzikte uydurma söz) ise:
  halusinasyon: "evet", gold_text: "", konusmaci: "", muhatap: null, gorunuyor: "", not: "whisper_halusinasyonu".
- Gerçek konuşma ise: halusinasyon: "hayir", konusmaci: kanonik ad/kod, muhatap: belli ise kanonik ad/kod yoksa null,
  gorunuyor: "evet" | "hayir" | "kismi".
- Salt-okur insan referansı olarak verilen satırları çıktıya EKLEME.

3. AD & BOŞLUK KARAKTERLERİ (yalnız istenen gap_id'ler):
- Her boşluk için istenilen_alanlar listesine uy:
  - "text" istenmiyorsa (mevcut insan AD'si varsa) mevcut betimlemeyi DEĞİŞTİRME, yalnız istenen karakter alanlarını üret.
  - "text" isteniyorsa: şimdiki zaman, 3. tekil şahıs, nesnel/yorumsuz dil (örn. "Aslan avluda yürüyor."), 1-2 kısa cümle.
  - Diyalogda duyulan bilgiyi tekrarlama; yalnız hikâyeyi taşıyan ekran yazısını aktar.
  - max_syl hece sınırını KESİNLİKLE AŞMA! Türkçe hece = ünlü harf sayısı (a,e,ı,i,o,ö,u,ü,â,î,û); sayılar ve ünlüsüz kısaltmalar okunuşlarıyla sayılır.
  - Kayda değer görsel eylem/değişim yoksa (durağan konuşma vb.) text tam olarak "(boş)" olsun ve odak_karakterler [] olsun.
- odak_karakterler her zaman gorunen_karakterler listesinin alt kümesi olmalıdır.

4. SES OLAYLARI (yalnız istendiğinde):
- Kapalı 16 etiket: gülme, ağlama, fısıltı, bağırma, müzik, kapı, ayak sesleri, telefon çalıyor, köpek havlıyor, alkış, silah sesi, araba sesi, rüzgâr, yağmur, zil, cam kırılıyor.
- Liste dışı önemli sesler küçük harf ve iki nokta sonrası boşluksuz: diger:<kısa_ad> (örn. diger:köpek hırıltısı).
- start ve end değerlerini KLİP İÇİ SANİYE olarak (verilen parça penceresi içinde) ver; her olay en az 0.5 sn olsun.
- Aynı etiketli ardışık olaylar arası <= 0.5 sn ise tek olayda birleştir.
- Gerçek konuşma segmentiyle çakışıyorsa konusma_ile_cakisiyor: "evet", aksi "hayir".
- onem: "yuksek" | "orta" | "dusuk".

Yalnızca geçerli JSON döndür (açıklama veya ek metin yazma):
{
  "kadro_disi_notlari": {"KadroDisi_1": "kısa görsel tanım"},
  "transkript": [
    {"segment_id": 0, "gold_text": "...", "halusinasyon": "hayir", "konusmaci": "...", "muhatap": null, "gorunuyor": "evet", "not": null}
  ],
  "bosluklar": [
    {"gap_id": 0, "text": "...", "gorunen_karakterler": ["..."], "odak_karakterler": ["..."], "not": null}
  ],
  "sesler": [
    {"start": 10.0, "end": 11.5, "label": "kapı", "konusma_ile_cakisiyor": "hayir", "onem": "yuksek", "not": null}
  ]
}"""

REPAIR_SYSTEM_PROMPT = """Sen Türkçe sesli betimleme kısaltma asistanısın.
Verilen her AD metnini anlamını bozmadan belirtilen max_syl hece sınırına (<= max_syl) indir.
Kurallar:
- Şimdiki zaman, 3. tekil şahıs, nesnel dil.
- Türkçe hece = ünlü harf sayısı (a, e, ı, i, o, ö, u, ü, â, î, û); sayılar ve kısaltmalar okunuşlarıyla sayılır.
- Kanonik karakter adlarını koru. Sığmıyorsa gereksiz sıfatları at; anlamlı eylem yoksa "(boş)" yaz.
Yalnızca geçerli JSON döndür:
{"bosluklar": [{"gap_id": 0, "text": "..."}]}"""


# ---------------------------------------------------------------------------
# Normalizasyon ve sanitizasyon yardımcıları
# ---------------------------------------------------------------------------


def _tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _tr_fold(text: str) -> str:
    collapsed = re.sub(r"\s+", " ", _tr_lower(text.strip()))
    return collapsed.translate(_ASCII_TR_MAP)


def _floor_tenth(value: float) -> float:
    return math.floor(float(value) * 10.0 + 1e-9) / 10.0


def _valid_span(item: dict[str, Any], fallback: dict[str, Any]) -> tuple[float, float]:
    s, e = item.get("start"), item.get("end")
    if s is not None and e is not None and s < e:
        return float(s), float(e)
    return float(fallback["start"]), float(fallback["end"])


def normalize_character_name(raw: Any, cast_names: Sequence[str]) -> tuple[str, bool]:
    """Karakter adını kanonik cast.json adına veya özel koda normalize eder.

    Döndürür: (kanonik_ad_veya_bos, degisti_mi)
    """
    text = _clean_text(raw)
    if not text:
        return "", False

    cast_clean = [_clean_text(n) for n in cast_names if _clean_text(n)]
    exact_valid = set(cast_clean) | set(SPECIAL_CODES_FIXED)
    if text in exact_valid or KADRO_DISI_RE.match(text):
        return text, False

    lower_map = {_tr_lower(n): n for n in exact_valid}
    fold_map = {_tr_fold(n): n for n in exact_valid}
    t_low = re.sub(r"\s+", " ", _tr_lower(text))
    t_fold = _tr_fold(text)
    if t_low in lower_map:
        return lower_map[t_low], True
    if t_fold in fold_map:
        return fold_map[t_fold], True

    m_kd = re.match(r"^kadro\s*_?\s*disi\s*_?\s*(\d+)$", t_fold)
    if m_kd:
        num = int(m_kd.group(1))
        if num >= 1:
            return f"KadroDisi_{num}", True
    return "Belirsiz", True


def normalize_char_list(raw: Any, cast_names: Sequence[str]) -> tuple[list[str], int]:
    """Karakter listesini (liste veya virgüllü metin) kanonik ve tekil listeye çevirir."""
    if raw is None:
        return [], 0
    items = raw if isinstance(raw, list) else str(raw).split(",")
    out: list[str] = []
    changed = 0
    for entry in items:
        norm, was_changed = normalize_character_name(entry, cast_names)
        if was_changed:
            changed += 1
        if norm:
            out.append(norm)
    return _dedupe_preserve(out), changed


def _normalize_ad_text(raw: Any) -> tuple[str, bool]:
    text = re.sub(r"\s+", " ", _clean_text(raw))
    if not text:
        return "", False
    if text == EMPTY_MARK:
        return EMPTY_MARK, False
    folded = re.sub(r"\s+", "", _tr_fold(text))
    if folded == "(bos)":
        return EMPTY_MARK, True
    return text, False


def _normalize_sound_label(raw: Any) -> tuple[str, bool]:
    text = re.sub(r"\s+", " ", _clean_text(raw))
    if not text:
        return "", False
    if text in WHITELIST:
        return text, False

    wl_lower = {_tr_lower(k): k for k in WHITELIST}
    wl_fold = {_tr_fold(k): k for k in WHITELIST}
    t_low = re.sub(r"\s+", " ", _tr_lower(text))
    t_fold = _tr_fold(text)
    if t_low in wl_lower:
        return wl_lower[t_low], True
    if t_fold in wl_fold:
        return wl_fold[t_fold], True

    m_dig = re.match(r"^di[gğ]er\s*:\s*(.*)$", t_low)
    if m_dig:
        rest = m_dig.group(1).strip()
        if not rest:
            return "", True
        norm = f"diger:{rest}"
        return norm, norm != text
    return f"diger:{t_low}", True


def _normalize_importance(raw: Any) -> tuple[str, bool]:
    folded = _tr_fold(_clean_text(raw))
    if folded in _IMPORTANCE_RANK:
        return folded, folded != _clean_text(raw)
    return "orta", True


def _normalize_gorunuyor(raw: Any) -> tuple[str, bool]:
    folded = _tr_fold(_clean_text(raw))
    if folded in ("evet", "hayir", "kismi"):
        return folded, folded != _clean_text(raw)
    return "hayir", True


def _normalize_yes_no(raw: Any) -> tuple[str, bool]:
    folded = _tr_fold(_clean_text(raw))
    if folded in ("evet", "hayir"):
        return folded, folded != _clean_text(raw)
    parsed = _norm_evet_hayir(raw)
    if parsed is not None:
        val = "evet" if parsed else "hayir"
        return val, True
    return "hayir", True


def _combine_notes(*notes: str | None) -> str | None:
    parts: list[str] = []
    seen: set[str] = set()
    for n in notes:
        txt = _clean_text(n)
        if txt and txt not in seen:
            seen.add(txt)
            parts.append(txt)
    return "; ".join(parts) or None


def sanitize_sound_events(
    raw_events: Sequence[dict[str, Any]],
    speech_spans: Sequence[tuple[float, float]],
    clip_dur: float,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Ses olaylarını doğrular, etiketleri normalize eder, birleştirir ve konuşma çakışmasını işaretler."""
    stats = {"sound_adjusted": 0, "sound_merged": 0, "sound_overlap_flagged": 0}
    max_end = _floor_tenth(clip_dur) if clip_dur > 0 else 0.0
    if max_end < MIN_EVENT_S - TIME_EPS:
        return [], stats

    cleaned: list[dict[str, Any]] = []
    for ev in raw_events:
        if not isinstance(ev, dict):
            stats["sound_adjusted"] += 1
            continue
        label, lbl_changed = _normalize_sound_label(ev.get("label"))
        if not label:
            stats["sound_adjusted"] += 1
            continue
        try:
            s_raw = float(ev["start"])
            e_raw = float(ev["end"])
        except (KeyError, TypeError, ValueError):
            stats["sound_adjusted"] += 1
            continue
        if not (math.isfinite(s_raw) and math.isfinite(e_raw)):
            stats["sound_adjusted"] += 1
            continue

        s = max(0.0, min(max_end, round(s_raw, 1)))
        e = max(0.0, min(max_end, round(e_raw, 1)))
        adjusted = lbl_changed or abs(s - s_raw) > 0.051 or abs(e - e_raw) > 0.051
        if e - s < MIN_EVENT_S - TIME_EPS:
            e = min(max_end, round(s + MIN_EVENT_S, 1))
            if e - s < MIN_EVENT_S - TIME_EPS:
                s = max(0.0, round(e - MIN_EVENT_S, 1))
            adjusted = True

        onem, onem_changed = _normalize_importance(ev.get("onem"))
        ovl, ovl_changed = _normalize_yes_no(ev.get("konusma_ile_cakisiyor"))
        if adjusted or onem_changed or ovl_changed:
            stats["sound_adjusted"] += 1
        cleaned.append({
            "start": s,
            "end": e,
            "label": label,
            "onem": onem,
            "konusma_ile_cakisiyor": ovl,
            "not": _none_if_empty(ev.get("not")),
        })

    by_label: dict[str, list[dict[str, Any]]] = {}
    for ev in cleaned:
        by_label.setdefault(ev["label"], []).append(ev)

    merged_all: list[dict[str, Any]] = []
    for label, group in by_label.items():
        group.sort(key=lambda x: (x["start"], x["end"]))
        merged: list[dict[str, Any]] = []
        for cur in group:
            if merged and cur["start"] - merged[-1]["end"] <= MAX_GAP_S + TIME_EPS:
                prev = merged[-1]
                prev["end"] = max(prev["end"], cur["end"])
                if _IMPORTANCE_RANK[cur["onem"]] > _IMPORTANCE_RANK[prev["onem"]]:
                    prev["onem"] = cur["onem"]
                if cur["konusma_ile_cakisiyor"] == "evet":
                    prev["konusma_ile_cakisiyor"] = "evet"
                prev["not"] = _combine_notes(prev["not"], cur["not"])
                stats["sound_merged"] += 1
            else:
                merged.append(dict(cur))
        merged_all.extend(merged)

    for ev in merged_all:
        if any(ev["start"] < se and ev["end"] > ss for ss, se in speech_spans):
            if ev["konusma_ile_cakisiyor"] != "evet":
                ev["konusma_ile_cakisiyor"] = "evet"
                stats["sound_overlap_flagged"] += 1

    merged_all.sort(key=lambda x: (x["start"], x["end"], x["label"]))
    return merged_all, stats


# ---------------------------------------------------------------------------
# Parçalama, kadro görselleri ve Vertex AI çağrısı
# ---------------------------------------------------------------------------


def plan_chunk_windows(clip_dur: float) -> list[tuple[int, float, float]]:
    """Klip süresine göre 1 veya 2 (0–95, 85–son) örtüşmeli pencere döndürür."""
    dur = float(clip_dur)
    if dur <= CHUNK_END_FIRST:
        return [(0, 0.0, dur)]
    return [(0, 0.0, min(dur, CHUNK_END_FIRST)), (1, CHUNK_SPLIT_START, dur)]


def assign_chunk_index(start: float, end: float, n_chunks: int) -> int:
    """Örtüşme bölgesinde (85–95 sn) orta noktaya göre öğeyi tam bir parçaya atar."""
    if n_chunks <= 1:
        return 0
    mid = (float(start) + float(end)) / 2.0
    return 0 if mid < CHUNK_ASSIGN_MID else 1


def prepare_chunks(video: Path, work_dir: Path, clip_dur: float | None = None) -> list[dict[str, Any]]:
    """Videoyu ffmpeg ile 480p parçalara böler ve work_dir içinde önbellekler."""
    work_dir.mkdir(parents=True, exist_ok=True)
    dur = float(clip_dur) if clip_dur is not None else video_duration(video)
    chunks: list[dict[str, Any]] = []
    for idx, t0, t1 in plan_chunk_windows(dur):
        mp4 = work_dir / f"{video.stem}_p{idx}_{int(round(t0))}_{int(round(t1))}.mp4"
        if not mp4.exists():
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-ss", f"{t0:.3f}", "-t", f"{max(0.1, t1 - t0):.3f}",
                    "-i", str(video),
                    "-vf", "scale=-2:480",
                    "-c:v", "libx264", "-crf", "28",
                    "-c:a", "aac", "-b:a", "64k",
                    str(mp4),
                ],
                check=True,
            )
        chunks.append({"index": idx, "start": t0, "end": t1, "path": mp4})
    return chunks


def build_cast_context(
    cast_entries: Sequence[dict[str, Any]],
    cast_dir: Path,
    max_photos: int = MAX_CAST_PHOTOS,
) -> tuple[str, list[dict[str, Any]]]:
    """Kadro metin özetini ve karakter başına en fazla 2 inlineData fotoğraf parçasını üretir."""
    lines: list[str] = []
    image_parts: list[dict[str, Any]] = []
    for entry in cast_entries:
        ad = _clean_text(entry.get("ad"))
        if not ad:
            continue
        hitaplar = ", ".join(str(x) for x in entry.get("hitaplar", [])) or "-"
        gorunum = _clean_text(entry.get("gorunum")) or "-"
        lines.append(f"- {ad} | hitaplar: {hitaplar} | görünüm: {gorunum}")
        added = 0
        for fname in entry.get("fotolar", []):
            if added >= max_photos:
                break
            photo_path = Path(cast_dir) / str(fname)
            if not photo_path.exists():
                continue
            mime = mimetypes.guess_type(photo_path.name)[0]
            if not mime:
                mime = "image/png" if photo_path.suffix.lower() == ".png" else "image/jpeg"
            b64 = base64.b64encode(photo_path.read_bytes()).decode("ascii")
            image_parts.append({"text": f"Kadro referans fotoğrafı ({ad}, #{added + 1}):"})
            image_parts.append({"inlineData": {"mimeType": mime, "data": b64}})
            added += 1
    summary = "\n".join(lines) if lines else "- (cast.json boş)"
    return summary, image_parts


def _extract_json(text: str) -> dict[str, Any] | None:
    """Önce tvacc.llm.parse_json'ı dener; truststore olmayan ortamlarda stdlib ile ayrıştırır."""
    try:
        from tvacc.llm import parse_json

        return parse_json(text)
    except ImportError:
        # shortcut: sistem Python'unda truststore yokken tvacc.llm import edilemez; .venv'de doğrudan parse_json kullanılır
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            dec = json.JSONDecoder()
            for i in (k for k, ch in enumerate(text) if ch == "{"):
                try:
                    obj, _ = dec.raw_decode(text, i)
                    if isinstance(obj, dict):
                        return obj
                except json.JSONDecodeError:
                    continue
            return None


def _vertex_url(model: str) -> str:
    from tvacc.video_events import LOCATION, MODEL, PROJECT, URL

    if model == MODEL:
        return URL
    return (
        f"https://aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{LOCATION}"
        f"/publishers/google/models/{model}:generateContent"
    )


def _call_vertex(
    parts: list[dict[str, Any]],
    system_prompt: str,
    *,
    cache_dir: Path = CACHE,
    model: str = SILVER_MODEL,
    temperature: float = 0.1,
) -> tuple[str, dict[str, Any]]:
    """Vertex AI yerel generateContent çağrısı; yalnız finishReason == 'STOP' yanıtlar önbelleğe yazılır."""
    from tvacc.video_events import _token

    key_payload = json.dumps(
        {"model": model, "temperature": temperature, "system": system_prompt, "parts": parts},
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    key = hashlib.sha256(key_payload).hexdigest()
    cache_file = Path(cache_dir) / f"{key}.json"
    if cache_file.exists():
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        return cached["text"], cached.get("usage", {})

    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass

    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "maxOutputTokens": 65536,
            "temperature": temperature,
            "thinkingConfig": {"thinkingLevel": "MEDIUM"},
        },
    }
    resp = requests.post(
        _vertex_url(model),
        json=body,
        headers={"Authorization": f"Bearer {_token()}"},
        timeout=600,
    )
    resp.raise_for_status()
    payload = resp.json()
    cand = payload["candidates"][0]
    out = "".join(
        p.get("text", "") for p in cand["content"].get("parts", []) if not p.get("thought")
    )
    finish_reason = cand.get("finishReason")
    if finish_reason != "STOP":
        raise RuntimeError(f"yarım yanıt: {finish_reason}")
    usage = payload.get("usageMetadata", {})
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    cache_file.write_text(
        json.dumps({"model": model, "text": out, "usage": usage}, ensure_ascii=False),
        encoding="utf-8",
    )
    return out, usage


def _unpack_response(res: Any) -> tuple[str, dict[str, Any]]:
    if isinstance(res, tuple):
        text, usage = res
        return str(text), dict(usage or {})
    return str(res), {}


def _build_chunk_prompt(
    clip: str,
    chunk_start: float,
    chunk_end: float,
    cast_summary: str,
    existing_kadro_disi: dict[str, str],
    context_transcript: Sequence[dict[str, Any]],
    req_transcript: Sequence[dict[str, Any]],
    req_gaps: Sequence[dict[str, Any]],
    ask_sounds: bool,
) -> str:
    sections = [
        f"Klip: {clip}",
        f"Bu video parçası klibin {chunk_start:.1f}–{chunk_end:.1f} saniye aralığıdır. "
        "Tüm zamanları (özellikle ses olayları) KLİP İÇİ SANİYE olarak ver.",
        f"Kanonik Kadro (cast.json):\n{cast_summary}",
        f"Bilinen KadroDisi Notları (aynı kişiyse aynı kodu koru): "
        f"{json.dumps(existing_kadro_disi, ensure_ascii=False) if existing_kadro_disi else '{}'}",
    ]
    if context_transcript:
        sections.append(
            "SALT-OKUR İNSAN TRANSKRİPT REFERANSI (çıktıya EKLEME, bağlam için kullan):\n"
            + json.dumps(list(context_transcript), ensure_ascii=False)
        )
    if req_transcript:
        sections.append(
            "DOLDURULACAK TRANSKRİPT SEGMENTLERİ (transkript dizisinde her birini döndür):\n"
            + json.dumps(list(req_transcript), ensure_ascii=False)
        )
    else:
        sections.append("DOLDURULACAK TRANSKRİPT SEGMENTİ YOK (transkript: []).")

    if req_gaps:
        sections.append(
            "DOLDURULACAK AD BOŞLUKLARI (bosluklar dizisinde her birini döndür; "
            "max_syl hece sınırını kesinlikle aşma; text istenmeyen satırda mevcut insan metnini değiştirme):\n"
            + json.dumps(list(req_gaps), ensure_ascii=False)
        )
    else:
        sections.append("DOLDURULACAK AD BOŞLUĞU YOK (bosluklar: []).")

    if ask_sounds:
        sections.append(
            f"SES OLAYLARI: İSTENİYOR. {chunk_start:.1f}–{chunk_end:.1f} sn aralığındaki belirgin "
            "ses olaylarını sesler dizisinde KLİP İÇİ SANİYE olarak ver."
        )
    else:
        sections.append("SES OLAYLARI: İSTENMİYOR (sesler: []).")
    return "\n\n".join(sections)


# ---------------------------------------------------------------------------
# Hece aşımı onarımı
# ---------------------------------------------------------------------------


def repair_overlimit_ad(
    ad_results: dict[int, dict[str, Any]],
    gap_specs: dict[int, dict[str, Any]],
    repair_caller: Callable[[str, str], Any],
) -> dict[str, Any]:
    """VLM'in yazdığı ve max_syl'i aşan AD metinlerini tek toplu metin çağrısıyla kısaltır."""
    over: list[dict[str, Any]] = []
    for gid, spec in sorted(gap_specs.items()):
        if not spec["need_text"]:
            continue
        rec = ad_results.get(gid)
        if not rec:
            continue
        text = _clean_text(rec.get("text"))
        if not text or text == EMPTY_MARK:
            continue
        syl = count_syllables(text)
        if syl > spec["max_syl"]:
            over.append({
                "gap_id": gid,
                "text": text,
                "syllables": syl,
                "max_syl": spec["max_syl"],
            })

    stats: dict[str, Any] = {
        "syllable_calls": 0,
        "syllable_fixed": 0,
        "syllable_still_over": [],
        "usage": None,
    }
    if not over:
        return stats

    prompt = (
        "Aşağıdaki Türkçe sesli betimlemeler hece sınırını aşıyor. "
        "Her birini <= max_syl hece olacak şekilde kısalt (gerekirse '(boş)' yaz):\n"
        + json.dumps(over, ensure_ascii=False)
    )
    raw, usage = _unpack_response(repair_caller(prompt, REPAIR_SYSTEM_PROMPT))
    stats["syllable_calls"] = 1
    stats["usage"] = usage or None
    parsed = _extract_json(raw) or {}
    by_gid: dict[int, str] = {}
    for entry in parsed.get("bosluklar", []):
        if not isinstance(entry, dict):
            continue
        gid = _parse_int(entry.get("gap_id"))
        if gid is None:
            continue
        norm_text, _ = _normalize_ad_text(entry.get("text"))
        if norm_text:
            by_gid[gid] = norm_text

    for item in over:
        gid = item["gap_id"]
        max_syl = item["max_syl"]
        cand = by_gid.get(gid)
        if cand is not None:
            cand_syl = 0 if cand == EMPTY_MARK else count_syllables(cand)
            if cand == EMPTY_MARK or cand_syl <= max_syl:
                ad_results[gid]["text"] = cand
                if cand == EMPTY_MARK:
                    ad_results[gid]["odak_karakterler"] = []
                stats["syllable_fixed"] += 1
                continue
        cur_text = ad_results[gid]["text"]
        cur_syl = count_syllables(cur_text)
        stats["syllable_still_over"].append({
            "gap_id": gid,
            "syllables": cur_syl,
            "max_syl": max_syl,
            "text": cur_text,
        })
    return stats


# ---------------------------------------------------------------------------
# Ana çalışma kitabı doldurma akışı
# ---------------------------------------------------------------------------


def _find_kadro_disi_table(ws_g: Any) -> tuple[int | None, dict[str, int]]:
    """KadroDisi Notları tablosunun ilk veri satırını ve mevcut {kod: satır} eşlemesini döndürür."""
    header_row = None
    for r in range(1, ws_g.max_row + 1):
        if _clean_text(ws_g.cell(r, 1).value) == "KadroDisi Notları":
            for rr in range(r + 1, min(r + 5, ws_g.max_row + 1)):
                if _clean_text(ws_g.cell(rr, 1).value) == "Kod":
                    header_row = rr
                    break
            break
    if header_row is None:
        return None, {}
    existing: dict[str, int] = {}
    for r in range(header_row + 1, ws_g.max_row + 1):
        code = _clean_text(ws_g.cell(r, 1).value)
        if code:
            existing[code] = r
    return header_row + 1, existing


def _write_kadro_disi_notes(
    ws_g: Any,
    notes_to_add: dict[str, str],
    silver_fill: Any,
) -> int:
    if not notes_to_add:
        return 0
    first_row, existing = _find_kadro_disi_table(ws_g)
    if first_row is None:
        return 0
    written = 0
    for code, desc in notes_to_add.items():
        if code in existing or not KADRO_DISI_RE.match(code):
            continue
        target_row = None
        for r in range(first_row, ws_g.max_row + 1):
            if not _clean_text(ws_g.cell(r, 1).value) and not _clean_text(ws_g.cell(r, 2).value):
                target_row = r
                break
        if target_row is None:
            target_row = ws_g.max_row + 1
        c_code = ws_g.cell(target_row, 1, code)
        c_code.number_format = "@"
        c_code.fill = silver_fill
        c_desc = ws_g.cell(target_row, 2, desc)
        c_desc.fill = silver_fill
        existing[code] = target_row
        written += 1
    return written


def _is_human_transcript_row(item: dict[str, Any]) -> bool:
    return bool(_clean_text(item.get("konusmaci"))) or _clean_text(item.get("halusinasyon")).lower() == "evet"


def fill_workbook_silver(
    xlsx_path: Path | str,
    *,
    video_path: Path | str | None = None,
    interim_dir: Path = DEFAULT_INTERIM_DIR,
    cast_root: Path = DEFAULT_CAST_ROOT,
    raw_dir: Path = DEFAULT_RAW_DIR,
    work_dir: Path = DEFAULT_WORK_DIR,
    cache_dir: Path = CACHE,
    model: str = SILVER_MODEL,
    caller: Callable[..., Any] | None = None,
    repair_caller: Callable[[str, str], Any] | None = None,
    chunks: Sequence[dict[str, Any]] | None = None,
    out_xlsx: Path | str | None = None,
) -> dict[str, Any]:
    """Excel çalışma kitabındaki yalnız boş hücreleri VLM ile doldurur, doğrular ve kaydeder."""
    src_path = Path(xlsx_path)
    dst_path = Path(out_xlsx) if out_xlsx is not None else src_path

    data = read_workbook(src_path, interim_dir=interim_dir, cast_root=cast_root)
    clip = data["klip"]
    show = data["show"]
    _, _, offset = parse_clip(clip)
    segments, gaps, clip_dur = _load_clip_inputs(clip, interim_dir)
    if chunks is None and video_path is not None and Path(video_path).exists():
        try:
            clip_dur = video_duration(video_path)
        except Exception:
            pass
    cast_entries = load_cast_entries(show, cast_root)
    cast_names = [str(e["ad"]).strip() for e in cast_entries if _clean_text(e.get("ad"))]
    gaps_by_id = {int(g["id"]): g for g in gaps}

    # 1) İnsan korumalı satırlar ve boş görev planı
    human_tr: list[dict[str, Any]] = []
    pending_tr: dict[int, dict[str, Any]] = {}
    for item in data["konusmacilar"]:
        seg_id = int(item["segment_id"])
        s, e = _valid_span(item, segments[seg_id])
        if _is_human_transcript_row(item):
            human_tr.append({
                "segment_id": seg_id,
                "start": round(s, 2),
                "end": round(e, 2),
                "gold_text": item["gold_text"],
                "halusinasyon": item["halusinasyon"],
                "konusmaci": item["konusmaci"],
                "muhatap": _none_if_empty(item["muhatap"]),
                "gorunuyor": item["gorunuyor"],
            })
        else:
            pending_tr[seg_id] = {
                "item": item,
                "start": s,
                "end": e,
                "whisper_text": item["whisper_text"] or _clean_text(segments[seg_id].get("text")),
            }

    gap_specs: dict[int, dict[str, Any]] = {}
    human_ad_text = 0
    human_ad_gor = 0
    human_ad_odak = 0
    for item in data["bosluklar"]:
        gid = int(item["gap_id"])
        ref_gap = gaps_by_id[gid]
        s, e = _valid_span(item, ref_gap)
        cur_text = _clean_text(item["text"])
        is_known_empty = cur_text == EMPTY_MARK
        need_text = not cur_text
        need_gor = not item["gorunen_karakterler"]
        need_odak = (not is_known_empty) and (not item["odak_karakterler"])
        if not need_text:
            human_ad_text += 1
        if not need_gor:
            human_ad_gor += 1
        if not need_odak and not is_known_empty:
            human_ad_odak += 1
        if need_text or need_gor or need_odak:
            gap_specs[gid] = {
                "item": item,
                "start": s,
                "end": e,
                "max_syl": capacity(float(ref_gap["duration"]), "eleven", fast=True),
                "existing_text": cur_text,
                "existing_gorunen": list(item["gorunen_karakterler"]),
                "existing_odak": list(item["odak_karakterler"]),
                "need_text": need_text,
                "need_gorunen": need_gor,
                "need_odak": need_odak,
            }

    existing_sound_rows = len(data["ses_olaylari"])
    ask_sounds = existing_sound_rows == 0

    human_preserved = {
        "transcript_rows": len(human_tr),
        "ad_text_rows": human_ad_text,
        "ad_gorunen_rows": human_ad_gor,
        "ad_odak_rows": human_ad_odak,
        "sound_rows": existing_sound_rows,
    }
    if not pending_tr and not gap_specs and not ask_sounds:
        report = validate_gold(data, cast_names, segments, gaps, clip_dur)
        return {
            "klip": clip,
            "xlsx_path": dst_path,
            "model": model,
            "human_preserved": human_preserved,
            "silver_filled": {
                "transcript_rows": 0,
                "ad_text_rows": 0,
                "ad_gorunen_rows": 0,
                "ad_odak_rows": 0,
                "sound_rows": 0,
                "kadro_disi_notes": 0,
            },
            "repairs": {
                "syllable_calls": 0,
                "syllable_fixed": 0,
                "syllable_still_over": [],
                "char_normalized": 0,
                "sound_adjusted": 0,
                "sound_merged": 0,
                "sound_overlap_flagged": 0,
            },
            "report": report,
            "usage": [],
        }

    # 2) Parçaları ve kadro görsellerini hazırla
    cast_summary, image_parts = build_cast_context(cast_entries, Path(cast_root) / show)
    if chunks is not None:
        chunk_list = list(chunks)
    else:
        resolved_video = Path(video_path) if video_path is not None else Path(raw_dir) / f"{clip}.mp4"
        if not resolved_video.exists():
            raise FileNotFoundError(f"Video dosyası bulunamadı: {resolved_video}")
        chunk_list = prepare_chunks(resolved_video, Path(work_dir) / f"{clip}_silver", clip_dur)

    if caller is None:
        def _default_caller(
            mp4_path: Path,
            prompt_text: str,
            system_prompt: str,
            cast_parts: list[dict[str, Any]],
            chunk_info: dict[str, Any],  # noqa: ARG001
        ) -> tuple[str, dict[str, Any]]:
            parts: list[dict[str, Any]] = [
                {
                    "inlineData": {
                        "mimeType": "video/mp4",
                        "data": base64.b64encode(Path(mp4_path).read_bytes()).decode("ascii"),
                    },
                    "videoMetadata": {"fps": DEFAULT_VIDEO_FPS},
                },
                *cast_parts,
                {"text": prompt_text},
            ]
            return _call_vertex(parts, system_prompt, cache_dir=cache_dir, model=model)

        active_caller = _default_caller
    else:
        active_caller = caller

    if repair_caller is None:
        def _default_repair(prompt_text: str, system_prompt: str) -> tuple[str, dict[str, Any]]:
            return _call_vertex(
                [{"text": prompt_text}], system_prompt, cache_dir=cache_dir, model=model
            )

        active_repair = _default_repair
    else:
        active_repair = repair_caller

    # 3) Örtüşme bölgesinde tek parça ataması ve VLM çağrıları
    n_chunks = len(chunk_list)
    tr_by_chunk: dict[int, list[dict[str, Any]]] = {i: [] for i in range(n_chunks)}
    for seg_id, spec in sorted(pending_tr.items()):
        c_idx = assign_chunk_index(spec["start"], spec["end"], n_chunks)
        tr_by_chunk[c_idx].append({
            "segment_id": seg_id,
            "start": round(spec["start"], 2),
            "end": round(spec["end"], 2),
            "whisper_text": spec["whisper_text"],
        })

    gaps_by_chunk: dict[int, list[dict[str, Any]]] = {i: [] for i in range(n_chunks)}
    for gid, spec in sorted(gap_specs.items()):
        c_idx = assign_chunk_index(spec["start"], spec["end"], n_chunks)
        wanted = []
        if spec["need_text"]:
            wanted.append("text")
        if spec["need_gorunen"]:
            wanted.append("gorunen_karakterler")
        if spec["need_odak"]:
            wanted.append("odak_karakterler")
        entry: dict[str, Any] = {
            "gap_id": gid,
            "start": round(spec["start"], 2),
            "end": round(spec["end"], 2),
            "max_syl": spec["max_syl"],
            "istenilen_alanlar": wanted,
        }
        if not spec["need_text"]:
            entry["mevcut_insan_betimleme"] = spec["existing_text"]
        if not spec["need_gorunen"]:
            entry["mevcut_insan_gorunen"] = spec["existing_gorunen"]
        gaps_by_chunk[c_idx].append(entry)

    raw_tr: dict[int, dict[str, Any]] = {}
    raw_gaps: dict[int, dict[str, Any]] = {}
    raw_sounds: list[dict[str, Any]] = []
    known_kd: dict[str, str] = dict(data.get("kadro_disi_notlari", {}))
    new_kd: dict[str, str] = {}
    usage_list: list[dict[str, Any]] = []

    for c_idx, chunk in enumerate(chunk_list):
        c_req_tr = tr_by_chunk[c_idx]
        c_req_gaps = gaps_by_chunk[c_idx]
        if not c_req_tr and not c_req_gaps and not ask_sounds:
            continue
        c_start, c_end = float(chunk["start"]), float(chunk["end"])
        ctx_tr = [h for h in human_tr if h["start"] < c_end and h["end"] > c_start]
        prompt_text = _build_chunk_prompt(
            clip,
            c_start,
            c_end,
            cast_summary,
            known_kd,
            ctx_tr,
            c_req_tr,
            c_req_gaps,
            ask_sounds,
        )
        raw_out, usage = _unpack_response(
            active_caller(chunk["path"], prompt_text, SYSTEM_PROMPT, image_parts, chunk)
        )
        if usage:
            usage_list.append(usage)
        parsed = _extract_json(raw_out) or {}

        kd_resp = parsed.get("kadro_disi_notlari")
        if isinstance(kd_resp, dict):
            for k, v in kd_resp.items():
                norm_k, _ = normalize_character_name(k, ())
                desc = _clean_text(v)
                if KADRO_DISI_RE.match(norm_k) and desc and norm_k not in known_kd:
                    known_kd[norm_k] = desc
                    new_kd[norm_k] = desc

        for rec in parsed.get("transkript", []) or []:
            if not isinstance(rec, dict):
                continue
            sid = _parse_int(rec.get("segment_id"))
            if sid is not None and sid in pending_tr and sid not in raw_tr:
                raw_tr[sid] = rec

        for rec in parsed.get("bosluklar", []) or []:
            if not isinstance(rec, dict):
                continue
            gid = _parse_int(rec.get("gap_id"))
            if gid is not None and gid in gap_specs and gid not in raw_gaps:
                raw_gaps[gid] = rec

        if ask_sounds:
            for ev in parsed.get("sesler", []) or []:
                if isinstance(ev, dict):
                    raw_sounds.append(ev)

    # 4) Sanitizasyon ve onarım
    char_normalized = 0
    used_kd: set[str] = set()

    tr_results: dict[int, dict[str, Any]] = {}
    for seg_id, spec in sorted(pending_tr.items()):
        rec = raw_tr.get(seg_id)
        if rec is None:
            tr_results[seg_id] = {
                "gold_text": spec["whisper_text"] or "[anlaşılmıyor]",
                "halusinasyon": "hayir",
                "konusmaci": "Belirsiz",
                "muhatap": "",
                "gorunuyor": "hayir",
                "not": "VLM yanıtı eksik; gözden geçirilmeli",
            }
            char_normalized += 1
            continue
        hal, _ = _normalize_yes_no(rec.get("halusinasyon"))
        note = _none_if_empty(rec.get("not"))
        if hal == "evet":
            tr_results[seg_id] = {
                "gold_text": "",
                "halusinasyon": "evet",
                "konusmaci": "",
                "muhatap": "",
                "gorunuyor": "",
                "not": note,
            }
            continue
        gold_text = _clean_text(rec.get("gold_text")) or spec["whisper_text"] or "[anlaşılmıyor]"
        spk, spk_ch = normalize_character_name(rec.get("konusmaci"), cast_names)
        if spk_ch:
            char_normalized += 1
        if not spk:
            spk = "Belirsiz"
            char_normalized += 1
        muh, muh_ch = normalize_character_name(rec.get("muhatap"), cast_names)
        if muh_ch:
            char_normalized += 1
        gor, _ = _normalize_gorunuyor(rec.get("gorunuyor"))
        if spk == "Belirsiz" and not note:
            note = "VLM tarafından kesin ayırt edilemedi"
        for code in (spk, muh):
            if code and KADRO_DISI_RE.match(code):
                used_kd.add(code)
        tr_results[seg_id] = {
            "gold_text": gold_text,
            "halusinasyon": "hayir",
            "konusmaci": spk,
            "muhatap": muh,
            "gorunuyor": gor,
            "not": note,
        }

    ad_results: dict[int, dict[str, Any]] = {}
    for gid, spec in sorted(gap_specs.items()):
        rec = raw_gaps.get(gid) or {}
        row_res: dict[str, Any] = {}
        note = _none_if_empty(rec.get("not"))

        if spec["need_text"]:
            text, _ = _normalize_ad_text(rec.get("text"))
            if not text:
                text = EMPTY_MARK
                note = _combine_notes(note, "VLM yanıtı eksik; (boş) varsayıldı")
            row_res["text"] = text
            effective_text = text
        else:
            effective_text = spec["existing_text"]

        if spec["need_gorunen"]:
            gorunen, g_ch = normalize_char_list(rec.get("gorunen_karakterler"), cast_names)
            char_normalized += g_ch
            row_res["gorunen_karakterler"] = gorunen
        else:
            gorunen = list(spec["existing_gorunen"])

        if spec["need_odak"]:
            if effective_text == EMPTY_MARK:
                odak = []
            else:
                odak, o_ch = normalize_char_list(rec.get("odak_karakterler"), cast_names)
                char_normalized += o_ch
                if spec["need_gorunen"]:
                    for name in odak:
                        if name not in gorunen:
                            gorunen.append(name)
                    row_res["gorunen_karakterler"] = gorunen
                else:
                    gor_set = set(gorunen)
                    odak = [name for name in odak if name in gor_set]
            row_res["odak_karakterler"] = odak

        if note is not None and (spec["need_text"] or not _clean_text(spec["item"]["not"])):
            row_res["not"] = note
        if "Belirsiz" in row_res.get("gorunen_karakterler", []) and not _clean_text(spec["item"]["not"]):
            row_res["not"] = _combine_notes(row_res.get("not"), "VLM tarafından kesin ayırt edilemedi")
        for code in row_res.get("gorunen_karakterler", []) + row_res.get("odak_karakterler", []):
            if KADRO_DISI_RE.match(code):
                used_kd.add(code)
        ad_results[gid] = row_res

    syl_stats = repair_overlimit_ad(ad_results, gap_specs, active_repair)
    if syl_stats["usage"]:
        usage_list.append(syl_stats["usage"])

    for code in sorted(used_kd):
        if code not in known_kd:
            desc = "görsel tanım girilmedi (VLM)"
            known_kd[code] = desc
            new_kd[code] = desc

    # Gerçek konuşma aralıkları (insan + VLM halüsinasyon olmayan satırlar)
    speech_spans: list[tuple[float, float]] = []
    for h in human_tr:
        if _clean_text(h["halusinasyon"]).lower() != "evet" and h["start"] < h["end"]:
            speech_spans.append((h["start"], h["end"]))
    for seg_id, spec in pending_tr.items():
        if tr_results[seg_id]["halusinasyon"] != "evet" and spec["start"] < spec["end"]:
            speech_spans.append((spec["start"], spec["end"]))

    sound_results: list[dict[str, Any]] = []
    sound_stats = {"sound_adjusted": 0, "sound_merged": 0, "sound_overlap_flagged": 0}
    if ask_sounds:
        sound_results, sound_stats = sanitize_sound_events(raw_sounds, speech_spans, clip_dur)

    # 5) Excel'de yalnız boş hücreleri doldur, E3F2FD dolgu uygula, DV'leri onar
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    silver_fill = PatternFill(
        start_color=SILVER_FILL_COLOR, end_color=SILVER_FILL_COLOR, fill_type="solid"
    )
    data_font = Font(name="Calibri", size=11)
    wrap_top = Alignment(vertical="top", wrap_text=True)

    wb = load_workbook(src_path)
    silver_filled = {
        "transcript_rows": 0,
        "ad_text_rows": 0,
        "ad_gorunen_rows": 0,
        "ad_odak_rows": 0,
        "sound_rows": 0,
        "kadro_disi_notes": 0,
    }
    try:
        # Yönerge & Kadro -> KadroDisi Notları
        if new_kd and SHEET_GUIDE in wb.sheetnames:
            silver_filled["kadro_disi_notes"] = _write_kadro_disi_notes(
                wb[SHEET_GUIDE], new_kd, silver_fill
            )

        # Transkript & Konuşmacı
        if tr_results:
            ws_t = wb[SHEET_TRANSCRIPT]
            t_map = _header_index_map([c.value for c in ws_t[1]])
            for seg_id, res in tr_results.items():
                row_idx = pending_tr[seg_id]["item"]["row"]
                # İkinci güvenlik katmanı: insan hücresini asla ezme
                cur_spk = _clean_text(ws_t.cell(row_idx, t_map["Konuşmacı"] + 1).value)
                cur_hal = _clean_text(ws_t.cell(row_idx, t_map["Halüsinasyon"] + 1).value).lower()
                if cur_spk or cur_hal == "evet":
                    continue
                for col_name, val in (
                    ("Altın metin", res["gold_text"] or None),
                    ("Halüsinasyon", res["halusinasyon"]),
                    ("Konuşmacı", res["konusmaci"] or None),
                    ("Muhatap", res["muhatap"] or None),
                    ("Görünüyor", res["gorunuyor"] or None),
                    ("Not", res["not"]),
                ):
                    cell = ws_t.cell(row_idx, t_map[col_name] + 1)
                    cell.value = val
                    cell.fill = silver_fill
                silver_filled["transcript_rows"] += 1

        # AD & Boşluk Karakterleri
        if ad_results:
            ws_a = wb[SHEET_AD]
            a_map = _header_index_map([c.value for c in ws_a[1]])
            for gid, res in ad_results.items():
                spec = gap_specs[gid]
                row_idx = spec["item"]["row"]
                if "text" in res:
                    c_txt = ws_a.cell(row_idx, a_map["Referans betimleme"] + 1)
                    if not _clean_text(c_txt.value):
                        c_txt.value = res["text"]
                        c_txt.fill = silver_fill
                        silver_filled["ad_text_rows"] += 1
                if "gorunen_karakterler" in res:
                    c_gor = ws_a.cell(row_idx, a_map["Görünen karakterler"] + 1)
                    if not _clean_text(c_gor.value):
                        c_gor.value = ", ".join(res["gorunen_karakterler"]) or None
                        c_gor.fill = silver_fill
                        silver_filled["ad_gorunen_rows"] += 1
                if "odak_karakterler" in res:
                    c_odak = ws_a.cell(row_idx, a_map["Odak karakterler"] + 1)
                    if not _clean_text(c_odak.value):
                        c_odak.value = ", ".join(res["odak_karakterler"]) or None
                        c_odak.fill = silver_fill
                        silver_filled["ad_odak_rows"] += 1
                if "not" in res and res["not"] is not None:
                    c_note = ws_a.cell(row_idx, a_map["Not"] + 1)
                    if not _clean_text(c_note.value):
                        c_note.value = res["not"]
                        c_note.fill = silver_fill

        # Ses Olayları (yalnız sekme tamamen boşsa)
        if ask_sounds and sound_results:
            ws_s = wb[SHEET_SOUNDS]
            header_row = None
            for r in range(1, min(11, ws_s.max_row + 1)):
                if _clean_text(ws_s.cell(r, 1).value) == "Başlangıç (filmde)":
                    header_row = r
                    break
            if header_row is None:
                raise ValueError(f"{SHEET_SOUNDS} içinde başlık satırı bulunamadı")
            s_map = _header_index_map([c.value for c in ws_s[header_row]])
            write_row = header_row + 1
            for ev in sound_results:
                values = {
                    "Başlangıç (filmde)": format_film_time(offset + ev["start"]),
                    "Bitiş (filmde)": format_film_time(offset + ev["end"]),
                    "Etiket": ev["label"],
                    "Konuşma ile çakışıyor": ev["konusma_ile_cakisiyor"],
                    "Önem": ev["onem"],
                    "Not": ev["not"],
                }
                for col_name, val in values.items():
                    cell = ws_s.cell(write_row, s_map[col_name] + 1)
                    cell.value = val
                    cell.font = data_font
                    cell.alignment = wrap_top
                    cell.fill = silver_fill
                    if col_name in ("Başlangıç (filmde)", "Bitiş (filmde)"):
                        cell.number_format = "@"
                write_row += 1
                silver_filled["sound_rows"] += 1

        restore_workbook_validations(wb)
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(dst_path)
    finally:
        wb.close()

    # 6) Yeniden okuyup doğrula
    updated_data = read_workbook(dst_path, interim_dir=interim_dir, cast_root=cast_root)
    report = validate_gold(updated_data, cast_names, segments, gaps, clip_dur)
    return {
        "klip": clip,
        "xlsx_path": dst_path,
        "model": model,
        "human_preserved": human_preserved,
        "silver_filled": silver_filled,
        "repairs": {
            "syllable_calls": syl_stats["syllable_calls"],
            "syllable_fixed": syl_stats["syllable_fixed"],
            "syllable_still_over": syl_stats["syllable_still_over"],
            "char_normalized": char_normalized,
            **sound_stats,
        },
        "report": report,
        "usage": usage_list,
    }

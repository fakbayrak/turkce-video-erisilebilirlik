"""Konuşma boşluklarını (sesli betimleme adayları) bulur ve hece kapasitesi verir."""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path

VOWELS = set("aeıioöuüâîûAEIİOÖUÜÂÎÛ")
SYL_PER_SEC = 5.0  # motor bilinmiyorsa (gaps.json'daki capacity_syl alanları; capacity() yedek hızı)
# Sessizlik kırpılmış ölçümler (2026-11-17, scripts/tts_compare.py); duraklamalı cümleler için temkinli
ENGINE_SYL_PER_SEC = {"eleven": 4.6, "yazgi": 4.4, "edge": 5.8, "piper": 5.0}
MAX_TTS_RATE = 1.2  # tek kaynak: ElevenLabs hız sınırı; kapasite ve mix.voice_gaps bunu kullanır
PAD = 0.15  # betimleme öncesi/sonrası pay (mix.LEAD + mix.TAIL)
MAX_DESC_SYL = 30  # tek betimleme en çok bu kadar hece (uzun boşlukta monolog olmasın)
MERGE_PAUSE = 0.3  # bundan kısa duraklamalar konuşmanın parçası sayılır
MAX_GAP = 8.0  # bundan uzun boşluklar sahne kesimlerinden bölünür
MIN_PART = 2.0  # bölünen parçaların en kısa süresi


def capacity(duration: float, engine: str = "eleven", fast: bool = True) -> int:
    """Boşluğa sığacak en çok hece: motorun konuşma hızına göre, betimleme başına üst sınırla."""
    rate = ENGINE_SYL_PER_SEC.get(engine, SYL_PER_SEC) * (MAX_TTS_RATE if fast else 1.0)
    return max(0, min(MAX_DESC_SYL, int((duration - PAD) * rate)))

def _capacity_fields(duration: float) -> dict:
    """gaps.json kapasite alanları: motor bilinmiyor (SYL_PER_SEC); PAD ve MAX_DESC_SYL capacity()'den gelir."""
    return {"capacity_syl": capacity(duration, "", fast=False), "capacity_syl_fast": capacity(duration, "", fast=True)}


_ONES = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
_SCALES = [(10**9, "milyar"), (10**6, "milyon"), (1000, "bin")]


def number_to_words(n: int) -> str:
    """Tam sayının Türkçe okunuşu (boşluksuz değil, sözcükler arası boşluklu)."""
    if n == 0:
        return "sıfır"
    words = []
    for value, name in _SCALES:
        q, n = divmod(n, value)
        if q:
            if not (q == 1 and name == "bin"):  # "bin", "bir bin" değil
                words.append(number_to_words(q))
            words.append(name)
    h, r = divmod(n, 100)
    if h:
        words.append(("" if h == 1 else _ONES[h] + " ") + "yüz")
    t, o = divmod(r, 10)
    words += [w for w in (_TENS[t], _ONES[o]) if w]
    return " ".join(words)


def normalize_for_speech(text: str) -> str:
    """Sayıları ve ünlüsüz kısaltmaları okunuşa yakın hale getirir (hece sayımı için)."""
    text = re.sub(r"(\d+),(\d+)", r"\1 virgül \2", text)
    text = re.sub(r"\d+", lambda m: number_to_words(int(m.group())), text)
    # Ünlüsüz büyük harf kısaltma (TV, PTT): her harf bir hece ("te-ve")
    return re.sub(r"\b[BCÇDFGĞHJKLMNPQRSŞTVWXYZ]{2,}\b",lambda m: " ".join(ch + "e" for ch in m.group()), text)


def count_syllables(text: str) -> int:
    """Türkçede hece sayısı = sesli harf sayısı (sayılar ve kısaltmalar okunuşuyla)."""
    return sum(ch in VOWELS for ch in normalize_for_speech(text))


def video_duration(video: str | Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def speech_blocks(segments: list[dict], merge_pause: float = MERGE_PAUSE,
                  extra: list[tuple[float, float]] | None = None) -> list[tuple[float, float]]:
    """Kelime zamanlarından (yoksa segment zamanından) ve varsa VAD bölgelerinden birleştirilmiş konuşma blokları."""
    spans: list[tuple[float, float]] = [tuple(x) for x in extra or []]
    for seg in segments:
        words = [w for w in seg.get("words", []) if "start" in w and "end" in w]
        spans += [(w["start"], w["end"]) for w in words] or [(seg["start"], seg["end"])]
    spans.sort()
    blocks: list[list[float]] = []
    for s, e in spans:
        if blocks and s - blocks[-1][1] < merge_pause:
            blocks[-1][1] = max(blocks[-1][1], e)
        else:
            blocks.append([s, e])
    return [(s, e) for s, e in blocks]


def scene_cuts(video: str | Path) -> list[float]:
    """Sahne kesimi zamanları (sn). Videoyu cv2 açar: yol ASCII olmalı (göreli yol ver)."""
    from scenedetect import ContentDetector, detect

    scenes = detect(str(video), ContentDetector())
    return [round(start.get_seconds(), 3) for start, _ in scenes[1:]]


def find_gaps(video: str | Path, transcript: str | Path, min_gap: float = 0.0) -> list[dict]:
    segs = json.loads(Path(transcript).read_text(encoding="utf-8"))["segments"]
    dur = video_duration(video)
    vad_file = Path(transcript).with_suffix(".vad.json")  # transcribe.py yazar (pyannote konuşma bölgeleri)
    vad = json.loads(vad_file.read_text(encoding="utf-8")) if vad_file.exists() else None
    blocks = speech_blocks(segs, extra=vad)
    cuts = scene_cuts(video)

    # konuşma bloklarının tümleyeni
    edges = [(0.0, None)] + [(s, e) for s, e in blocks] + [(None, dur)]
    gaps = []
    for (_, prev_end), (next_start, _) in zip(edges, edges[1:]):
        g_start = prev_end if prev_end is not None else 0.0
        g_end = next_start if next_start is not None else dur
        if g_end - g_start < max(min_gap, 1e-6):
            continue
        prev = next((s for s in reversed(segs) if s["end"] <= g_start + MERGE_PAUSE), None)
        nxt = next((s for s in segs if s["start"] >= g_end - MERGE_PAUSE), None)
        d = g_end - g_start
        gaps.append({
            "id": len(gaps),
            "start": round(g_start, 3),
            "end": round(g_end, 3),
            "duration": round(d, 3),
            **_capacity_fields(d),
            "scene_cuts": [c for c in cuts if g_start <= c <= g_end],
            "prev": {"speaker": prev.get("speaker"), "text": prev["text"].strip()} if prev else None,
            "next": {"speaker": nxt.get("speaker"), "text": nxt["text"].strip()} if nxt else None,
        })
    return gaps


def split_long(gaps: list[dict], max_gap: float = MAX_GAP, min_part: float = MIN_PART) -> list[dict]:
    """MAX_GAP'ten uzun boşlukları önce sahne kesimlerinden, kesimsiz uzun parçaları eşit zaman dilimlerine böler.
    MIN_PART'tan kısa parçalar öncekiyle birleşir. Bölünen parçalarda yalnız ilki geriye bakar (lookback)."""
    out = []
    for g in gaps:
        if g["duration"] <= max_gap:
            out.append({**g, "lookback": True})
            continue
        cut_bounds = [g["start"]]
        for c in g["scene_cuts"]:
            if c - cut_bounds[-1] >= min_part and g["end"] - c >= min_part:
                cut_bounds.append(c)
        cut_bounds.append(g["end"])
        bounds = [g["start"]]  # kesimsiz uzun parçaları eşit zaman dilimlerine böl
        for s, e in zip(cut_bounds, cut_bounds[1:]):
            n = math.ceil((e - s) / max_gap)
            bounds += [s + (e - s) * k / n for k in range(1, n + 1)]
        for i, (s, e) in enumerate(zip(bounds, bounds[1:])):
            d = e - s
            out.append({
                **g,
                "start": round(s, 3), "end": round(e, 3), "duration": round(d, 3),
                **_capacity_fields(d),
                "scene_cuts": [c for c in g["scene_cuts"] if s < c < e],
                "lookback": i == 0,
                "part": f"{i + 1}/{len(bounds) - 1}",
            })
    for i, g in enumerate(out):
        g["id"] = i
    return out

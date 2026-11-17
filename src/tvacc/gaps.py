"""Konuşma boşluklarını (sesli betimleme adayları) bulur ve hece kapasitesi verir."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

VOWELS = set("aeıioöuüâîûAEIİOÖUÜÂÎÛ")
SYL_PER_SEC = 5.0  # edge-tts Emel normal hız ölçümü (31 hece / 6,2 sn)
MERGE_PAUSE = 0.3  # bundan kısa duraklamalar konuşmanın parçası sayılır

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


def speech_blocks(segments: list[dict], merge_pause: float = MERGE_PAUSE) -> list[tuple[float, float]]:
    """Kelime zamanlarından (yoksa segment zamanından) birleştirilmiş konuşma blokları."""
    spans: list[tuple[float, float]] = []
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
    blocks = speech_blocks(segs)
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
            "capacity_syl": int(d * SYL_PER_SEC),
            "capacity_syl_fast": int(d * SYL_PER_SEC * 1.25),
            "scene_cuts": [c for c in cuts if g_start <= c <= g_end],
            "prev": {"speaker": prev.get("speaker"), "text": prev["text"].strip()} if prev else None,
            "next": {"speaker": nxt.get("speaker"), "text": nxt["text"].strip()} if nxt else None,
        })
    return gaps

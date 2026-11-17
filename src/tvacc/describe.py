"""Taban sahne betimleme: boşluk karelerinden VLM ile Türkçe sesli betimleme (M1'siz)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tvacc.gaps import count_syllables
from tvacc.llm import chat

MIN_SHOT = 0.3  # kesimden sonraki parça bundan kısaysa kesimden önceki parça kullanılır
FRAME_WIDTH = 768  # token tasarrufu için kare genişliği

SYSTEM_PROMPT = """Sen Türkçe sesli betimleme yazarısın. Görme engelli izleyiciler için diyalog aralarında okunacak betimlemeler yazarsın.
Kurallar:
- Yalnızca görüneni anlat; şimdiki zaman, üçüncü tekil kişi.
- Nesnel ol: duygu, niyet ya da düşünce tahmini yapma, yorum katma.
- Karakter adı kullanma; kişileri görünüşleriyle tanımla (ör. "gözlüklü adam", "küçük kız").
- Diyalogda söyleneni ya da duyulan sesleri (konuşma, müzik) tekrarlama.
- En önemli eylemi ya da değişikliği önce söyle. Kısa yaz: 1-2 cümle.
- Ekranda okunabilir yazı varsa aynen aktar.
Yanıtı yalnız JSON olarak ver: {"betimleme": "...", "ogeler": ["görülen önemli öğeler"]}"""


def frame_window(gap: dict) -> tuple[float, float]:
    """Kare alınacak aralık: boşlukta kesim varsa son kesimden sonraki parça (yeterince uzunsa)."""
    start, end = gap["start"], gap["end"]
    if gap.get("scene_cuts"):
        cut = gap["scene_cuts"][-1]
        if end - cut >= MIN_SHOT:
            return cut, end
        return start, cut
    return start, end


def sample_frames(video: str | Path, gap: dict, out_dir: str | Path, n: int = 3) -> list[Path]:
    """Boşluktan eşit aralıklı n kare çıkarır. Video ve çıktı yolu göreli verilmeli (ffmpeg için sorun yok, tutarlılık için)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    s, e = frame_window(gap)
    frames = []
    for k in range(n):
        t = s + (e - s) * (k + 0.5) / n
        out = out_dir / f"g{gap['id']:02d}_{k}.jpg"
        if not out.exists():
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
                 "-frames:v", "1", "-vf", f"scale={FRAME_WIDTH}:-2", "-q:v", "3", str(out)],
                check=True,
            )
        frames.append(out)
    return frames


def _user_prompt(gap: dict, context: bool) -> str:
    parts = [f"Kareler, {gap['duration']:.1f} sn'lik bir diyalog boşluğundan zaman sırasıyla alındı."]
    if gap.get("scene_cuts"):
        parts.append("Boşlukta sahne geçişi var; kareler geçişten sonraki görüntüyü gösteriyor.")
    if context:
        if gap.get("prev"):
            parts.append(f'Önceki replik: "{gap["prev"]["text"]}"')
        if gap.get("next"):
            parts.append(f'Sonraki replik: "{gap["next"]["text"]}"')
    parts.append("Bu boşluk için sesli betimleme yaz.")
    return "\n".join(parts)


def _parse_json(text: str) -> dict | None:
    """Yanıttaki ilk JSON nesnesini çıkarır (kod bloğu ya da düşünme metni olsa da)."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def describe_gap(frames: list[Path], gap: dict, provider: str, model: str | None = None, context: bool = True) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(gap, context)},
    ]
    raw = chat(provider, messages, model=model, images=frames, max_tokens=2048)
    parsed = _parse_json(raw) or {}
    desc = (parsed.get("betimleme") or "").strip()
    syl = count_syllables(desc)
    return {
        "betimleme": desc,
        "ogeler": parsed.get("ogeler", []),
        "syllables": syl,
        "fits": syl <= gap["capacity_syl_fast"],
        "raw": None if desc else raw,
    }

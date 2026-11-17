"""Taban sahne betimleme: boşluk ve öncesindeki karelerden VLM ile Türkçe sesli betimleme (M1'siz)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tvacc.gaps import count_syllables
from tvacc.llm import chat

MIN_SHOT = 0.3  # kesimden sonraki parça bundan kısaysa kesimden önceki parça kullanılır
LOOKBACK = 3.0  # boşluktan önce, konuşma sırasındaki tepkileri görmek için geriye bakılan süre (sn)
FRAME_WIDTH = 768  # token tasarrufu için kare genişliği

SYSTEM_PROMPT = """Sen Türkçe sesli betimleme yazarısın. Görme engelli izleyiciler için diyalog aralarında okunacak betimlemeler yazarsın.
Önce karelerde olay örgüsü açısından en önemli anı belirle: bir eylem, giriş-çıkış, yer ya da sahne değişikliği, belirgin bir tepki. Sonra yalnız o anı anlat.
Kurallar:
- Öncelik eylemde ve olayda: kim ne yapıyor, nereye gidiyor, ne değişiyor.
- Yüz ifadesini yalnız belirgin ve olay için anlamlıysa söyle (ani şaşkınlık, ağlama, gülme). Her betimlemeye ifade ekleme; "kaşlarını çatıyor", "şaşkınlıkla bakıyor" gibi kalıpları tekrarlama. Görünmeyen düşünce ve niyeti tahmin etme.
- Film terimi kullanma ("kamera", "kare", "çekim", "sahne kararır" yerine görüleni söyle).
- Şimdiki zaman, üçüncü tekil kişi, kısa ve doğal Türkçe.
- Karakter adı kullanma; kişileri karede gerçekten görünen bir özellikle tanımla (yaş, cinsiyet, belirgin giysi ya da saç).
- Yalnız karelerde gördüğünü anlat; karede olmayan kişi, nesne ya da olay ekleme.
- Diyalogda söyleneni ya da duyulan sesleri tekrarlama.
- Önemsiz ayrıntıları (kıyafet, eşya, dekor) yalnız olay için gerekliyse söyle.
- Hece sınırına uy (Türkçede hece sayısı ünlü sayısıdır).
Yanıtı yalnız JSON olarak ver: {"onemli_an": "neden önemli, kısaca", "betimleme": "..."}"""


def frame_times(gap: dict, n_before: int = 2, n_gap: int = 2) -> list[tuple[str, float]]:
    """(etiket, zaman) listesi: boşluktan önceki LOOKBACK sn'den ve boşluğun içinden eşit aralıklı kareler.
    Boşlukta sahne kesimi varsa boşluk kareleri son kesimden sonraki parçadan (yeterince uzunsa) alınır."""
    start, end = gap["start"], gap["end"]
    g_start = start
    if gap.get("scene_cuts"):
        cut = gap["scene_cuts"][-1]
        if end - cut >= MIN_SHOT:
            g_start = cut
        else:
            end = cut
    if not gap.get("lookback", True):  # uzun boşluğun sonraki parçası: önceki çekime bakma
        n_gap, n_before = n_gap + n_before, 0
    b_start = max(0.0, start - LOOKBACK)
    times = [("önce", b_start + (start - b_start) * (k + 0.5) / n_before) for k in range(n_before)]
    times += [("boşluk", g_start + (end - g_start) * (k + 0.5) / n_gap) for k in range(n_gap)]
    return times


def sample_frames(video: str | Path, gap: dict, out_dir: str | Path, n_before: int = 2, n_gap: int = 2) -> list[tuple[str, Path]]:
    """Kareleri diske çıkarır (zamana göre adlandırılır, tekrar kullanılabilir). (etiket, yol) listesi döndürür."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for label, t in frame_times(gap, n_before, n_gap):
        out = out_dir / f"t{t:08.2f}.jpg"
        if not out.exists():
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
                 "-frames:v", "1", "-vf", f"scale={FRAME_WIDTH}:-2", "-q:v", "3", str(out)],
                check=True,
            )
        frames.append((label, out))
    return frames


def _user_prompt(gap: dict, frames: list[tuple[str, Path]], max_syl: int, context: bool) -> str:
    n_before = sum(lbl == "önce" for lbl, _ in frames)
    if n_before:
        parts = [f"{len(frames)} kare zaman sırasıyla veriliyor. İlk {n_before} kare önceki replik söylenirken, "
                 f"kalanlar {gap['duration']:.1f} sn'lik diyalog boşluğu sırasında alındı."]
    else:
        parts = [f"{len(frames)} kare, uzun bir diyalogsuz bölümün yeni bir çekiminden ({gap['duration']:.1f} sn) "
                 "zaman sırasıyla alındı. Önceki betimleme bir önceki çekimi anlattı; yalnız bu çekimde olanı anlat."]
    if gap.get("scene_cuts"):
        parts.append("Boşlukta sahne geçişi var; son kareler yeni sahneyi gösteriyor.")
    if context:
        if gap.get("prev"):
            parts.append(f'Önceki replik: "{gap["prev"]["text"]}"')
        if gap.get("next"):
            parts.append(f'Sonraki replik: "{gap["next"]["text"]}"')
    parts.append(f"Hece sınırı: en fazla {max_syl} hece. Bu boşluk için sesli betimleme yaz.")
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


def describe_gap(frames: list[tuple[str, Path]], gap: dict, provider: str, model: str | None = None,
                 context: bool = True, max_syl: int | None = None) -> dict:
    max_syl = max_syl or gap["capacity_syl_fast"]
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(gap, frames, max_syl, context)},
    ]
    raw = chat(provider, messages, model=model, images=[p for _, p in frames], max_tokens=2048)
    parsed = _parse_json(raw) or {}
    desc = (parsed.get("betimleme") or "").strip()
    syl = count_syllables(desc)
    return {
        "betimleme": desc,
        "onemli_an": parsed.get("onemli_an", ""),
        "syllables": syl,
        "fits": syl <= max_syl,
        "raw": None if desc else raw,
    }

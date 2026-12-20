"""Taban sahne betimleme: boşluk ve öncesindeki karelerden VLM ile Türkçe sesli betimleme (M1'siz)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tvacc.gaps import count_syllables
from tvacc.llm import chat, parse_json
from tvacc.media import extract_frame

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
    return [(label, extract_frame(video, t, out_dir / f"t{t:08.2f}.jpg", FRAME_WIDTH, quality=3))
            for label, t in frame_times(gap, n_before, n_gap)]


FACE_WINDOW = 0.5  # kareye ±bu kadar sn yakın yüz tespitleri kullanılır
MARK_COLORS = [("kırmızı", (230, 30, 30)), ("mavi", (30, 90, 230)), ("yeşil", (20, 160, 60)),
               ("turuncu", (255, 140, 0)), ("mor", (150, 50, 200)), ("camgöbeği", (0, 170, 190))]
MARK_RULE = ("\n- Karede renkli kutuyla işaretli kişilerin adı verilecek; bu kişileri betimlemede KENDİ ADIYLA an "
             "(bu kural 'Karakter adı kullanma' kuralının yerine geçer). Kutusuz kişileri görünüşle tanımla; ad uydurma.")
_FONT = "C:/Windows/Fonts/arial.ttf"  # shortcut: Windows yolu sabit, başka platformda font yolu parametreleştirilmeli


def faces_near(dets: list[dict], t: float, window: float = FACE_WINDOW) -> list[dict]:
    """t'ye ±window içindeki adlı yüzler; aynı ad için en yakın zamanlı olan. 'Belirsiz' ve kümesizler atılır
    (adsız kutu modeli yanlış adlandırmaya iter; kutusuz kişi görünüşle anılır)."""
    best: dict[str, dict] = {}
    for d in dets:
        if d.get("cluster", -1) < 0 or d["name"] == "Belirsiz" or abs(d["t"] - t) > window:
            continue
        if d["name"] not in best or abs(d["t"] - t) < abs(best[d["name"]]["t"] - t):
            best[d["name"]] = d
    return sorted(best.values(), key=lambda d: d["bbox"][0])  # soldan sağa


def mark_frame(src: Path, dst: Path, faces: list[dict], scale: float, order: list[str] | None = None) -> list[tuple[str, str]]:
    """Kutu + ad etiketini çizer (bbox özgün çözünürlükte; scale = kare genişliği / video genişliği).
    order: ad -> renk sırası (kareler arası aynı ad aynı renk). [(ad, renk adı)] döndürür."""
    img = Image.open(src).convert("RGB")
    draw, font, legend = ImageDraw.Draw(img), ImageFont.truetype(_FONT, 18), []
    order = order or [f["name"] for f in faces]
    for f in faces:
        cname, rgb = MARK_COLORS[order.index(f["name"]) % len(MARK_COLORS)]
        x0, y0, x1, y1 = (v * scale for v in f["bbox"])
        draw.rectangle([x0, y0, x1, y1], outline=rgb, width=3)
        tw = draw.textlength(f["name"], font=font)
        ty = max(0, y0 - 24)
        draw.rectangle([x0, ty, x0 + tw + 8, ty + 24], fill=rgb)
        draw.text((x0 + 4, ty + 2), f["name"], fill="white", font=font)
        legend.append((f["name"], cname))
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, quality=92)
    return legend


def mark_frames(frames: list[tuple[str, Path]], times: list[float], dets: list[dict], scale: float,
                out_dir: Path) -> tuple[list[tuple[str, Path]], list[tuple[str, str]]]:
    """Kareleri işaretler; (işaretli kareler, ad-renk açıklaması [tekrarsız]) döndürür."""
    out, legend = [], {}
    near = [faces_near(dets, t) for t in times]
    order = sorted({f["name"] for fs in near for f in fs})
    for (lbl, p), fs in zip(frames, near):
        leg = mark_frame(p, out_dir / p.name, fs, scale, order)
        legend.update(leg)
        out.append((lbl, out_dir / p.name))
    return out, list(legend.items())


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


def describe_gap(frames: list[tuple[str, Path]], gap: dict, provider: str, model: str | None = None,
                 context: bool = True, max_syl: int | None = None, legend: list[tuple[str, str]] | None = None) -> dict:
    """legend (ad, renk) verilirse kareler işaretlidir: istem adları kullanmayı ister. None = eski davranış."""
    max_syl = max_syl or gap["capacity_syl_fast"]
    system, user = SYSTEM_PROMPT, _user_prompt(gap, frames, max_syl, context)
    if legend:
        system += MARK_RULE
        user += "\nKarede kutuyla işaretli kişiler: " + ", ".join(f"{n} ({c})" for n, c in legend) + ". Betimlemede bu adları kullan."
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    raw = chat(provider, messages, model=model, images=[p for _, p in frames], max_tokens=2048)
    parsed = parse_json(raw) or {}
    desc = (parsed.get("betimleme") or "").strip()
    syl = count_syllables(desc)
    return {
        "betimleme": desc,
        "onemli_an": parsed.get("onemli_an", ""),
        "syllables": syl,
        "fits": syl <= max_syl,
        "raw": None if desc else raw,
    }

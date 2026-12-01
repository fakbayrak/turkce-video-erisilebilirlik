"""Betimleme değerlendirmesi: referans olay yakalama (LLM hakem) ve halüsinasyon (VLM hakem, karelerle)."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from tvacc.llm import CACHE_DIR, _image_part, chat, parse_json
from tvacc.media import extract_frame

FRAME_WIDTH = 512
LOOKBACK_MAX = 20.0  # betimleme, önceki betimlemeden beri olanları anlatabilir; en çok bu kadar geriye bakılır
MAX_FRAMES = 12

RECALL_PROMPT = """Sen sesli betimleme değerlendiricisisin. Bir video klibi için referans olay listesi ve sistemin ürettiği betimlemeler verilecek.
Her referans olay için betimlemelerde anlatılıp anlatılmadığına karar ver:
- "tam": olayın özü (kim, ne yapıyor) anlatılmış; ifade farklı olabilir.
- "kismi": olayın bir kısmı anlatılmış ya da çok belirsiz.
- "yok": anlatılmamış.
Kişi tanımlarındaki küçük farkları (ör. "adam" / "erkek") sorun etme. Yanıtı yalnız JSON ver:
{"olaylar": [{"id": "E1", "durum": "tam|kismi|yok", "betimleme_id": numara ya da null, "gerekce": "kısa"}]}"""

HALLUC_PROMPT = """Sen sesli betimleme doğrulayıcısısın. Bir betimleme cümlesi ve o zaman aralığından zaman damgalı kareler verilecek.
Betimlemeyi tek tek iddialara ayır (kişi, özellik, eylem, nesne, yer) ve her iddiayı karelere göre değerlendir:
- "destekleniyor": karelerde açıkça görülüyor.
- "celisiyor": karelerle çelişiyor ya da karelerde hiç yok (uydurma kişi, yanlış özellik, olmayan eylem).
- "dogrulanamaz": kareler arasında kalmış olabilir, karar verilemiyor.
Yanıtı yalnız JSON ver: {"iddialar": [{"iddia": "...", "durum": "destekleniyor|celisiyor|dogrulanamaz", "aciklama": "kısa"}]}"""


CLAUDE_MODEL = "sonnet"
CLAUDE_TIMEOUT = 300  # sn; tek ızgara çağrısı ~9 sn sürüyor


def _claude(prompt_text: str, image_path: Path | None = None) -> str:
    """Claude Code başsız modu (abonelik, sonnet). Önbellekli; boş/ayrıştırılamayan yanıt yazılmaz, bir kez yeniden denenir."""
    h = hashlib.sha256(prompt_text.encode("utf-8"))
    if image_path:
        h.update(hashlib.sha256(Path(image_path).read_bytes()).digest())
    h.update(b"claude-sonnet")
    cache = CACHE_DIR / f"claude_{h.hexdigest()}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))["result"]
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("claude komutu bulunamadı (Claude Code kurulu ve PATH'te olmalı)")
    cmd = [exe, "-p", "--output-format", "json", "--model", CLAUDE_MODEL, "--allowedTools", "Read"]
    why = ""
    for _ in range(2):
        try:
            p = subprocess.run(cmd, input=prompt_text, capture_output=True, text=True, encoding="utf-8",
                               timeout=CLAUDE_TIMEOUT, cwd=Path(image_path).parent if image_path else None)
        except subprocess.TimeoutExpired:
            why = f"zaman aşımı ({CLAUDE_TIMEOUT} sn)"
            continue
        try:
            result = json.loads(p.stdout).get("result") or ""
        except ValueError:
            result = ""
        if parse_json(result):
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"result": result}, ensure_ascii=False), encoding="utf-8")
            return result
        why = (result or p.stderr or p.stdout or f"çıkış {p.returncode}").strip()[:200]
    # sessizce boş dönmek puanı bozar (iddiasız betimleme): neden yazılır, çağıran boş yanıtı ayrı sayar
    print(f"UYARI: claude hakemi yanıt vermedi: {why}")
    return ""


def _grid(frames: list[tuple[float, Path]], out: Path, cols: int = 4, w: int = 320) -> Path:
    """Kareleri zaman damgalı tek ızgara JPEG'inde birleştirir."""
    tiles = []
    for t, p in frames:
        im = Image.open(p).convert("RGB")
        im = im.resize((w, round(im.height * w / im.width)))
        ImageDraw.Draw(im).text((4, 4), f"t={t:.1f}", fill="yellow", stroke_width=2, stroke_fill="black")
        tiles.append(im)
    h = max(i.height for i in tiles)
    rows = -(-len(tiles) // cols)
    g = Image.new("RGB", (cols * w, rows * h))
    for k, im in enumerate(tiles):
        g.paste(im, ((k % cols) * w, (k // cols) * h))
    out.parent.mkdir(parents=True, exist_ok=True)
    g.save(out, quality=88)
    return out


def event_recall(events: list[dict], ads: list[dict], provider: str = "claude", model: str | None = None) -> dict:
    ref = "\n".join(f'{e["id"]}' + (f' [t={e["t"]:.0f} sn]' if "t" in e else "") + f': {e["text"]}' for e in events)
    hyp = "\n".join(f'{a["id"]} [t={a["at"]:.1f} sn]: {a["text"]}' for a in ads)
    body = f"Referans olaylar:\n{ref}\n\nBetimlemeler:\n{hyp}"
    if provider == "claude":
        raw = _claude(f"{RECALL_PROMPT}\n\n{body}")
    else:
        raw = chat(provider, [{"role": "system", "content": RECALL_PROMPT}, {"role": "user", "content": body}],
                   model=model, json_mode=True)
    items = (parse_json(raw) or {}).get("olaylar", [])
    weight = {"tam": 1.0, "kismi": 0.5}
    def norm(x) -> str:  # hakem "e1", " E1" ya da 1/"1" döndürebilir
        return str(x).strip().upper()

    valid = {norm(e["id"]): e["id"] for e in events}
    got: dict = {}
    for i in items:  # yalnız referans kimlikleri; tekrarda en yüksek ağırlık
        if isinstance(i, dict) and norm(i.get("id")) in valid:
            k = valid[norm(i.get("id"))]
            got[k] = max(got.get(k, 0.0), weight.get(i.get("durum"), 0.0))
    score = sum(got.values()) / max(1, len(events))
    high = [e["id"] for e in events if e.get("importance") == "yuksek"]
    res = {"score": round(score, 3), "items": items}
    if high:  # yalnız önemli olaylar üzerinden yakalama
        res["score_high"] = round(sum(got.get(i, 0.0) for i in high) / len(high), 3)
    return res


def _frames(video: str | Path, t0: float, t1: float, out_dir: Path) -> list[tuple[float, Path]]:
    n = max(2, min(MAX_FRAMES, int(t1 - t0) + 1))
    res = []
    for k in range(n):
        t = t0 + (t1 - t0) * (k + 0.5) / n
        res.append((t, extract_frame(video, t, out_dir / f"e{t:08.2f}.jpg", FRAME_WIDTH, quality=4)))
    return res


def hallucination(video: str | Path, ads: list[dict], frame_dir: Path, provider: str = "claude",
                  model: str | None = None) -> dict:
    results, prev_end = [], 0.0
    for a in ads:
        # betimleme boşluğun başında okunur ama boşluğun sonuna kadar olanı anlatabilir: pencere boşluk sonunda kapanır
        end = a["at"] + max(a["duration"], a.get("available", 0.0))
        t0 = max(prev_end, a["at"] - LOOKBACK_MAX)
        if a.get("event_times"):  # iki aşamalı hat: betimlenen olay daha önce olmuş olabilir (devreden olay)
            t0 = min(t0, max(0.0, min(a["event_times"]) - 1.0))
        frames = _frames(video, t0, end, frame_dir)
        if provider == "claude":
            grid = _grid(frames, frame_dir / f"judge_{a['id']}_{t0:.1f}_{end:.1f}.jpg").resolve()
            raw = _claude(f'{HALLUC_PROMPT}\n\nBetimleme: "{a["text"]}"\nKareler ({t0:.1f}-{end:.1f} sn) zaman '
                          f'damgalı ızgara olarak tek dosyada, her karenin sol üstünde t değeri yazıyor. '
                          f'Bu dosyayı Read ile aç: {grid}', grid)
        else:
            content = [{"type": "text", "text": f'Betimleme: "{a["text"]}"\nKareler ({t0:.1f}-{end:.1f} sn):'}]
            for t, p in frames:
                content += [{"type": "text", "text": f"t={t:.1f} sn"}, _image_part(p)]
            raw = chat(provider, [{"role": "system", "content": HALLUC_PROMPT}, {"role": "user", "content": content}],
                       model=model, json_mode=True)
        claims = (parse_json(raw) or {}).get("iddialar", [])
        results.append({"id": a["id"], "text": a["text"], "window": [round(t0, 2), round(end, 2)], "claims": claims})
        prev_end = end
    flat = [c for r in results for c in r["claims"]]
    sup = sum(c.get("durum") == "destekleniyor" for c in flat)
    con = sum(c.get("durum") == "celisiyor" for c in flat)
    return {"precision": round(sup / max(1, sup + con), 3), "supported": sup, "contradicted": con,
            "unverifiable": len(flat) - sup - con, "failed": sum(not r["claims"] for r in results), "items": results}


def overlap(ads: list[dict], vad: list[list[float]]) -> list[dict]:
    out = []
    for a in ads:
        s0, s1 = a["at"], a["at"] + a["duration"]
        ov = sum(max(0.0, min(s1, e) - max(s0, s)) for s, e in vad)
        if ov > 0.05:
            out.append({"id": a["id"], "seconds": round(ov, 2)})
    return out


def load_ads(path: str | Path) -> list[dict]:
    """render_ad.py çıktısından (data/processed/*.json) yalnız yerleşen betimlemeler."""
    return [c for c in json.loads(Path(path).read_text(encoding="utf-8")) if c.get("placed")]

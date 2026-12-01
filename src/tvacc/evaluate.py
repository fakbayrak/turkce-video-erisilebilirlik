"""Betimleme değerlendirmesi: referans olay yakalama (LLM hakem) ve halüsinasyon (VLM hakem, karelerle)."""
from __future__ import annotations

import json
from pathlib import Path

from tvacc.llm import _image_part, chat, parse_json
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


def event_recall(events: list[dict], ads: list[dict], provider: str = "qwen", model: str | None = None) -> dict:
    ref = "\n".join(f'{e["id"]}' + (f' [t={e["t"]:.0f} sn]' if "t" in e else "") + f': {e["text"]}' for e in events)
    hyp = "\n".join(f'{a["id"]} [t={a["at"]:.1f} sn]: {a["text"]}' for a in ads)
    raw = chat(provider, [{"role": "system", "content": RECALL_PROMPT},
                          {"role": "user", "content": f"Referans olaylar:\n{ref}\n\nBetimlemeler:\n{hyp}"}],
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


def hallucination(video: str | Path, ads: list[dict], frame_dir: Path, provider: str = "qwen",
                  model: str | None = None) -> dict:
    results, prev_end = [], 0.0
    for a in ads:
        # betimleme boşluğun başında okunur ama boşluğun sonuna kadar olanı anlatabilir: pencere boşluk sonunda kapanır
        end = a["at"] + max(a["duration"], a.get("available", 0.0))
        t0 = max(prev_end, a["at"] - LOOKBACK_MAX)
        if a.get("event_times"):  # iki aşamalı hat: betimlenen olay daha önce olmuş olabilir (devreden olay)
            t0 = min(t0, max(0.0, min(a["event_times"]) - 1.0))
        content = [{"type": "text", "text": f'Betimleme: "{a["text"]}"\nKareler ({t0:.1f}-{end:.1f} sn):'}]
        for t, p in _frames(video, t0, end, frame_dir):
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
            "unverifiable": len(flat) - sup - con, "items": results}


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

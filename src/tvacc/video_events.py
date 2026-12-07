"""Deney: olay günlüğünü kare yerine VİDEO parçasından üret (Vertex yerel generateContent)."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

import requests

from tvacc.gaps import video_duration
from tvacc.llm import parse_json
from tvacc.two_stage import EVENTS_PROMPT, _dialogue, drop_heard_subtitles

PROJECT, LOCATION = "gen-lang-client-0931051363", "global"
MODEL = "gemini-3.1-pro-preview"
CHUNK = 45.0
CACHE = Path("data/interim/llm_cache/video")
URL = (f"https://aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{LOCATION}"
       f"/publishers/google/models/{MODEL}:generateContent")

PROMPT = EVENTS_PROMPT.replace("Sana bir filmin ardışık, zaman damgalı kareleri", "Sana bir filmin kısa bir video parçası").replace(
    "- Zamanları kare damgalarından ver (sn).",
    "- Hikâyeyi değiştiren olaylar öncelikli: suç, şiddet, silah (bıçak vb.), polis/tutuklama, mekân ve yükseklik "
    "(tepe, hücre, karanlık oda), kim kime ne veriyor, kim kendi başına yiyor/yapıyor. Farklı kişileri birleştirme.\n"
    "- Zamanları parça başından itibaren saniye olarak ver (0 = parçanın ilk anı).")

DENSE = PROMPT + (
    "\n- Her olay en çok ~5 sn kapsasın; uzun ve yavaş sahneyi ardışık küçük olaylara böl (bakış, el hareketi, giriş-çıkış, nesne). "
    "Önceki parçanın kişi listesini koru, yeni kişi eklersen yeni kimlik ver.\n"
    "- \"Çekim değişiyor\", \"kamera açısı\" gibi film terimi yazma.")

ONEM = (
    "\n- Her olaya \"onem\" ver: \"kritik\" ya da \"normal\". Kritik = hikâyeyi değiştiren: suç/şiddet/silah, polis/tutuklama/kelepçe, "
    "biri bir şeyi birine veriyor/alıyor, ilişkiyi gösteren an (sarılma, öpme, hitap), mekân/yükseklik gibi sahneyi tanımlayan bilgi, "
    "karakterin önemli duygusal tepkisi. Kritik olayda ayırt edici ayrıntıyı açıkça yaz (kelepçe, bıçak, kimin kime ne verdiği). "
    "Kritik az olsun; bakış, bekleme, yürüme gibi olaylar normal.\n"
    'Şema: {"t": 12.0, "t_bitis": 15.0, "olay": "...", "kisiler": ["K1"], "onem": "kritik"}')
DENSE_O = DENSE + ONEM


def _token() -> str:
    return subprocess.run("gcloud auth application-default print-access-token", shell=True,
                          capture_output=True, text=True, check=True).stdout.strip()


def _call(mp4: Path, text: str, prompt: str = PROMPT) -> tuple[str, dict]:
    key = hashlib.sha256(mp4.read_bytes() + text.encode() + prompt.encode() + MODEL.encode()).hexdigest()
    f = CACHE / f"{key}.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        return d["text"], d["usage"]
    try:
        import truststore; truststore.inject_into_ssl()
    except ImportError:
        pass
    body = {"systemInstruction": {"parts": [{"text": prompt}]},
            "contents": [{"role": "user", "parts": [
                {"inlineData": {"mimeType": "video/mp4", "data": base64.b64encode(mp4.read_bytes()).decode()},
                 "videoMetadata": {"fps": 2}},
                {"text": text}]}],
            "generationConfig": {"maxOutputTokens": 32768, "temperature": 0.2}}
    r = requests.post(URL, json=body, headers={"Authorization": f"Bearer {_token()}"}, timeout=600)
    r.raise_for_status()
    j = r.json()
    out = "".join(p.get("text", "") for p in j["candidates"][0]["content"].get("parts", []) if not p.get("thought"))
    if j["candidates"][0].get("finishReason") != "STOP":
        raise RuntimeError(f"yarım yanıt: {j['candidates'][0].get('finishReason')}")  # önbelleğe yazılmaz
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"text": out, "usage": j.get("usageMetadata", {})}, ensure_ascii=False), encoding="utf-8")
    return out, j.get("usageMetadata", {})


def video_event_log(video: str | Path, segments: list[dict], work_dir: Path, dense: bool = False, onem: bool = False) -> dict:
    work_dir.mkdir(parents=True, exist_ok=True)
    dur, people, events, usage, t0 = video_duration(video), {}, [], [], 0.0
    while t0 < dur:
        t1 = min(dur, t0 + CHUNK)
        mp4 = work_dir / f"c{int(t0):04d}.mp4"
        if not mp4.exists():  # 480p: token ve yükleme küçük
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t0), "-t", str(t1 - t0), "-i", str(video),
                            "-vf", "scale=-2:480", "-c:v", "libx264", "-crf", "28", "-c:a", "aac", "-b:a", "64k", str(mp4)], check=True)
        text = (f"Bu parça filmin {t0:.0f}-{t1:.0f}. saniyeleri; zamanları parça başından (0) say.\n"
                f"Şimdiye kadar görülen kişiler: {json.dumps(people, ensure_ascii=False) if people else 'yok'} "
                f"(aynı kişiyse aynı kimliği kullan)\nBu aralıktaki diyalog (mutlak zaman):\n{_dialogue(segments, t0, t1)}")
        raw, u = _call(mp4, text, DENSE_O if onem else DENSE if dense else PROMPT)
        usage.append(u)
        p = parse_json(raw) or {}
        people.update(p.get("kisiler", {}))
        for e in p.get("olaylar", []):
            if isinstance(e, dict) and "t" in e and ("olay" in e or "yazi" in e):
                e["t"] = round(e["t"] + t0, 1)
                if "t_bitis" in e:
                    e["t_bitis"] = round(e["t_bitis"] + t0, 1)
                events.append(e)
        t0 = t1
    events.sort(key=lambda e: e["t"])
    return {"kisiler": people, "olaylar": drop_heard_subtitles(events, segments), "usage": usage}

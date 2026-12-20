"""Uçtan uca çok kipli AD (#46): video+sesi tek modele ver, zaman damgalı Türkçe betimleme al.

Modeller: Vertex Gemini (google-genai SDK, satır içi video), Qwen-Omni (DashScope OpenAI uyumlu `video_url`, stream).
İstem tüm modellerde ve iki koşulda aynıdır (SYSTEM); koşula göre yalnız kullanıcı mesajı değişir.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import subprocess
import time
from pathlib import Path

from tvacc.gaps import capacity, count_syllables
from tvacc.llm import ROOT, _client  # truststore + .env + Qwen anahtar okuma burada

E2E = ROOT / "data" / "interim" / "e2e"
CACHE = E2E / "_cache"
TMP = E2E / "_tmp"
VERTEX = {"project": "gen-lang-client-0931051363", "location": "global"}
MAX_RETRY = 2  # ilk deneme + 2 yeniden deneme
QWEN_CHUNK = 150.0  # qwen3-omni-flash video sınırı (sn)
QWEN_B64_MAX = 7_000_000  # DashScope base64 sınırı 10 MB; base64 %33 şişirir

# USD / 1M token (docs/arastirma/2026-12-20-uctan-uca-cok-kipli.md). (video/metin girdi, ses girdi, çıktı)
PRICES = {
    "gemini-3.1-pro-preview": (2.00, 2.00, 12.00),
    "gemini-3.8-flash": (0.75, 0.75, 3.75),
    "qwen3.5-omni-plus": (1.40, 11.00, 8.30),
    "qwen3-omni-flash": (0.78, 3.81, 3.06),
}
BUDGET = {"gemini": 5.0, "qwen": 10.0}  # USD, kullanıcı onayı
MODELS = {"gemini-3.1-pro": "gemini-3.1-pro-preview", "gemini-3.8-flash": "gemini-3.8-flash",
          "qwen3.5-omni-plus": "qwen3.5-omni-plus", "qwen3-omni-flash": "qwen3-omni-flash"}


def provider_of(model: str) -> str:
    return "gemini" if model.startswith("gemini") else "qwen"


# --- istem -----------------------------------------------------------------------------------------------------
# two_stage.WRITE_PROMPT'taki AD üslup kuralları (şimdiki zaman, kısa, diyaloğu tekrarlama...) kopyalanıp video girdisine uyarlandı.
SYSTEM = """Sen Türkçe sesli betimleme (AD) yazarısın. Görme engelli izleyici diyaloğu duyuyor ama görüntüyü göremiyor; videoyu görüp dinler, diyalog aralarına okunacak betimlemeyi yazarsın.
- Betimleme yalnız konuşmanın (diyalog, anlatıcı) olmadığı sessiz aralıklara konur; konuşmanın üstüne binmez. Hikâyeyi izlemek için bilinmesi gerekeni anlat: kim, nerede, ne yapıyor.
- Hikâyeyi değiştiren eylemi (suç, şiddet, polis, bir şeyi alıp verme, mekân değişimi) küçük hareketlere tercih et; saniyelik ayrıntıyı ve yüz ifadesi/bakış gibi küçük hareketleri yalnız gerekiyorsa yaz.
- Her betimleme 1, en çok 2 kısa cümle olsun. Hece sınırı verilmişse aşma (hece = ünlü sayısı); LLM olarak heceyi sayıp uyduğundan emin ol.
- Her cümlenin öznesi açık olsun: "Biri", öznesiz "Bıçaklayıp kaçıyor" yok; kişiyi görünüşüyle ya da ilişkisiyle an ("siyah ceketli adam", "babası"). Görmediğin bilgiyi ekleme.
- Daha önce okunan betimlemelerde anlatılan olayı tekrarlama; konuşmayı alıntılama, diyalogda söyleneni tekrarlama. Yeni bir şey yoksa betimleme yazma.
- İlişkiyi diyalogdaki hitaptan çıkar ("Baba!" diyen çocuk -> "babası", "oğlu"); kişiyi ilk anışta kısaca tanıt, sonra kısalt. Adı yalnız diyalogda ya da ekranda geçiyorsa kullan, uydurma.
- Ekrandaki yazıyı yalnız hikâyeyi taşıyorsa (yer adı, anlamlı mesaj) oku; plaka, reklam, marka gibi katkısızları atla.
- Doğal Türkçe, şimdiki zaman; film terimi (kamera, kadraj, çekim) kullanma.
Yanıtı yalnız JSON dizisi olarak ver, başka metin ekleme."""


def build_user(cond: str, gaps: list[dict] | None = None, window: tuple[float, float] | None = None,
               prev: list[dict] | None = None) -> str:
    """Kullanıcı mesajının metni. `window`: videonun klip saatindeki (başlangıç, bitiş) — parça gönderiliyorsa."""
    parts = []
    if window:
        parts.append(f"Bu video, uzun bir klibin {window[0]:.0f}-{window[1]:.0f}. saniyeleri arasındaki parçadır; "
                     f"zamanları BU PARÇANIN içinde, 0'dan başlayan saniye olarak ver.")
    if prev:
        parts.append("Önceki parçada yazılan betimlemeler (tekrarlama):\n" + "\n".join(f"- {p['text']}" for p in prev[-6:]))
    if cond == "serbest":
        parts.append('Diyalog aralarına sığan, diyalogla çakışmayan, zaman damgalı Türkçe sesli betimleme yaz. '
                     'Yanıt: JSON dizisi [{"start": saniye, "end": saniye, "text": "..."}]; zamanlar videonun saniyesidir.')
    else:
        lines = "\n".join(f'- gap_id {g["id"]}: {g["start"]:.2f}-{g["end"]:.2f} sn, en çok {g["limit"]} hece' for g in gaps or [])
        parts.append("Aşağıda diyalogsuz boşluklar ve her birinin hece sınırı var. Her boşluk için EN FAZLA BİR betimleme yaz "
                     "(yazacak önemli bir şey yoksa o boşluğu atla); metin hece sınırını aşmasın.\n" + lines +
                     '\nYanıt: JSON dizisi [{"gap_id": sayı, "text": "..."}]')
    return "\n\n".join(parts)


def gap_limits(gaps: list[dict]) -> list[dict]:
    """Boşluk listesi + hece sınırı: two_stage.target_syl(capacity(süre, "eleven")) ile aynı hesap (iki aşamalı hattaki hedef)."""
    from tvacc.two_stage import target_syl
    return [{"id": g["id"], "start": g["start"], "end": g["end"], "limit": target_syl(capacity(g["duration"], "eleven"))}
            for g in gaps]


# --- yanıt ayrıştırma ------------------------------------------------------------------------------------------
def _sec(v) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        p = v.strip().replace(",", ".").split(":")
        try:
            return sum(float(x) * 60 ** i for i, x in enumerate(reversed(p)))
        except ValueError:
            return None
    return None


def parse_items(text: str, cond: str) -> tuple[list[dict], int]:
    """(geçerli öğeler, atılan öğe sayısı). Dizi bulunamazsa ([], 1)."""
    text = re.sub(r"```(?:json)?", "", text or "")
    data = None
    for m in re.finditer(r"[\[{]", text):
        try:
            data, _ = json.JSONDecoder().raw_decode(text, m.start())
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):  # {"betimlemeler": [...]} sarmalayıcısı
            data = next((v for v in data.values() if isinstance(v, list)), None)
        if isinstance(data, list):
            break
        data = None
    if data is None:
        return [], 1
    out, bad = [], 0
    for it in data:
        if not isinstance(it, dict) or not str(it.get("text") or "").strip():
            bad += 1
            continue
        t = str(it["text"]).strip()
        if cond == "serbest":
            s, e = _sec(it.get("start")), _sec(it.get("end"))
            if s is None or e is None or e < s:
                bad += 1
                continue
            out.append({"start": s, "end": e, "text": t})
        else:
            try:
                out.append({"gap_id": int(it["gap_id"]), "text": t})
            except (KeyError, TypeError, ValueError):
                bad += 1
    return out, bad


def shift(items: list[dict], offset: float) -> list[dict]:
    return [{**it, "start": round(it["start"] + offset, 3), "end": round(it["end"] + offset, 3)} if "start" in it else it
            for it in items]


# --- parçalama ve kodlama --------------------------------------------------------------------------------------
def chunk_plan(duration: float, max_len: float = QWEN_CHUNK) -> list[tuple[float, float]]:
    """Süreyi en az sayıda eşit parçaya böl (her biri <= max_len)."""
    n = max(1, math.ceil(duration / max_len - 1e-9))
    step = duration / n
    return [(round(i * step, 3), round(min(duration, (i + 1) * step), 3)) for i in range(n)]


def chunk_gaps(gaps: list[dict], start: float, end: float) -> list[dict]:
    """Başlangıcı parçada olan boşluklar, parça saatine kaydırılmış, bitişi parça sonuna kırpılmış.
    shortcut: parçayı aşan boşluğun hece sınırı yeniden hesaplanmaz, parça sınırı bölmesi nadir; sorun olursa sınır sürekli yeniden hesaplanmalı."""
    return [{**g, "start": round(g["start"] - start, 3), "end": round(min(g["end"], end) - start, 3)}
            for g in gaps if start <= g["start"] < end]


def video_info(clip: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"data/raw/{clip}.mp4"],
                         capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return float(out.strip())


def encode_small(clip: str, start: float, end: float, out_name: str) -> Path:
    """Qwen için H.264+AAC, base64 sınırına sığacak bit hızında (göreli yol: ASCII olmayan mutlak yol ffmpeg'e verilmez)."""
    dur = end - start
    vkbps = max(60, int(QWEN_B64_MAX * 8 / dur / 1000) - 56)
    rel = Path("data/interim/e2e/_tmp") / out_name
    (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", f"data/raw/{clip}.mp4",
                    "-vf", "scale=-2:360,fps=10", "-c:v", "libx264", "-b:v", f"{vkbps}k", "-maxrate", f"{vkbps}k",
                    "-bufsize", f"{2 * vkbps}k", "-c:a", "aac", "-b:a", "48k", "-ac", "1", str(rel)],
                   check=True, cwd=ROOT)
    return ROOT / rel


# --- maliyet ve önbellek ---------------------------------------------------------------------------------------
def cost_usd(model: str, in_tok: int, out_tok: int, audio_tok: int = 0) -> float:
    pv, pa, po = PRICES[model]
    return ((in_tok - audio_tok) * pv + audio_tok * pa + out_tok * po) / 1e6


def _key(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def spent(provider: str) -> float:
    """Önbellekteki tüm çağrıların toplam maliyeti (sağlayıcı bazında): bütçe korkuluğu."""
    tot = 0.0
    for f in CACHE.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        if provider_of(d["model"]) == provider:
            tot += d["cost_usd"]
    return tot


# --- model çağrıları -------------------------------------------------------------------------------------------
def _call_gemini(model: str, video: bytes, user: str) -> dict:
    from google import genai
    from google.genai import types
    cl = genai.Client(vertexai=True, **VERTEX)
    r = cl.models.generate_content(
        model=model,
        contents=[types.Part.from_bytes(data=video, mime_type="video/mp4"), user],
        config=types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.0, max_output_tokens=32768,
                                           response_mime_type="application/json"))
    u = r.usage_metadata
    audio = sum(d.token_count or 0 for d in (u.prompt_tokens_details or []) if str(d.modality).endswith("AUDIO"))
    out = (u.candidates_token_count or 0) + (u.thoughts_token_count or 0)
    return {"text": r.text or "", "in": u.prompt_token_count or 0, "out": out, "audio": audio,
            "thoughts": u.thoughts_token_count or 0}


def _call_qwen(model: str, video: bytes, user: str) -> dict:
    url = "data:video/mp4;base64," + base64.b64encode(video).decode()
    stream = _client("qwen").with_options(max_retries=0, timeout=600).chat.completions.create(
        model=model, temperature=0.0, stream=True, stream_options={"include_usage": True}, modalities=["text"],
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": [{"type": "video_url", "video_url": {"url": url}},
                                               {"type": "text", "text": user}]}])
    text, usage = [], None
    for ch in stream:
        if ch.choices and ch.choices[0].delta.content:
            text.append(ch.choices[0].delta.content)
        if getattr(ch, "usage", None):
            usage = ch.usage
    det = getattr(usage, "prompt_tokens_details", None)
    return {"text": "".join(text), "in": getattr(usage, "prompt_tokens", 0), "out": getattr(usage, "completion_tokens", 0),
            "audio": getattr(det, "audio_tokens", 0) or 0,
            "details": det.model_dump() if hasattr(det, "model_dump") else None}


def generate(model: str, video: Path, user: str, tag: str, use_cache: bool = True) -> dict:
    """Tek çağrı: önbellek -> bütçe korkuluğu -> çağrı (en çok MAX_RETRY yeniden deneme). {"text","in","out","cost_usd",...}."""
    data = video.read_bytes()
    key = _key(model, SYSTEM, user, hashlib.sha256(data).hexdigest())
    cf = CACHE / f"{key}.json"
    if use_cache and cf.exists():
        return {**json.loads(cf.read_text(encoding="utf-8")), "cached": True}
    prov = provider_of(model)
    if spent(prov) >= BUDGET[prov]:
        raise RuntimeError(f"{prov} bütçesi doldu ({BUDGET[prov]} $)")
    call = _call_gemini if prov == "gemini" else _call_qwen
    for attempt in range(MAX_RETRY + 1):
        try:
            res = call(model, data, user)
            break
        except Exception as e:  # noqa: BLE001 — sağlayıcıya özgü çok sayıda hata türü; mesaj yazılır, anahtar yazılmaz
            print(f"  {model} {tag} deneme {attempt + 1} başarısız: {type(e).__name__}: {str(e)[:200]}")
            if attempt == MAX_RETRY:
                raise
            time.sleep(15 * (attempt + 1))
    res.update(model=model, tag=tag, cost_usd=round(cost_usd(model, res["in"], res["out"], res["audio"]), 5),
               secs=None)
    if res["text"].strip():  # boş yanıt önbelleğe yazılmaz (yeniden denenebilsin)
        CACHE.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return {**res, "cached": False}


# --- klip düzeyinde koşu ---------------------------------------------------------------------------------------
def run_clip(model: str, clip: str, cond: str, use_cache: bool = True) -> dict:
    """Bir model × klip × koşul. Dönen sözlük data/interim/e2e/<model>/<klip>.<koşul>.json'a yazılır."""
    dur = video_info(clip)
    gaps = gap_limits(json.loads((ROOT / "data/interim" / f"{clip}.gaps.json").read_text(encoding="utf-8"))) if cond == "bosluklu" else None
    if model == "qwen3-omni-flash":
        windows = chunk_plan(dur)
    else:
        windows = [(0.0, dur)]
    chunked = len(windows) > 1
    items, calls, raws, bad, prev = [], [], [], 0, []
    for i, (s, e) in enumerate(windows):
        if model.startswith("qwen"):
            video = encode_small(clip, s, e, f"{clip}.{int(s)}-{int(e)}.mp4")
        else:
            video = ROOT / "data/raw" / f"{clip}.mp4"
        g = chunk_gaps(gaps, s, e) if gaps is not None else None
        user = build_user(cond, g, (s, e) if chunked else None, prev if chunked else None)
        r = generate(MODELS[model], video, user, f"{clip}.{cond}.{i}", use_cache)
        its, b = parse_items(r["text"], cond)
        if cond == "serbest":
            its = shift(its, s)
            prev = prev + its
        bad += b
        items += its
        raws.append(r["text"])
        calls.append({k: r.get(k) for k in ("in", "out", "audio", "thoughts", "cost_usd", "cached", "details")}
                     | {"window": [s, e]})
    out = {"model": model, "clip": clip, "cond": cond, "duration": dur, "items": items, "bad": bad,
           "empty_calls": sum(1 for t in raws if not t.strip()),
           "chunking": {"chunked": chunked, "windows": windows,
                        "reason": f"qwen3-omni-flash en çok {QWEN_CHUNK:.0f} sn video alır; klip {dur:.0f} sn -> {len(windows)} parça, "
                                  f"zamanlar klip saatine kaydırıldı, önceki parça betimlemeleri bağlam verildi" if chunked else None},
           "calls": calls, "cost_usd": round(sum(c["cost_usd"] for c in calls), 5), "raw": raws}
    p = E2E / model / f"{clip}.{cond}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# --- ölçüm -----------------------------------------------------------------------------------------------------
def overlap_with_dialogue(items: list[dict], segments: list[dict]) -> tuple[float, float]:
    """(çakışan sn, betimleme süresi sn): betimleme aralıklarıyla diyalog segmentlerinin kesişimi (betimlemeler içinde birleşik değil, toplam)."""
    tot = ov = 0.0
    for it in items:
        tot += it["end"] - it["start"]
        ov += sum(max(0.0, min(it["end"], sg["end"]) - max(it["start"], sg["start"])) for sg in segments)
    return ov, tot


def fit_rate(items: list[dict], gaps: list[dict]) -> tuple[int, int]:
    """(hece sınırına sığan, geçerli gap_id'li öğe sayısı)."""
    lim = {g["id"]: g["limit"] for g in gaps}
    ok = n = 0
    for it in items:
        if it["gap_id"] in lim:
            n += 1
            ok += count_syllables(it["text"]) <= lim[it["gap_id"]]
    return ok, n


def summarize(out_dir: Path = E2E) -> list[dict]:
    rows = []
    for f in sorted(out_dir.glob("*/*.json")):
        if f.parent.name.startswith("_"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        row = {"model": d["model"], "clip": d["clip"], "cond": d["cond"], "n": len(d["items"]),
               "bad": d["bad"] + d["empty_calls"], "cost_usd": d["cost_usd"]}
        if d["cond"] == "serbest":
            segs = json.loads((ROOT / "data/interim" / f"{d['clip']}.json").read_text(encoding="utf-8"))["segments"]
            ov, tot = overlap_with_dialogue(d["items"], segs)
            row |= {"overlap_s": round(ov, 2), "ad_s": round(tot, 2), "overlap_ratio": round(ov / tot, 3) if tot else None}
        else:
            gl = gap_limits(json.loads((ROOT / "data/interim" / f"{d['clip']}.gaps.json").read_text(encoding="utf-8")))
            ok, n = fit_rate(d["items"], gl)
            row |= {"fit_ok": ok, "fit_n": n, "fit_ratio": round(ok / n, 3) if n else None, "gaps": len(gl)}
        rows.append(row)
    return rows

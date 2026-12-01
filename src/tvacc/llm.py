"""OpenAI uyumlu tek istemci katmanı (OpenAI, Qwen, GLM, DeepSeek, Gemini, Vertex) + disk önbelleği."""
from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import time
import tomllib
from pathlib import Path

import truststore
from dotenv import load_dotenv
from openai import OpenAI

truststore.inject_into_ssl()  # Kaspersky HTTPS denetimi için
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

CACHE_DIR = ROOT / "data" / "interim" / "llm_cache"
_CONFIG = tomllib.loads((ROOT / "configs" / "models.toml").read_text(encoding="utf-8"))["providers"]
_clients: dict[str, OpenAI] = {}
_token_time: dict[str, float] = {}


def default_model(provider: str, vision: bool = False) -> str:
    return _CONFIG[provider]["vision_model" if vision else "text_model"]


def _client(provider: str) -> OpenAI:
    if provider not in _CONFIG:
        raise ValueError(f"Bilinmeyen sağlayıcı: {provider}. Seçenekler: {list(_CONFIG)}")
    cfg = _CONFIG[provider]
    if cfg.get("auth") == "gcloud":  # Vertex AI: API anahtarı yok, saatlik OAuth belirteci; 50 dk'da bir yenilenir
        if provider not in _clients or time.time() - _token_time.get(provider, 0) > 3000:
            gcloud = shutil.which("gcloud") or str(Path(os.environ["LOCALAPPDATA"]) / "Google/Cloud SDK/google-cloud-sdk/bin/gcloud.cmd")
            token = subprocess.run([gcloud, "auth", "application-default", "print-access-token"],
                                   capture_output=True, text=True, check=True).stdout.strip()
            _clients[provider] = OpenAI(api_key=token, base_url=cfg["base_url"], max_retries=3, timeout=300)
            _token_time[provider] = time.time()
        return _clients[provider]
    if provider not in _clients:
        key = os.getenv(cfg["key_env"])
        if not key:
            raise RuntimeError(f"{cfg['key_env']} .env içinde boş.")
        _clients[provider] = OpenAI(api_key=key, base_url=cfg["base_url"] or None, max_retries=3, timeout=120)
    return _clients[provider]


def _image_part(path: str | Path) -> dict:
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    data = base64.b64encode(path.read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}}


def parse_json(text: str) -> dict | None:
    """Yanıttaki ilk JSON nesnesini çıkarır (kod bloğu ya da düşünme metni olsa da)."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        pass
    # nesneden sonra açıklama ya da ikinci bir nesne varsa: ilk çözülebilen nesne
    dec = json.JSONDecoder()
    for i in (k for k, ch in enumerate(text) if ch == "{"):
        try:
            obj, _ = dec.raw_decode(text, i)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


def chat(
    provider: str,
    messages: list[dict],
    model: str | None = None,
    images: list[str | Path] | None = None,
    json_mode: bool = False,
    temperature: float = 0.0,
    max_tokens: int | None = None,
    use_cache: bool = True,
) -> str:
    """Yanıt metnini döndürür. `images` son kullanıcı mesajına eklenir."""
    if images and not _CONFIG[provider]["vision_model"]:
        raise ValueError(f"{provider} görsel girdiyi desteklemiyor.")
    model = model or default_model(provider, vision=bool(images))

    msgs = [dict(m) for m in messages]
    if images:
        last = msgs[-1]
        text = last["content"] if isinstance(last["content"], str) else ""
        last["content"] = [{"type": "text", "text": text}] + [_image_part(p) for p in images]

    kwargs = {"model": model, "messages": msgs, "temperature": temperature}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    if max_tokens:
        kwargs["max_tokens"] = max_tokens

    # Önbellek anahtarı: görsel içeriği yerine dosya özeti kullanılır (base64 şişirmesin).
    key_src = {k: v for k, v in kwargs.items() if k != "messages"}
    key_src["provider"] = provider
    key_src["messages"] = messages
    key_src["images"] = [hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in images or []]
    key = hashlib.sha256(json.dumps(key_src, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    cache_file = CACHE_DIR / f"{key}.json"
    if use_cache and cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))["text"]

    from openai import RateLimitError

    for attempt in range(5):  # ücretsiz kotalarda dakikalık sınır: bekleyip yeniden dene
        try:
            resp = _client(provider).chat.completions.create(**kwargs)
            break
        except RateLimitError:
            if attempt == 4:
                raise
            time.sleep(20 * (attempt + 1))
    text = resp.choices[0].message.content or ""
    # boş ya da sınıra takılıp yarım kalmış yanıt önbelleğe yazılmaz
    if use_cache and text.strip() and getattr(resp.choices[0], "finish_reason", None) != "length":
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(
            json.dumps({"provider": provider, "model": model, "text": text}, ensure_ascii=False), encoding="utf-8"
        )
    return text

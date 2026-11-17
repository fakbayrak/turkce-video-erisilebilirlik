"""Kör TTS karşılaştırması: aynı betimleme cümleleri farklı motorlarla, kodlu dosya adlarıyla.
Kullanım (proje kökünden):
  python scripts/tts_compare.py cloud            # edge, Gemini, ElevenLabs (ana venv)
  .venv-tts/Scripts/python.exe scripts/tts_compare.py yazgi   # yerel yazgi-tts (ayrı venv)
  python scripts/tts_compare.py pack             # karıştır, A..F.wav ve anahtar.json üret
Çıktı: data/interim/tts_karsilastirma/"""
from __future__ import annotations

import base64
import json
import os
import random
import subprocess
import sys
import wave
from pathlib import Path

import truststore

truststore.inject_into_ssl()
OUT = Path("data/interim/tts_karsilastirma")
RAW = OUT / "ham"
SENTENCES = [
    "Adam şaşırıp döner.",
    "Kırmızı bluzlu kadın kapıdan giriyor, kaşlarını çatarak adama bakıyor.",
    "Gözlüklü çocuk tabağını itip sessizce masadan kalkıyor.",
    "Gece. Issız bir köy yolunda küçük bir çocuk, köpeğiyle yan yana yürüyor.",
]
ELEVEN_VOICE = "NsFK0aDGLbVusA7tQfOB"  # İrem - Audiobook Narrator (kadın, Türkçe)
TRIM = "silenceremove=start_periods=1:start_threshold=-40dB"


def write_pcm16(path: Path, pcm: bytes, rate: int) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes(pcm)


def trim(src: Path, dst: Path) -> None:
    """Baş/son sessizliği kırp, 24 kHz mono'ya getir (tüm motorlar aynı koşulda)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ac", "1", "-ar", "24000",
                    "-af", f"{TRIM},areverse,{TRIM},areverse", str(dst)], check=True)


def gemini(text: str, path: Path, model: str = "gemini-3.8-flash-tts", voice: str = "Kore") -> None:
    import requests

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}},
    }
    r = requests.post(url, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, json=body, timeout=120)
    r.raise_for_status()
    data = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    write_pcm16(path, base64.b64decode(data), 24000)


def eleven(text: str, path: Path, model: str) -> None:
    import requests

    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE}",
                      params={"output_format": "pcm_24000"},
                      headers={"xi-api-key": os.environ["ELEVENLAB_API_KEY"]},
                      json={"text": text, "model_id": model, "language_code": "tr"}, timeout=120)
    if r.status_code == 400 and "language_code" in r.text:  # bazı modeller language_code almıyor
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE}",
                          params={"output_format": "pcm_24000"},
                          headers={"xi-api-key": os.environ["ELEVENLAB_API_KEY"]},
                          json={"text": text, "model_id": model}, timeout=120)
    r.raise_for_status()
    write_pcm16(path, r.content, 24000)


def run(engines: dict) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, fn in engines.items():
        for i, s in enumerate(SENTENCES):
            out = RAW / f"{name}_{i}.wav"
            if out.exists():
                continue
            tmp = RAW / f"_tmp_{name}.wav"
            try:
                fn(s, tmp)
                trim(tmp, out)
                print(f"{name} #{i} tamam")
            except Exception as e:  # bir motor çökerse diğerleri sürsün
                print(f"{name} #{i} HATA: {str(e)[:200]}")
            finally:
                tmp.unlink(missing_ok=True)


def cloud() -> None:
    from dotenv import load_dotenv

    from tvacc.tts import synthesize

    load_dotenv(".env")
    run({
        "edge_emel": lambda t, p: synthesize(t, p, engine="edge", voice="kadin"),
        "gemini31_kore": lambda t, p: gemini(t, p, model="gemini-3.1-flash-tts-preview"),
        "eleven_v4_irem": lambda t, p: eleven(t, p, "eleven_v4"),
        "eleven_v3_irem": lambda t, p: eleven(t, p, "eleven_v3"),
        "eleven_mv2_irem": lambda t, p: eleven(t, p, "eleven_multilingual_v2"),
    })


def yazgi() -> None:
    import numpy as np
    from yazgi_tts import YazgiTTS

    tts = YazgiTTS()

    def fn(t, p):
        audio = tts.say(t, voice="female-01", seed=0)
        write_pcm16(p, (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes(), 24000)

    run({"yazgi_female01": fn})


def pack() -> None:
    """Her motorun 4 cümlesini 0,8 sn araya birleştirir, rastgele harf verir."""
    engines = sorted({p.stem.rsplit("_", 1)[0] for p in RAW.glob("*_[0-9].wav")})
    engines = [e for e in engines if all((RAW / f"{e}_{i}.wav").exists() for i in range(len(SENTENCES)))]
    random.Random(1117).shuffle(engines)
    key = {}
    for letter, e in zip("ABCDEFGH", engines):
        files = [str(RAW / f"{e}_{i}.wav") for i in range(len(SENTENCES))]
        inputs = sum((["-i", f] for f in files), [])
        n = len(files)
        filt = "".join(f"[{i}:a]apad=pad_dur=0.8[a{i}];" for i in range(n)) + "".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1"
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", filt, str(OUT / f"{letter}.wav")], check=True)
        durs = [wave.open(f).getnframes() / 24000 for f in files]
        key[letter] = {"motor": e, "sureler_sn": [round(d, 2) for d in durs]}
    (OUT / "anahtar.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(key)} motor paketlendi: {', '.join(key)} -> {OUT}")


if __name__ == "__main__":
    {"cloud": cloud, "yazgi": yazgi, "pack": pack}[sys.argv[1]]()

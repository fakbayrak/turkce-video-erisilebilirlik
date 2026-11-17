"""Türkçe TTS: edge-tts (ana) ve Piper (çevrimdışı yedek). Çıktı 22.05/24 kHz mono wav; süre döner."""
from __future__ import annotations

import asyncio
import subprocess
import tempfile
import wave
from pathlib import Path

import truststore

truststore.inject_into_ssl()

ROOT = Path(__file__).resolve().parents[2]
PIPER_MODEL = ROOT / "models" / "piper" / "tr_TR-dfki-medium.onnx"
EDGE_VOICES = {"kadin": "tr-TR-EmelNeural", "erkek": "tr-TR-AhmetNeural"}


def wav_duration(path: str | Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def _edge(text: str, out_wav: Path, voice: str, rate: float) -> None:
    import edge_tts

    pct = f"{round((rate - 1.0) * 100):+d}%"  # 1.0 -> +0%, 1.2 -> +20%
    voice = EDGE_VOICES.get(voice, voice)
    with tempfile.TemporaryDirectory() as tmp:
        mp3 = Path(tmp) / "out.mp3"
        asyncio.run(edge_tts.Communicate(text, voice, rate=pct).save(str(mp3)))
        # edge-tts başa ~0,17 sn, sona ~0,8 sn sessizlik koyar; ikisini de kırp
        trim = "silenceremove=start_periods=1:start_threshold=-40dB"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1",
             "-af", f"{trim},areverse,{trim},areverse", str(out_wav)], check=True
        )


_piper_voice = None
_ESPEAK_ASCII = Path.home() / ".cache" / "espeak-ng-data"


def _espeak_data_dir() -> Path:
    """espeak-ng (C kütüphanesi) 'ğ' gibi ASCII dışı yol karakterlerinde veriyi bulamıyor;
    proje yolu 'Doğal Dil İşleme' içerdiği için veriyi ASCII bir yola kopyalarız."""
    if not _ESPEAK_ASCII.exists():
        import shutil

        import piper

        shutil.copytree(Path(piper.__file__).parent / "espeak-ng-data", _ESPEAK_ASCII)
    return _ESPEAK_ASCII


def _piper(text: str, out_wav: Path, rate: float) -> None:
    global _piper_voice
    from piper import PiperVoice, SynthesisConfig

    if _piper_voice is None:
        _piper_voice = PiperVoice.load(PIPER_MODEL, espeak_data_dir=_espeak_data_dir())
    cfg = SynthesisConfig(length_scale=1.0 / rate)  # length_scale < 1 -> daha hızlı
    with wave.open(str(out_wav), "wb") as w:
        _piper_voice.synthesize_wav(text, w, syn_config=cfg)


ELEVEN_VOICES = {"kadin": "NsFK0aDGLbVusA7tQfOB", "erkek": "5nr6ATQepuidiLb6OT3B"}  # İrem, Ozan Karaca
ELEVEN_MODEL = "eleven_multilingual_v2"  # 2026-11-17 kör dinlemede birinci
_TRIM = "silenceremove=start_periods=1:start_threshold=-40dB"


def _trim_to_wav(src: Path, out_wav: Path, extra_filter: str = "") -> None:
    """Baş/son sessizliği kırpar; isteğe bağlı ek filtre (ör. atempo) uygular."""
    filt = f"{_TRIM},areverse,{_TRIM},areverse" + (f",{extra_filter}" if extra_filter else "")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-af", filt, str(out_wav)],
                   check=True)


def _eleven(text: str, out_wav: Path, voice: str, rate: float) -> None:
    """ElevenLabs. Hız: voice_settings.speed (0,7-1,2); 1,2 üstü ffmpeg atempo ile tamamlanır."""
    import os

    import requests
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    speed = max(0.7, min(1.2, rate))
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICES.get(voice, voice)}",
        params={"output_format": "pcm_24000"},
        headers={"xi-api-key": os.environ["ELEVENLAB_API_KEY"]},
        json={"text": text, "model_id": ELEVEN_MODEL, "language_code": "tr", "voice_settings": {"speed": speed}},
        timeout=120,
    )
    if r.status_code == 400 and "language_code" in r.text:
        r = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICES.get(voice, voice)}",
            params={"output_format": "pcm_24000"},
            headers={"xi-api-key": os.environ["ELEVENLAB_API_KEY"]},
            json={"text": text, "model_id": ELEVEN_MODEL, "voice_settings": {"speed": speed}},
            timeout=120,
        )
    r.raise_for_status()
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.wav"
        with wave.open(str(raw), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
            w.writeframes(r.content)
        rest = rate / speed
        _trim_to_wav(raw, out_wav, f"atempo={rest:.3f}" if abs(rest - 1) > 1e-3 else "")


def _yazgi(text: str, out_wav: Path, voice: str, rate: float) -> None:
    """Yerel yazgi-tts (ayrı venv: .venv-tts). Hız parametresi yok; atempo ile ayarlanır."""
    py = ROOT / ".venv-tts" / "Scripts" / "python.exe"
    voice = {"kadin": "female-01", "erkek": "male-01"}.get(voice, voice)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.wav"
        code = (
            "import sys,wave,numpy as np,truststore;truststore.inject_into_ssl()\n"
            "from yazgi_tts import YazgiTTS\n"
            "a=YazgiTTS().say(sys.argv[1],voice=sys.argv[2],seed=0)\n"
            "w=wave.open(sys.argv[3],'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000)\n"
            "w.writeframes((np.clip(a,-1,1)*32767).astype('<i2').tobytes());w.close()\n"
        )
        subprocess.run([str(py), "-c", code, text, voice, str(raw)], check=True, capture_output=True)
        _trim_to_wav(raw, out_wav, f"atempo={rate:.3f}" if abs(rate - 1) > 1e-3 else "")


def synthesize(text: str, out_wav: str | Path, engine: str = "eleven", voice: str = "kadin", rate: float = 1.0) -> float:
    """Metni seslendirir, wav yazar ve süresini (sn) döndürür. rate: 1.0 normal, 1.2 %20 hızlı.
    Motorlar: eleven (ana), yazgi (yerel yedek), edge, piper."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if engine == "eleven":
        _eleven(text, out_wav, voice, rate)
    elif engine == "yazgi":
        _yazgi(text, out_wav, voice, rate)
    elif engine == "edge":
        _edge(text, out_wav, voice, rate)
    elif engine == "piper":
        _piper(text, out_wav, rate)
    else:
        raise ValueError(f"Bilinmeyen motor: {engine}")
    return wav_duration(out_wav)

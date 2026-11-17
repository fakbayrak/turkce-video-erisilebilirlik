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
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", str(out_wav)], check=True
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


def synthesize(text: str, out_wav: str | Path, engine: str = "edge", voice: str = "kadin", rate: float = 1.0) -> float:
    """Metni seslendirir, wav yazar ve süresini (sn) döndürür. rate: 1.0 normal, 1.2 %20 hızlı."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if engine == "edge":
        _edge(text, out_wav, voice, rate)
    elif engine == "piper":
        _piper(text, out_wav, rate)
    else:
        raise ValueError(f"Bilinmeyen motor: {engine}")
    return wav_duration(out_wav)

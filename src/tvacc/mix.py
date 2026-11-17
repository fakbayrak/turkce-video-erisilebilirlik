"""Betimleme seslerini üretip videoya yerleştirir (ducking ile karışım + orijinal ses ikinci kanal)."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from tvacc.tts import synthesize

LEAD = 0.1  # betimleme boşluk başından bu kadar sonra başlar (sn)
TAIL = 0.05  # sonraki replikten önce bırakılan pay (sn)
MAX_RATE = 1.25
DUCK = 0.316  # betimleme sırasında orijinal ses çarpanı (~ -10 dB)


def voice_gaps(fit_results: list[dict], out_dir: str | Path, engine: str = "eleven", voice: str = "kadin") -> list[dict]:
    """Her betimlemeyi seslendirir; gerekirse hızlandırır. Dönen kayıtlarda `placed` yerleşip yerleşmediğini söyler."""
    out_dir = Path(out_dir)
    clips = []
    for g in fit_results:
        if not g.get("text"):
            continue
        avail = g["end"] - g["start"] - LEAD - TAIL
        wav = out_dir / f"g{g['id']:02d}.wav"
        rate = 1.0
        dur = synthesize(g["text"], wav, engine=engine, voice=voice, rate=rate)
        if dur > avail:
            # süre hızla ters orantılı; %5'lik adımlara yuvarla
            rate = min(MAX_RATE, math.ceil(dur / avail * 20) / 20)
            dur = synthesize(g["text"], wav, engine=engine, voice=voice, rate=rate)
        clips.append({
            "id": g["id"], "text": g["text"], "wav": str(wav), "at": round(g["start"] + LEAD, 3),
            "duration": round(dur, 3), "available": round(avail, 3), "rate": rate, "placed": dur <= avail,
        })
    return clips


def render(video: str | Path, clips: list[dict], out_mp4: str | Path) -> None:
    """Yerleşen betimlemeleri karıştırır. Görüntü kopyalanır; 1. ses kanalı betimlemeli, 2. orijinal."""
    placed = [c for c in clips if c["placed"]]
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"

    duck = ",".join(f"volume={DUCK}:enable='between(t,{c['at']},{c['at'] + c['duration']})'" for c in placed)
    parts = [f"[0:a]{fmt}{',' + duck if duck else ''}[orig]"]
    for i, c in enumerate(placed, start=1):
        ms = int(c["at"] * 1000)
        parts.append(f"[{i}:a]{fmt},adelay={ms}|{ms}[d{i}]")
    inputs = "[orig]" + "".join(f"[d{i}]" for i in range(1, len(placed) + 1))
    parts.append(f"{inputs}amix=inputs={len(placed) + 1}:duration=first:normalize=0[mix]")

    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(video)]
    for c in placed:
        cmd += ["-i", c["wav"]]
    cmd += [
        "-filter_complex", ";".join(parts),
        "-map", "0:v", "-map", "[mix]", "-map", "0:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-metadata:s:a:0", "language=tur", "-metadata:s:a:0", "title=Sesli betimlemeli",
        "-metadata:s:a:1", "language=tur", "-metadata:s:a:1", "title=Orijinal",
        "-disposition:a:0", "default", "-disposition:a:1", "0",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)

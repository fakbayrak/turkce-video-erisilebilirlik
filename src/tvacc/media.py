"""Videodan kare çıkarma (ffmpeg) — betimleme ve değerlendirme modüllerinin ortak yardımcısı."""
from __future__ import annotations

import subprocess
from pathlib import Path


def extract_frame(video: str | Path, t: float, out: Path, width: int, quality: int = 4) -> Path:
    """`t` anındaki kareyi `width` genişliğinde jpg olarak yazar; dosya varsa yeniden çıkarmaz."""
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={width}:-2", "-q:v", str(quality), str(out)], check=True)
    return out

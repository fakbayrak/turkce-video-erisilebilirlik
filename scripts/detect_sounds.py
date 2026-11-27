"""Kullanım: python scripts/detect_sounds.py data/interim/<ad>.wav [--threshold-scale 1.0]"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from tvacc.audio_events import detect, read_wav  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("wav")
ap.add_argument("--threshold-scale", type=float, default=1.0)
a = ap.parse_args()
audio = read_wav(a.wav)
t = time.time()
events, device = detect(audio, a.threshold_scale)
out = Path(a.wav).with_suffix(".sounds.json")
out.write_text(json.dumps(events, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"süre {len(audio)/16000:.1f}s, çalışma {time.time()-t:.1f}s, cihaz {device}, {len(events)} olay -> {out}")

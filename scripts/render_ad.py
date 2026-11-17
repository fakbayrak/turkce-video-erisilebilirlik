"""Betimlemeli video üretimi. Kullanım (proje kökünden, göreli yollarla):
python scripts/render_ad.py VIDEO data/interim/<klip>.fit.<vlm>.<llm>.json [--engine edge] [--voice kadin]"""
import argparse
import json
from pathlib import Path

from tvacc.mix import render, voice_gaps

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("fit")
ap.add_argument("--engine", default="eleven")
ap.add_argument("--voice", default="kadin")
args = ap.parse_args()

fit_path = Path(args.fit)
data = json.loads(fit_path.read_text(encoding="utf-8"))
clip = fit_path.name.split(".fit.")[0]
tag = f"{data['vlm']}.{data['model']}"

clips = voice_gaps(data["gaps"], Path("data/interim/ad_audio") / f"{clip}.{tag}", args.engine, args.voice)
for c in clips:
    mark = "yerleşti" if c["placed"] else "TAŞIYOR (atlandı)"
    print(f"#{c['id']:02d} @{c['at']:6.2f} ses {c['duration']:.2f}/{c['available']:.2f} sn, hız {c['rate']:.2f}x, {mark} | {c['text']}")

out = Path("data/processed") / f"{clip}.ad.{tag}.mp4"
render(args.video, clips, out)
(out.with_suffix(".json")).write_text(json.dumps(clips, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{sum(c['placed'] for c in clips)}/{len(clips)} betimleme yerleşti -> {out}")

# Doğrulama: yerleşen betimlemeler pyannote konuşma bölgeleriyle çakışıyor mu?
vad_file = Path("data/interim") / f"{clip}.vad.json"
if vad_file.exists():
    turns = json.loads(vad_file.read_text(encoding="utf-8"))
    bad = []
    for c in clips:
        if c["placed"]:
            a, b = c["at"], c["at"] + c["duration"]
            ov = sum(max(0.0, min(b, e) - max(a, s)) for s, e in turns)
            if ov > 0.05:
                bad.append(f"#{c['id']:02d} ({ov:.2f} sn)")
    print("Konuşmayla çakışma:", ", ".join(bad) if bad else "yok")

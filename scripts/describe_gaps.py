"""Taban betimleme. Kullanım:
python scripts/describe_gaps.py VIDEO GAPS.json [--provider qwen] [--model M] [--engine eleven] [--no-context]
Proje kökünden, göreli yollarla çalıştır."""
import argparse
import json
import re
from pathlib import Path

from tvacc.describe import describe_gap, sample_frames
from tvacc.gaps import capacity
from tvacc.llm import default_model

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("gaps")
ap.add_argument("--provider", default="qwen")
ap.add_argument("--model")
ap.add_argument("--frames-before", type=int, default=2)
ap.add_argument("--frames-gap", type=int, default=2)
ap.add_argument("--engine", default="eleven", help="kapasite hesabı için TTS motoru")
ap.add_argument("--no-context", action="store_true")
args = ap.parse_args()

model = args.model or default_model(args.provider, vision=True)
clip = Path(args.gaps).name.removesuffix(".gaps.json")
gaps = json.loads(Path(args.gaps).read_text(encoding="utf-8"))
frame_dir = Path("data/interim/frames") / clip

results = []
for g in gaps:
    frames = sample_frames(args.video, g, frame_dir, args.frames_before, args.frames_gap)
    max_syl = capacity(g["duration"], args.engine)
    r = describe_gap(frames, g, args.provider, model, context=not args.no_context, max_syl=max_syl)
    results.append({
        **{k: g[k] for k in ("id", "start", "end", "duration", "capacity_syl", "capacity_syl_fast")},
        "max_syl": max_syl, "engine": args.engine,
        "frames": [f"{lbl}:{p}" for lbl, p in frames],
        **r,
    })
    mark = "sığıyor" if r["fits"] else "TAŞIYOR"
    print(f"#{g['id']:02d} {g['start']:6.2f}-{g['end']:6.2f} {r['syllables']:3d}/{max_syl} hece {mark} | {r['betimleme'] or '(ayrıştırılamadı)'}")
    print(f"    önemli an: {r['onemli_an']}")

suffix = "" if not args.no_context else ".nocontext"
out = Path("data/interim") / f"{clip}.desc.{re.sub(r'[^A-Za-z0-9.-]', '_', model)}{suffix}.json"
out.write_text(json.dumps({"provider": args.provider, "model": model, "context": not args.no_context, "gaps": results},
                          ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{sum(r['fits'] for r in results)}/{len(results)} sığıyor -> {out}")

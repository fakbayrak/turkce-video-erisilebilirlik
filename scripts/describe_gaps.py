"""Taban betimleme. Kullanım:
python scripts/describe_gaps.py VIDEO GAPS.json [--provider qwen] [--model M] [--frames 3] [--no-context]
Proje kökünden, göreli yollarla çalıştır."""
import argparse
import json
import re
from pathlib import Path

from tvacc.describe import describe_gap, sample_frames
from tvacc.llm import default_model

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("gaps")
ap.add_argument("--provider", default="qwen")
ap.add_argument("--model")
ap.add_argument("--frames", type=int, default=3)
ap.add_argument("--no-context", action="store_true")
args = ap.parse_args()

model = args.model or default_model(args.provider, vision=True)
clip = Path(args.gaps).name.removesuffix(".gaps.json")
gaps = json.loads(Path(args.gaps).read_text(encoding="utf-8"))
frame_dir = Path("data/interim/frames") / clip

results = []
for g in gaps:
    frames = sample_frames(args.video, g, frame_dir, n=args.frames)
    r = describe_gap(frames, g, args.provider, model, context=not args.no_context)
    results.append({
        **{k: g[k] for k in ("id", "start", "end", "duration", "capacity_syl", "capacity_syl_fast")},
        "frames": [str(f) for f in frames],
        **r,
    })
    mark = "sığıyor" if r["fits"] else "TAŞIYOR"
    print(f"#{g['id']:02d} {g['start']:6.2f}-{g['end']:6.2f} {r['syllables']:3d}/{g['capacity_syl_fast']} hece {mark} | {r['betimleme'] or '(ayrıştırılamadı)'}")

suffix = "" if not args.no_context else ".nocontext"
out = Path("data/interim") / f"{clip}.desc.{re.sub(r'[^A-Za-z0-9.-]', '_', model)}{suffix}.json"
out.write_text(json.dumps({"provider": args.provider, "model": model, "context": not args.no_context, "gaps": results},
                          ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{sum(r['fits'] for r in results)}/{len(results)} sığıyor -> {out}")

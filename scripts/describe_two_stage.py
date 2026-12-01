"""İki aşamalı betimleme. Kullanım (proje kökünden, göreli yollarla):
python scripts/describe_two_stage.py VIDEO data/interim/<klip>.gaps.json [--vlm gemini] [--vlm-model M] [--writer deepseek] [--engine eleven]
Çıktı fit_descriptions.py ile uyumlu: data/interim/<klip>.desc.2a-<vlm_model>.json (+ olay günlüğü .events.<vlm_model>.json)"""
import argparse
import json
import re
from pathlib import Path

from tvacc.gaps import capacity
from tvacc.llm import default_model
from tvacc.two_stage import event_log, write_descriptions

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("gaps")
ap.add_argument("--vlm", default="gemini")
ap.add_argument("--vlm-model")
ap.add_argument("--writer", default="deepseek")
ap.add_argument("--writer-model")
ap.add_argument("--engine", default="eleven")
args = ap.parse_args()

vlm_model = args.vlm_model or default_model(args.vlm, vision=True)
clip = Path(args.gaps).name.removesuffix(".gaps.json")
safe = re.sub(r"[^A-Za-z0-9.-]", "_", vlm_model)
segments = json.loads((Path("data/interim") / f"{clip}.json").read_text(encoding="utf-8"))["segments"]
gaps = json.loads(Path(args.gaps).read_text(encoding="utf-8"))
for g in gaps:
    g["max_syl"] = capacity(g["duration"], args.engine)

log_path = Path("data/interim") / f"{clip}.events.{safe}.json"
log = event_log(args.video, segments, Path("data/interim/frames") / clip, args.vlm, vlm_model)
log_path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"Aşama 1: {len(log['olaylar'])} olay, {len(log['kisiler'])} kişi -> {log_path}")
for k, v in log["kisiler"].items():
    print(f"  {k}: {v}")

descs = write_descriptions(log, segments, gaps, args.writer, args.writer_model)
results = []
for g, r in zip(gaps, descs):
    results.append({**{k: g[k] for k in ("id", "start", "end", "duration", "capacity_syl", "capacity_syl_fast")},
                    "max_syl": g["max_syl"], "engine": args.engine, **r})
    mark = "sığıyor" if r["fits"] else "TAŞIYOR"
    print(f"#{g['id']:02d} {g['start']:6.2f}-{g['end']:6.2f} {r['syllables']:3d}/{g['max_syl']} {mark} | {r['betimleme'] or '(boş)'}")

out = Path("data/interim") / f"{clip}.desc.2a-{safe}.json"
out.write_text(json.dumps({"provider": args.vlm, "model": f"2a-{vlm_model}", "writer": args.writer, "engine": args.engine,
                           "gaps": results}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{sum(r['fits'] for r in results)}/{len(results)} sığıyor -> {out}")

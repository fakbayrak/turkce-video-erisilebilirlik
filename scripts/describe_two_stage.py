"""İki aşamalı betimleme. Kullanım (proje kökünden, göreli yollarla):
python scripts/describe_two_stage.py VIDEO data/interim/<klip>.gaps.json [--vlm vertex] [--vlm-model M] [--writer deepseek] [--engine eleven]
Çıktı fit_descriptions.py ile uyumlu: data/interim/<klip>.desc.2a-<vlm_model>.json (+ olay günlüğü .events.<vlm_model>.json)"""
import argparse
import json
import re
from pathlib import Path

from tvacc.gaps import capacity
from tvacc.llm import default_model
from tvacc.two_stage import WRITER_MODEL, earliness_summary, event_log, stage1_tag, write_descriptions

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("gaps")
ap.add_argument("--vlm", default="vertex")
ap.add_argument("--vlm-model")
ap.add_argument("--stage1", choices=["video", "frames"], default="video", help="olay günlüğü: video parçası (varsayılan) ya da kare dizisi")
ap.add_argument("--sparse", action="store_true", help="video günlüğünde sık olay istemi yerine seyrek istem")
ap.add_argument("--writer", default="vertex")
ap.add_argument("--writer-model", help=f"varsayılan: vertex için {WRITER_MODEL}")
ap.add_argument("--engine", default="eleven")
ap.add_argument("--fit-provider", default="deepseek", help="kısaltıcı sağlayıcı")
ap.add_argument("--no-cache", action="store_true", help="yazar çağrılarında önbelleği atla (rastgelelik ölçümü)")
ap.add_argument("--events", help="hazır olay günlüğü (aşama 1 atlanır, VLM çağrılmaz)")
ap.add_argument("--suffix", default="", help="çıktı etiketine eklenir (eski çıktıyı ezmemek için)")
args = ap.parse_args()

vlm_model = args.vlm_model or default_model(args.vlm, vision=True)
clip = Path(args.gaps).name.removesuffix(".gaps.json")
tag = stage1_tag(args.stage1, args.vlm, vlm_model, not args.sparse)
safe = tag.split("-", 1)[1]
writer_model = args.writer_model or (WRITER_MODEL if args.writer == "vertex" else None)
segments = json.loads((Path("data/interim") / f"{clip}.json").read_text(encoding="utf-8"))["segments"]
gaps = json.loads(Path(args.gaps).read_text(encoding="utf-8"))
for g in gaps:
    g["max_syl"] = capacity(g["duration"], args.engine)

# sık video günlüğü önem işaretlidir (video5o: kritik olay yazarda önceliklidir; 2026-12-07 kararı)
log_path = Path("data/interim") / f"{clip}.events.{('video-' if args.sparse else 'video5o-') if args.stage1 == 'video' else ''}{safe}.json"
if args.events:
    log = json.loads(Path(args.events).read_text(encoding="utf-8"))
else:
    if args.stage1 == "video":
        from tvacc.video_events import video_event_log
        log = video_event_log(args.video, segments, Path("data/interim/frames") / f"{clip}_videochunks",
                              dense=not args.sparse, onem=not args.sparse)
    else:
        log = event_log(args.video, segments, Path("data/interim/frames") / clip, args.vlm, vlm_model)
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"Aşama 1: {len(log['olaylar'])} olay, {len(log['kisiler'])} kişi -> {log_path}")
for k, v in log["kisiler"].items():
    print(f"  {k}: {v}")

descs = write_descriptions(log, segments, gaps, args.writer, writer_model, args.engine, args.fit_provider, not args.no_cache)
results = []
for g, r in zip(gaps, descs):
    # r'deki start/duration/max_syl yeni başlangıca göre (fit_descriptions ve mix start'ı buradan alır)
    results.append({**{k: g[k] for k in ("id", "start", "end", "duration", "capacity_syl", "capacity_syl_fast")},
                    "max_syl": g["max_syl"], "engine": args.engine, **r})
    mark = "sığıyor" if r["fits"] else "TAŞIYOR"
    print(f"#{g['id']:02d} {r['start']:6.2f}-{g['end']:6.2f} {r['syllables']:3d}/{r['max_syl']} {mark} | {r['betimleme'] or '(boş)'}")

print(earliness_summary(descs), f"| devredilen olay: {sum(r['devredilen'] > 0 for r in descs)} boşluk")
out = Path("data/interim") / f"{clip}.desc.{tag}{args.suffix}.json"
out.write_text(json.dumps({"provider": args.vlm, "model": tag, "writer": args.writer, "engine": args.engine,
                           "gaps": results}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{sum(r['fits'] for r in results)}/{len(results)} sığıyor -> {out}")

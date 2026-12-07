"""Deney: video girdisiyle olay günlüğü (Vertex Gemini). Kullanım: python scripts/try_video_events.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
from tvacc.video_events import MODEL, video_event_log

clip = next((a for a in sys.argv[1:] if not a.startswith("--")), None) or "yerdekiler_huqBz7K8REQ_180"
onem = "--onem" in sys.argv
dense = "--dense" in sys.argv or onem  # sık olay istemi; ayrı dosya (video5)
segs = json.loads(Path(f"data/interim/{clip}.json").read_text(encoding="utf-8"))["segments"]
log = video_event_log(f"data/raw/{clip}.mp4", segs, Path("data/interim/frames") / f"{clip}_videochunks", dense, onem)
out = Path(f"data/interim/{clip}.events.video{'5o' if onem else 5 if dense else ''}-{MODEL}.json")
out.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(log["olaylar"]), "olay;", sum(u.get("totalTokenCount", 0) for u in log["usage"]), "token ->", out)

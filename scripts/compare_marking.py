"""M1 yüz işaretleme kıyası: aynı boşluklar için işaretli ve işaretsiz betimleme (Qwen VLM).
python scripts/compare_marking.py data/raw/<klip>.mp4 data/interim/<klip>.gaps.json [--limit N]
Çıktı: data/interim/m1_marking/<klip>.{marked,plain}.json; işaretli kareler data/interim/marked_frames/<klip>/"""
import argparse
import json
import re
from pathlib import Path

from tvacc.describe import FRAME_WIDTH, describe_gap, frame_times, mark_frames, sample_frames
from tvacc.gaps import capacity
from tvacc.llm import default_model

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("gaps")
ap.add_argument("--provider", default="qwen")
ap.add_argument("--limit", type=int, default=0, help="ilk N boşluk (0 = hepsi)")
args = ap.parse_args()

clip = Path(args.gaps).name.removesuffix(".gaps.json")
faces = json.loads(Path(f"data/interim/{clip}.faces.json").read_text(encoding="utf-8"))
cast = json.loads(Path(f"data/cast/{clip.split('_')[0]}/cast.json").read_text(encoding="utf-8"))
names = [c["ad"] for c in cast["karakterler"]]
gaps = json.loads(Path(args.gaps).read_text(encoding="utf-8"))[: args.limit or None]
model = default_model(args.provider, vision=True)
import cv2  # video genişliği (bbox ölçeği)
scale = FRAME_WIDTH / cv2.VideoCapture(args.video).get(cv2.CAP_PROP_FRAME_WIDTH)
mark_dir, out_dir = Path("data/interim/marked_frames") / clip, Path("data/interim/m1_marking")
out_dir.mkdir(parents=True, exist_ok=True)

res = {"marked": [], "plain": []}
for g in gaps:
    frames = sample_frames(args.video, g, Path("data/interim/frames") / clip)
    times = [t for _, t in frame_times(g)]
    mframes, legend = mark_frames(frames, times, faces["detections"], scale, mark_dir)
    ms = capacity(g["duration"], "eleven")
    for mode, fr, leg in (("plain", frames, None), ("marked", mframes, legend)):
        r = describe_gap(fr, g, args.provider, model, max_syl=ms, legend=leg)
        res[mode].append({"id": g["id"], "start": g["start"], "end": g["end"], "legend": legend, "frames": [str(p) for _, p in fr], **r})

UNNAMED = re.compile(r"\b(adam|kadın|kız|oğlan|çocuk|erkek|genç|yaşlı)\w*", re.I)
for mode, rows in res.items():
    (out_dir / f"{clip}.{mode}.json").write_text(json.dumps({"model": model, "gaps": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = wrong = unnamed = 0
    for r in rows:
        used = {n for n in names if re.search(rf"\b{n}", r["betimleme"])}
        right = used & {n for n, _ in r["legend"]}
        ok += bool(right); wrong += len(used - right); unnamed += len(UNNAMED.findall(r["betimleme"]))
    print(f"{mode}: doğru adlı betimleme {ok}/{len(rows)}, yanlış ad {wrong}, adsız ifade {unnamed}")
for a, b in zip(res["plain"], res["marked"]):
    print(f"\n#{a['id']} işaretli: {b['legend']}\n  işaretsiz: {a['betimleme']}\n  işaretli : {b['betimleme']}")

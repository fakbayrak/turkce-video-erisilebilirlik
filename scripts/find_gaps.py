"""Boşluk tespiti. Kullanım: python scripts/find_gaps.py VIDEO TRANSKRIPT.json [--min-gap 1.5]
VIDEO yolu göreli verilmeli (cv2 ASCII dışı mutlak yolu açamaz)."""
import argparse
import json
from pathlib import Path

from tvacc.gaps import find_gaps, split_long, video_duration

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("transcript")
ap.add_argument("--min-gap", type=float, default=1.5)
args = ap.parse_args()

all_gaps = find_gaps(args.video, args.transcript)
print("Eşik özeti:", ", ".join(f">= {t} sn: {sum(g['duration'] >= t for g in all_gaps)}" for t in (1.0, 1.5, 2.0, 3.0)))
total = video_duration(args.video)
usable = sum(g["duration"] for g in all_gaps if g["duration"] >= 2.0)
print(f"Boşluk oranı (>= 2 sn boşluklar / toplam süre): {usable:.1f}/{total:.1f} sn = %{100 * usable / total:.1f}")

gaps = split_long([g for g in all_gaps if g["duration"] >= args.min_gap])
for i, g in enumerate(gaps):
    g["id"] = i
    cuts = f" kesim={g['scene_cuts']}" if g["scene_cuts"] else ""
    prev = g["prev"]["text"][:30] if g["prev"] else "-"
    nxt = g["next"]["text"][:30] if g["next"] else "-"
    print(f"#{i:02d} {g['start']:6.2f}-{g['end']:6.2f} ({g['duration']:4.2f} sn, {g['capacity_syl']}-{g['capacity_syl_fast']} hece){cuts} | {prev} || {nxt}")

out = Path("data/interim") / (Path(args.transcript).stem + ".gaps.json")
out.write_text(json.dumps(gaps, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(gaps)} boşluk (>= {args.min_gap} sn) -> {out}")

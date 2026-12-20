"""Klip başına yüz tespiti + kümeleme + kadro eşleme -> data/interim/<klip>.faces.json.

  .venv\\Scripts\\python.exe scripts/cluster_faces.py --split dev,test
  .venv\\Scripts\\python.exe scripts/cluster_faces.py --clip bavul_hYKtmYgIqZo_30
Şema: {clip, fps, provider, cast_names, no_photo, clusters:[{cluster,name,sim,n,rep_t,rep_bbox}],
       detections:[{t,bbox,det_score,cluster,name,sim}]}  (cluster -1 = kümesiz/Belirsiz)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tvacc import faces  # noqa: E402
from tvacc.naming import find_cast_path, load_cast  # noqa: E402


def save_crops(video: Path, clusters: list[dict], out_dir: Path, clip: str) -> None:
    import cv2

    out_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    for c in clusters:
        cap.set(cv2.CAP_PROP_POS_MSEC, c["rep_t"] * 1000)
        ok, fr = cap.read()
        if not ok:
            continue
        x0, y0, x1, y1 = (int(v) for v in c["rep_bbox"])
        m = int((x1 - x0) * 0.3)
        crop = fr[max(0, y0 - m):y1 + m, max(0, x0 - m):x1 + m]
        ok, buf = cv2.imencode(".jpg", crop)
        if ok:
            buf.tofile(str(out_dir / f"{clip}_c{c['cluster']}_{c['name']}.jpg"))
    cap.release()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip")
    ap.add_argument("--split", help="ör. dev,test")
    ap.add_argument("--fps", type=float, default=faces.SAMPLE_FPS)
    ap.add_argument("--skip-existing", action="store_true")
    a = ap.parse_args()
    clips = [a.clip] if a.clip else []
    if a.split:
        sp = json.loads(Path("data/annotations/splits.json").read_text(encoding="utf-8"))
        for k in a.split.split(","):
            clips += sp[k]
    if not clips:
        ap.error("--clip veya --split gerekli")
    app, prov = faces.load_face_analysis((640, 640))
    for clip in clips:
        video = Path("data/raw") / f"{clip}.mp4"
        if a.skip_existing and Path(f"data/interim/{clip}.faces.json").exists():
            continue
        cp = find_cast_path(clip)
        if cp is None or not video.exists():
            print(f"{clip}: kadro veya video yok, atlandı", file=sys.stderr)
            continue
        cast = load_cast(cp)
        cembs = faces.build_cast_embeddings(app, cp.parent, cast)
        dets = faces.detect_video(app, video, a.fps)
        res = faces.assign_all(dets, cembs)
        out = {
            "clip": clip, "fps": a.fps, "provider": prov,
            "cast_names": sorted(cembs),
            "no_photo": [c["ad"] for c in cast.get("karakterler", []) if c["ad"] not in cembs],
            "clusters": res["clusters"],
            "detections": [{k: d[k] for k in ("t", "bbox", "det_score", "cluster", "name", "sim")} for d in dets],
        }
        Path(f"data/interim/{clip}.faces.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        save_crops(video, res["clusters"], Path("data/interim/faces_check"), clip)
        cl = res["clusters"]
        named = sum(1 for c in cl if c["name"] != faces.UNKNOWN)
        nd = sum(1 for d in dets if d["name"] != faces.UNKNOWN)
        print(f"{clip}: det={len(dets)} küme={len(cl)} adlı={named} adlı_tespit={nd}/{len(dets)} "
              f"fotoğrafsız={out['no_photo']}")
        for c in cl:
            print(f"   c{c['cluster']} {c['name']} sim={c['sim']} n={c['n']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

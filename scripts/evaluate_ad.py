"""Betimlemeli çıktının ölçümü. Kullanım (proje kökünden):
python scripts/evaluate_ad.py VIDEO data/processed/<klip>.ad.<etiket>.json [--judge qwen] [--judge-model M]
Referans: data/annotations/<klip>.events.json; VAD: data/interim/<klip>.vad.json."""
import argparse
import json
from pathlib import Path

from tvacc.evaluate import event_recall, hallucination, load_ads, overlap

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("ads")
ap.add_argument("--judge", default="claude")  # claude = Claude Code başsız modu (sonnet); üretici (Gemini) hakem olamaz
ap.add_argument("--judge-model")
ap.add_argument("--ref", help="referans olay dosyası (varsayılan data/annotations/<klip>.events.json)")
ap.add_argument("--no-halluc", action="store_true", help="halüsinasyon ölçümünü atla (kota)")
args = ap.parse_args()

ads_path = Path(args.ads)
clip = ads_path.name.split(".ad.")[0]
all_clips = json.loads(ads_path.read_text(encoding="utf-8"))
ads = load_ads(ads_path)
# iki aşamalı hattın olay zamanlarını (desc dosyasından) ekle: halüsinasyon penceresi buna göre açılır
system = ads_path.stem.split(".ad.")[1]
desc = Path("data/interim") / f"{clip}.desc.{system.rsplit('.', 1)[0]}.json"
if desc.exists():
    times = {g["id"]: g.get("olay_zamanlari") for g in json.loads(desc.read_text(encoding="utf-8"))["gaps"]}
    for a in ads:
        a["event_times"] = times.get(a["id"]) or []
report = {"clip": clip, "system": ads_path.stem.split(".ad.")[1], "judge": "claude-sonnet" if args.judge == "claude" else args.judge,
          "placed": len(ads), "total": len(all_clips)}

ref = Path(args.ref) if args.ref else Path("data/annotations") / f"{clip}.events.json"
if ref.exists():
    events = json.loads(ref.read_text(encoding="utf-8"))["events"]
    report["ref"] = str(ref)
    report["recall"] = event_recall(events, ads, args.judge, args.judge_model)
    high = report["recall"].get("score_high")
    print(f"Olay yakalama: {report['recall']['score']:.2f}" + (f" (önemli olaylar: {high:.2f})" if high is not None else ""))
    for i in report["recall"]["items"]:
        print(f"  {i.get('id')}: {str(i.get('durum')):5s} (#{i.get('betimleme_id')}) {str(i.get('gerekce', ''))[:70]}")

if not args.no_halluc:
    h = hallucination(args.video, ads, Path("data/interim/frames") / clip, args.judge, args.judge_model)
    report["hallucination"] = h
    print(f"Halüsinasyon: kesinlik {h['precision']:.2f} (destek {h['supported']}, çelişen {h['contradicted']}, belirsiz {h['unverifiable']}, hakemsiz {h.get('failed', 0)})")
    for r in h["items"]:
        for c in r["claims"]:
            if c.get("durum") == "celisiyor":
                print(f"  #{r['id']:02d} ÇELİŞEN: {c.get('iddia')} — {c.get('aciklama', '')[:70]}")

vad = Path("data/interim") / f"{clip}.vad.json"
if vad.exists():
    report["overlap"] = overlap(ads, json.loads(vad.read_text(encoding="utf-8")))
    print(f"Konuşmayla çakışma: {len(report['overlap'])}")
print(f"Yerleşen: {len(ads)}/{len(all_clips)}")

out = ads_path.with_suffix(f".eval.{ref.stem.split('.')[-1]}.json" if args.ref else ".eval.json")
out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"-> {out}")

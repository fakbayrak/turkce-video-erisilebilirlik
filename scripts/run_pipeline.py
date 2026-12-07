"""Uçtan uca hat: video -> betimlemeli ses + altyazılı MP4. Kullanım (proje kökünden, göreli yolla):
python scripts/run_pipeline.py data/raw/<klip>.mp4 [--force] [--vlm vertex] [--stage1 video|frames] [--writer vertex] [--fitter deepseek] [--engine eleven]

Mevcut betikleri sırayla çağırır; çıktısı olan adımı atlar (--force hepsini yeniden çalıştırır).
Çıktı: data/processed/<klip>.final.mp4 (betimleme sesi + kapatılabilir Türkçe altyazı izi)."""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

from tvacc.llm import default_model
from tvacc.two_stage import stage1_tag

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--force", action="store_true")
ap.add_argument("--vlm", default="vertex")
ap.add_argument("--stage1", choices=["video", "frames"], default="video")
ap.add_argument("--sparse", action="store_true", help="video günlüğü: seyrek istem (varsayılan sık)")
ap.add_argument("--writer", default="vertex")
ap.add_argument("--fitter", default="deepseek")
ap.add_argument("--engine", default="eleven")
ap.add_argument("--until", help="bu adıma kadar çalış (dahil), sonrasını atla; örn. fit = render öncesi")
ap.add_argument("--min-speakers", type=int)
args = ap.parse_args()


def safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9.-]", "_", name)


video = Path(args.video)
clip = video.stem
interim, processed = Path("data/interim"), Path("data/processed")
transcript = interim / f"{clip}.json"
wav = interim / f"{clip}.wav"
sounds = interim / f"{clip}.sounds.json"
gaps = interim / f"{clip}.gaps.json"
vlm_tag = stage1_tag(args.stage1, args.vlm, dense=not args.sparse)
desc = interim / f"{clip}.desc.{vlm_tag}.json"
fit_model = safe(default_model(args.fitter))
fit = interim / f"{clip}.fit.{vlm_tag}.{fit_model}.json"
ad_mp4 = processed / f"{clip}.ad.{vlm_tag}.{fit_model}.mp4"
srt = processed / f"{clip}.srt"
final = processed / f"{clip}.final.mp4"

py = [sys.executable, "-X", "utf8"]
speakers = ["--min-speakers", str(args.min_speakers)] if args.min_speakers else []
steps = [
    ("transcribe", transcript, py + ["scripts/transcribe.py", str(video), *speakers]),
    ("detect_sounds", sounds, py + ["scripts/detect_sounds.py", str(wav)]),
    ("find_gaps", gaps, py + ["scripts/find_gaps.py", str(video), str(transcript)]),
    ("describe", desc, py + ["scripts/describe_two_stage.py", str(video), str(gaps),
                             "--stage1", args.stage1, *(["--sparse"] if args.sparse else []), "--vlm", args.vlm, "--writer", args.writer, "--engine", args.engine]),
    ("fit", fit, py + ["scripts/fit_descriptions.py", str(desc), "--provider", args.fitter]),
    ("render", ad_mp4, py + ["scripts/render_ad.py", str(video), str(fit), "--engine", args.engine]),
    ("srt", srt, py + ["scripts/make_srt.py", str(transcript), "--sounds", str(sounds), "--out", str(srt)]),
    ("mux", final, ["ffmpeg", "-y", "-loglevel", "error", "-i", str(ad_mp4), "-i", str(srt),
                    "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text",
                    "-metadata:s:s:0", "language=tur", str(final)]),
]

timings = []
dirty = args.force
for name, out, cmd in steps:
    if args.until and name not in [n for n, _, _ in steps[: [n for n, _, _ in steps].index(args.until) + 1]]:
        break
    # Bir adım yeniden çalıştıysa sonrakiler de eski girdiyle kalmasın diye yeniden çalışır.
    if out.exists() and not dirty:
        print(f"[{name}] atlandı, mevcut: {out}")
        timings.append((name, None))
        continue
    dirty = True
    print(f"\n[{name}] {' '.join(cmd)}", flush=True)
    t0 = time.perf_counter()
    rc = subprocess.run(cmd).returncode
    dt = time.perf_counter() - t0
    timings.append((name, dt))
    if rc != 0 or not out.exists():
        sys.exit(f"[{name}] BAŞARISIZ (çıkış {rc}, çıktı {'var' if out.exists() else 'yok'}): {out}")
    print(f"[{name}] {dt:.1f} sn -> {out}")

print("\nÖzet:")
for name, dt in timings:
    print(f"  {name:14s} {'atlandı' if dt is None else f'{dt:7.1f} sn'}")
print(f"  {'toplam':14s} {sum(dt or 0 for _, dt in timings):7.1f} sn -> {final}")

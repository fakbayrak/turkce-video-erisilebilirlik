"""WhisperX ile Türkçe transkript: kelime zaman damgası + konuşmacı ayrımı.

Kullanım:
    python scripts/transcribe.py VIDEO [--start 60 --duration 60] [--names "Haluk, Meltem"]
Çıktı: data/interim/<ad>.json ve <ad>.srt
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

import truststore

# Kaspersky HTTPS denetimi kendi sertifikasını araya koyuyor; Windows sertifika deposunu kullan.
truststore.inject_into_ssl()

import huggingface_hub.file_download as _hf_fd

# Windows'ta HF önbelleği symlink oluştururken WinError 1314 veriyor; dosyaları kopyala.
_hf_fd.are_symlinks_supported = lambda *a, **k: False

from dotenv import load_dotenv

import whisperx
from whisperx.diarize import DiarizationPipeline

ROOT = Path(__file__).resolve().parents[1]


def extract_audio(src: Path, dst: Path, start: float | None, duration: float | None) -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(src)]
    if duration is not None:
        cmd += ["-t", str(duration)]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", str(dst)]
    subprocess.run(cmd, check=True)


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def write_srt(segments: list[dict], path: Path) -> None:
    lines = []
    for i, seg in enumerate(segments, 1):
        speaker = seg.get("speaker", "?")
        lines += [str(i), f"{srt_time(seg['start'])} --> {srt_time(seg['end'])}",
                  f"[{speaker}] {seg['text'].strip()}", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("video", type=Path)
    p.add_argument("--start", type=float)
    p.add_argument("--duration", type=float)
    p.add_argument("--names", help="Karakter adları; Whisper'a initial_prompt olarak verilir")
    p.add_argument("--model", default="large-v3")
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--min-speakers", type=int)
    p.add_argument("--max-speakers", type=int)
    args = p.parse_args()

    load_dotenv(ROOT / ".env")
    token = os.getenv("HF_TOKEN")
    if not token:
        raise SystemExit(".env dosyasında HF_TOKEN boş.")

    out_dir = ROOT / "data" / "interim"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.video.stem + (f"_{int(args.start)}s" if args.start is not None else "")
    wav = out_dir / f"{stem}.wav"
    extract_audio(args.video, wav, args.start, args.duration)

    device = "cuda"
    audio = whisperx.load_audio(str(wav))

    asr_options = {"initial_prompt": args.names} if args.names else None
    model = whisperx.load_model(args.model, device, compute_type="float16",
                                language="tr", asr_options=asr_options)
    result = model.transcribe(audio, batch_size=args.batch_size, language="tr")
    del model

    align_model, meta = whisperx.load_align_model(language_code="tr", device=device)
    result = whisperx.align(result["segments"], align_model, meta, audio, device,
                            return_char_alignments=False)
    del align_model

    diarize = DiarizationPipeline(token=token, device=device)
    turns = diarize(audio, min_speakers=args.min_speakers, max_speakers=args.max_speakers)
    result = whisperx.assign_word_speakers(turns, result)
    # Konuşma bölgeleri: Whisper'ın yazıya dökmediği konuşmaları da boşluk tespitinde korumak için
    vad = [(round(float(r.start), 3), round(float(r.end), 3)) for r in turns.itertuples()]
    (out_dir / f"{stem}.vad.json").write_text(json.dumps(vad), encoding="utf-8")

    (out_dir / f"{stem}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    write_srt(result["segments"], out_dir / f"{stem}.srt")
    print(f"Yazıldı: {out_dir / stem}.json / .srt — {len(result['segments'])} segment")


if __name__ == "__main__":
    main()

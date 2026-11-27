"""Transkript JSON'dan ayrintili SRT uretir.

Kullanim: python scripts/make_srt.py data/interim/<ad>.json [--sounds data/interim/<ad>.sounds.json]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tvacc.subtitles import build_cues, load_json, violations, write_srt  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("--sounds")
    ap.add_argument("--out")
    a = ap.parse_args()
    src = Path(a.transcript)
    data = load_json(src)
    segs = data["segments"] if isinstance(data, dict) else data
    ev = load_json(a.sounds) if a.sounds else None
    cues = build_cues(segs, ev)
    out = Path(a.out) if a.out else Path("data/processed") / f"{src.stem}.srt"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_srt(cues, out)
    print(f"{out}: {len(cues)} kart, ihlaller: {violations(cues)}")


if __name__ == "__main__":
    main()

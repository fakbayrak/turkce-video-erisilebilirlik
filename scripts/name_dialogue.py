"""M1 diyalogdan adlandırma CLI betiği (CPU, deterministik, LLM/GPU yok).

Kullanım:
  .venv\\Scripts\\python.exe scripts/name_dialogue.py --split dev
  .venv\\Scripts\\python.exe scripts/name_dialogue.py --clip sivas_bzOjtoGhtqM_900
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from tvacc.naming import DEFAULT_CAST_DIR, analyze_clip, find_cast_path, load_cast

DEFAULT_SPLITS = Path("data/annotations/splits.json")
DEFAULT_INTERIM = Path("data/interim")


def _load_clips(
    clips_arg: Sequence[str] | None,
    split: str,
    splits_path: Path,
    allow_test: bool,
) -> list[str]:
    splits = json.loads(splits_path.read_text(encoding="utf-8"))
    test_clips = set(splits.get("test", []))
    if clips_arg:
        selected = list(clips_arg)
    else:
        if split == "test" and not allow_test:
            raise PermissionError("Güvenlik kilidi: 'test' split'i için --allow-test bayrağı gereklidir.")
        if split not in splits:
            raise ValueError(f"Geçersiz split: {split} (mevcut: {', '.join(k for k in splits if isinstance(splits[k], list))})")
        selected = list(splits[split])

    blocked = [c for c in selected if c in test_clips and not allow_test]
    if blocked:
        raise PermissionError(
            f"Güvenlik kilidi: test klibi reddedildi ({', '.join(blocked)}). Çalıştırmak için --allow-test gerekir."
        )
    return selected


def _print_summary(res: dict, out_path: Path) -> None:
    d = res["mention_dagilimi"]
    print(
        f"\n=== {res['klip']} (yapim={res['yapim']}, segment={res['toplam_segment']}) ===\n"
        f"  Mentions: seslenme={d['seslenme']}, ucuncu_sahis={d['ucuncu_sahis']}, "
        f"kendini_tanitma={d['kendini_tanitma']}, jenerik_atlanan={d['jenerik_atlanan']}"
    )
    assigned = 0
    for sp, info in sorted(res["speaker_map"].items()):
        if info["ad"] is not None:
            assigned += 1
            extra = f" [{', '.join(info['uyarilar'])}]" if info["uyarilar"] else ""
            print(f"  {sp}: {info['ad']} (durum={info['durum']}, guven={info['guven']:.2f}, yontem={info.get('yontem')}){extra}")
        else:
            cands = ", ".join(f"{a['karakter']}:{a['skor']:.2f}" for a in info["adaylar"]) or "-"
            degil = f" degil={info['degil']}" if info["degil"] else ""
            extra = f" [{', '.join(info['uyarilar'])}]" if info["uyarilar"] else ""
            print(f"  {sp}: null (durum={info['durum']}, adaylar=[{cands}]{degil}){extra}")
    total_sp = len(res["speaker_map"])
    print(f"  Atanan konuşmacı: {assigned}/{total_sp} -> {out_path}")


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="M1 diyalogdan karakter adlandırma (saf kural tabanlı)")
    ap.add_argument("--clip", action="append", help="İşlenecek klip adı (birden çok verilebilir)")
    ap.add_argument("--split", default="dev", help="splits.json içindeki split adı (varsayılan: dev)")
    ap.add_argument("--splits-file", default=str(DEFAULT_SPLITS), help="splits.json yolu")
    ap.add_argument("--cast-dir", default=str(DEFAULT_CAST_DIR), help="data/cast dizini")
    ap.add_argument("--interim-dir", default=str(DEFAULT_INTERIM), help="data/interim dizini")
    ap.add_argument("--allow-test", action="store_true", help="test split'ine/kliplerine açık izin")
    args = ap.parse_args(argv)

    try:
        clips = _load_clips(args.clip, args.split, Path(args.splits_file), args.allow_test)
    except (PermissionError, ValueError) as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        return 2

    interim = Path(args.interim_dir)
    for clip in clips:
        tr_path = interim / f"{clip}.json"
        if not tr_path.is_file():
            print(f"HATA: Transkript bulunamadı: {tr_path}", file=sys.stderr)
            return 1
        cast_path = find_cast_path(clip, args.cast_dir)
        if cast_path is None:
            print(f"HATA: Kadro bulunamadı: {clip} ({args.cast_dir})", file=sys.stderr)
            return 1
        transcript = json.loads(tr_path.read_text(encoding="utf-8"))
        cast = load_cast(cast_path)
        gaps_path = interim / f"{clip}.gaps.json"
        gaps = json.loads(gaps_path.read_text(encoding="utf-8")) if gaps_path.is_file() else None
        result = analyze_clip(clip, transcript, cast, cast_path=cast_path, gaps=gaps)
        out_path = interim / f"{clip}.dialogue_names.json"
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        _print_summary(result, out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

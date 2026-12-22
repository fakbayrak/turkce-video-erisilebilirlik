"""Altın veri etiketleme Excel çalışma kitabı CLI'ı (#18, #19, #20).

Kullanım (openpyxl gerektirir — sistem Python'u ile çalıştır):
  python scripts/gold_workbook.py export --split dev,test
  python scripts/gold_workbook.py export --clip sivas_bzOjtoGhtqM_900
  python scripts/gold_workbook.py validate data/annotations/workbooks/sivas_bzOjtoGhtqM_900.gold.xlsx
  python scripts/gold_workbook.py import data/annotations/workbooks/sivas_bzOjtoGhtqM_900.gold.xlsx --annotator faruk
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tvacc.gold_io import (  # noqa: E402
    DEFAULT_CAST_ROOT,
    DEFAULT_INTERIM_DIR,
    DEFAULT_OUT_DIR,
    DEFAULT_SPLITS_PATH,
    DEFAULT_WORKBOOK_DIR,
    ValidationReport,
    _load_clip_inputs,
    export_workbook,
    import_workbook,
    load_cast_names,
    load_s3_references,
    load_splits,
    read_workbook,
    validate_gold,
)


def _print_report(report: ValidationReport) -> None:
    for issue in report.errors:
        print(issue.format())
    for issue in report.warnings:
        print(issue.format())
    print(f"Özet: {len(report.errors)} hata, {len(report.warnings)} uyarı.")


def _cmd_export(args: argparse.Namespace) -> int:
    if args.clip:
        clips = [args.clip.strip()]
    else:
        splits_data = load_splits(args.splits)
        clips = []
        for raw_sp in args.split.split(","):
            sp = raw_sp.strip()
            if not sp:
                continue
            if sp not in splits_data:
                print(f"Bilinmeyen küme: {sp!r} (mevcut: {sorted(splits_data)})", file=sys.stderr)
                return 2
            for clip in splits_data[sp]:
                if clip not in clips:
                    clips.append(clip)

    if not clips:
        print("Üretilecek klip bulunamadı.", file=sys.stderr)
        return 2

    s3_refs = load_s3_references()
    out_dir = Path(args.out_dir)
    for clip in clips:
        out_path = out_dir / f"{clip}.gold.xlsx"
        try:
            written = export_workbook(
                clip,
                out_path=out_path,
                interim_dir=args.interim_dir,
                cast_root=args.cast_root,
                splits_path=args.splits,
                s3_refs=s3_refs,
                overwrite=args.overwrite,
            )
            print(f"Yazıldı: {written}")
        except FileExistsError as exc:
            print(f"Atlandı (mevcut dosya korundu): {exc}", file=sys.stderr)
            return 1
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    xlsx = Path(args.xlsx)
    data = read_workbook(xlsx, interim_dir=args.interim_dir, cast_root=args.cast_root)
    segments, gaps, clip_dur = _load_clip_inputs(data["klip"], args.interim_dir)
    cast_names = load_cast_names(data["show"], args.cast_root)
    report = validate_gold(
        data,
        cast_names,
        segments,
        gaps,
        clip_dur,
        allow_partial=args.allow_partial,
    )
    _print_report(report)
    return 0 if report.ok else 1


def _cmd_import(args: argparse.Namespace) -> int:
    xlsx = Path(args.xlsx)
    report, written = import_workbook(
        xlsx,
        annotator=args.annotator,
        out_dir=args.out_dir,
        interim_dir=args.interim_dir,
        cast_root=args.cast_root,
        allow_partial=args.allow_partial,
    )
    _print_report(report)
    if not report.ok:
        print("Hata bulunduğu için hiçbir altın JSON dosyası yazılmadı.", file=sys.stderr)
        return 1
    for key, path in written.items():
        print(f"  {key}: {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Altın veri etiketleme çalışma kitabı aracı.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_exp = sub.add_parser("export", help="4 sekmeli altın veri Excel çalışma kitabı üretir.")
    grp = p_exp.add_mutually_exclusive_group(required=True)
    grp.add_argument("--split", help="Virgülle ayrılmış küme adları (ör. dev,test)")
    grp.add_argument("--clip", help="Tek klip adı (ör. sivas_bzOjtoGhtqM_900)")
    p_exp.add_argument("--out-dir", type=Path, default=DEFAULT_WORKBOOK_DIR)
    p_exp.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    p_exp.add_argument("--cast-root", type=Path, default=DEFAULT_CAST_ROOT)
    p_exp.add_argument("--splits", type=Path, default=DEFAULT_SPLITS_PATH)
    p_exp.add_argument("--overwrite", action="store_true", help="Mevcut çalışma kitabının üzerine yaz.")
    p_exp.set_defaults(func=_cmd_export)

    p_val = sub.add_parser("validate", help="Çalışma kitabını kılavuz §4.1 kurallarına göre doğrular.")
    p_val.add_argument("xlsx", type=Path, help="Doğrulanacak .gold.xlsx dosyası")
    p_val.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    p_val.add_argument("--cast-root", type=Path, default=DEFAULT_CAST_ROOT)
    p_val.add_argument("--allow-partial", action="store_true", help="Boş alanları hata yerine uyarı say.")
    p_val.set_defaults(func=_cmd_validate)

    p_imp = sub.add_parser("import", help="Çalışma kitabını doğrular ve 4 altın JSON çıktısını yazar.")
    p_imp.add_argument("xlsx", type=Path, help="İçe aktarılacak .gold.xlsx dosyası")
    p_imp.add_argument("--annotator", default="faruk")
    p_imp.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    p_imp.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    p_imp.add_argument("--cast-root", type=Path, default=DEFAULT_CAST_ROOT)
    p_imp.add_argument("--allow-partial", action="store_true", help="Boş alanları hata yerine uyarı say.")
    p_imp.set_defaults(func=_cmd_import)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

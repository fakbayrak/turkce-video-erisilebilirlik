r"""Kalan boş altın etiket hücrelerini Vertex AI Gemini (silver_vlm) ile doldurma CLI'ı.

Kullanım (gerçek Vertex çağrıları için truststore + openpyxl içeren .venv önerilir):
  .\.venv\Scripts\python.exe scripts/fill_silver_gold.py --clips sivas_bzOjtoGhtqM_3000 teamul_3HFwnZfNlSs_300
  .\.venv\Scripts\python.exe scripts/fill_silver_gold.py --clips sivas_bzOjtoGhtqM_3000 --import --annotator faruk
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
    DEFAULT_WORKBOOK_DIR,
    import_workbook,
)
from tvacc.silver_annotate import (  # noqa: E402
    DEFAULT_RAW_DIR,
    SILVER_MODEL,
    fill_workbook_silver,
)


def _print_summary(summary: dict) -> None:
    hp = summary["human_preserved"]
    sf = summary["silver_filled"]
    rp = summary["repairs"]
    rep = summary["report"]

    print(f"=== {summary['klip']} ({summary['model']}) ===")
    print(f"  Dosya: {summary['xlsx_path']}")
    print(
        "  Korunan insan hücreleri: "
        f"transkript={hp['transcript_rows']}, ad_metin={hp['ad_text_rows']}, "
        f"ad_görünen={hp['ad_gorunen_rows']}, ad_odak={hp['ad_odak_rows']}, ses={hp['sound_rows']}"
    )
    print(
        "  Doldurulan VLM hücreleri: "
        f"transkript={sf['transcript_rows']}, ad_metin={sf['ad_text_rows']}, "
        f"ad_görünen={sf['ad_gorunen_rows']}, ad_odak={sf['ad_odak_rows']}, "
        f"ses={sf['sound_rows']}, kadro_disi_not={sf['kadro_disi_notes']}"
    )
    print(
        "  Onarımlar: "
        f"hece_cagri={rp['syllable_calls']}, hece_duzeltilen={rp['syllable_fixed']}, "
        f"hece_hala_asan={len(rp['syllable_still_over'])}, karakter_norm={rp['char_normalized']}, "
        f"ses_duzeltilen={rp['sound_adjusted']}, ses_birlestirilen={rp['sound_merged']}, "
        f"ses_cakisma_isaret={rp['sound_overlap_flagged']}"
    )
    for item in rp["syllable_still_over"]:
        print(
            f"  [UYARI] Boşluk {item['gap_id']} hâlâ hece sınırını aşıyor: "
            f"{item['syllables']} > {item['max_syl']} ({item['text']!r})"
        )
    for err in rep.errors:
        print(f"  {err.format()}")
    for warn in rep.warnings:
        print(f"  {warn.format()}")
    print(f"  Doğrulama: {len(rep.errors)} hata, {len(rep.warnings)} uyarı.")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Boş altın etiket hücrelerini Vertex AI Gemini (silver_vlm) ile doldurur."
    )
    parser.add_argument(
        "--clips",
        nargs="+",
        required=True,
        help="İşlenecek klip adları (ör. sivas_bzOjtoGhtqM_3000 teamul_3HFwnZfNlSs_300)",
    )
    parser.add_argument("--import", dest="do_import", action="store_true", help="Doğrulama geçerse 4 JSON'a aktar.")
    parser.add_argument("--annotator", default="faruk")
    parser.add_argument("--workbook-dir", type=Path, default=DEFAULT_WORKBOOK_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR)
    parser.add_argument("--cast-root", type=Path, default=DEFAULT_CAST_ROOT)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--model", default=SILVER_MODEL)
    args = parser.parse_args(argv)

    exit_code = 0
    for clip in args.clips:
        xlsx_path = Path(args.workbook_dir) / f"{clip}.gold.xlsx"
        summary = fill_workbook_silver(
            xlsx_path,
            interim_dir=args.interim_dir,
            cast_root=args.cast_root,
            raw_dir=args.raw_dir,
            model=args.model,
        )
        _print_summary(summary)
        if not summary["report"].ok:
            exit_code = 1
            if args.do_import:
                print(f"  Hata bulunduğu için {clip} JSON dosyalarına aktarılmadı.", file=sys.stderr)
            continue

        if args.do_import:
            imp_report, written = import_workbook(
                xlsx_path,
                annotator=args.annotator,
                out_dir=args.out_dir,
                interim_dir=args.interim_dir,
                cast_root=args.cast_root,
                silver_model=args.model,
            )
            if not imp_report.ok:
                for err in imp_report.errors:
                    print(f"  {err.format()}", file=sys.stderr)
                exit_code = 1
                continue
            print("  JSON çıktıları:")
            for key, path in written.items():
                print(f"    {key}: {path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

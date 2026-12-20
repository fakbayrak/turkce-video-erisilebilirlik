"""Sprint #47: Türkçe sıkıştırma işlemleri birleştirme, istatistik, çapraz kontrol ve Excel raporu.

Kullanım:
  .\\.venv\\Scripts\\python.exe scripts/analyze_compress_ops.py --surface-only
  python scripts/analyze_compress_ops.py --from-json data/processed/m3_strateji_ozet.json --out-xlsx data/annotations/m3_strateji_analizi.xlsx
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

COMP_METHODS: tuple[str, ...] = ("llm_fit", "llm_best_of_n", "turna_m3")
LABEL_BOOL_FIELDS: tuple[str, ...] = (
    "zarf_fiil",
    "sifat_zarf_eksiltme",
    "cumle_olay_atma",
    "ekle_yogunlastirma",
    "sozcuk_degistirme",
)


def _import_ops() -> tuple[Any, Any]:
    try:
        from tvacc.compress_ops import merge_and_check, summarize_ops
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        from tvacc.compress_ops import merge_and_check, summarize_ops
    return merge_and_check, summarize_ops


def _load_labels(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        for key in ("labels", "items", "etiketler"):
            if isinstance(raw.get(key), list):
                return raw[key]
    raise ValueError(f"Etiket JSON biçimi tanınmadı (liste bekleniyordu): {path}")


def _fmt(val: Any, pct: bool = False) -> str:
    if val is None:
        return "-"
    if pct:
        return f"{float(val) * 100:.1f}%"
    if isinstance(val, float):
        return f"{val:.4f}"
    return str(val)


def _auto_fit_sheet(ws: Any, max_width: int = 52) -> None:
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        letter = col[0].column_letter
        best = max((len(str(cell.value or "")) for cell in col), default=8)
        ws.column_dimensions[letter].width = min(max_width, max(10, best + 2))


def _write_xlsx(
    out_xlsx: Path,
    summary: dict[str, Any],
    records: list[dict[str, Any]],
    discrepancies: list[dict[str, Any]],
) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    warn_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    info_fill = PatternFill(start_color="E9EDF4", end_color="E9EDF4", fill_type="solid")

    def style_header(ws: Any) -> None:
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # 1. Ozet
    ws_sum = wb.active
    ws_sum.title = "Ozet"
    strat_keys = (
        "zarf_fiil",
        "ozne_dusurme_tam",
        "ozne_dusurme_kisaltma",
        "ozne_dusurme_herhangi",
        "sifat_zarf_eksiltme",
        "cumle_olay_atma",
        "ekle_yogunlastirma",
        "sozcuk_degistirme",
        "anlam_kaymasi_yok",
        "anlam_kaymasi_hafif",
        "anlam_kaymasi_agir",
    )
    sum_headers = [
        "Kırılım",
        "Yöntem",
        "n",
        "n_etiketli",
        "Cümle Düşüşü %",
        "Zarf-Fiil Ekleme (Oto) %",
        "Baş Sözcük Düşüşü %",
        "Ort. Kelime Düşüşü",
        "Ort. Yeni Token Oranı",
        "Ort. Hece Tasarrufu",
        "Yüklem Korundu %",
        "Kip Kayması %",
        "Ort. İşlem Sayısı",
        *[f"{k} (n)" for k in strat_keys],
        *[f"{k} %" for k in strat_keys],
    ]
    ws_sum.append(sum_headers)
    for sub_name, methods in summary["subsets"].items():
        for m in COMP_METHODS:
            st = methods[m]
            ws_sum.append(
                [
                    sub_name,
                    m,
                    st["n"],
                    st["n_labeled"],
                    st["sentence_dropped_rate"],
                    st["zarf_fiil_added_rate"],
                    st["head_token_dropped_rate"],
                    st["mean_word_drop_ratio"],
                    st["mean_novel_token_ratio"],
                    st["mean_syl_saved"],
                    st["kept_verb_rate"],
                    st["tense_shift_rate"],
                    st["mean_ops_per_item"],
                    *[st["strategies"][k]["count"] for k in strat_keys],
                    *[st["strategies"][k]["rate"] for k in strat_keys],
                ]
            )
    style_header(ws_sum)
    _auto_fit_sheet(ws_sum)

    # 2. Anlamlilik
    ws_sig = wb.create_sheet("Anlamlilik")
    ws_sig.append(
        [
            "Kırılım",
            "Karşılaştırma",
            "Test",
            "Metrik",
            "n",
            "a_only / mean_a",
            "b_only / mean_b",
            "diff",
            "ci95_lo",
            "ci95_hi",
            "p",
        ]
    )
    for sub_name, comps in summary["significance"].items():
        for comp_name, payload in comps.items():
            for metric, res in payload["mcnemar"].items():
                ws_sig.append(
                    [
                        sub_name,
                        comp_name,
                        "mcnemar_exact",
                        metric,
                        res["n"],
                        res["a_only"],
                        res["b_only"],
                        round(res["diff"], 4),
                        None,
                        None,
                        round(res["p"], 6),
                    ]
                )
            for metric, res in payload["paired"].items():
                ws_sig.append(
                    [
                        sub_name,
                        comp_name,
                        "paired_bootstrap",
                        metric,
                        res["n"],
                        round(res["mean_a"], 4) if res["mean_a"] is not None else None,
                        round(res["mean_b"], 4) if res["mean_b"] is not None else None,
                        round(res["diff"], 4) if res["diff"] is not None else None,
                        round(res["ci95_lo"], 4) if res["ci95_lo"] is not None else None,
                        round(res["ci95_hi"], 4) if res["ci95_hi"] is not None else None,
                        round(res["p_two_sided"], 6) if res["p_two_sided"] is not None else None,
                    ]
                )
    style_header(ws_sig)
    _auto_fit_sheet(ws_sig)

    # 3. Strateji_Metrik
    ws_lnk = wb.create_sheet("Strateji_Metrik")
    ws_lnk.append(
        [
            "Strateji",
            "Grup",
            "n",
            "BERTScore P",
            "BERTScore R",
            "BERTScore F1",
            "Ort. NLL",
            "TTS 1.0x %",
            "TTS 1.2x %",
            "Hece Uyumu %",
            "Ort. Hece Tasarrufu",
            "Ort. Yeni Token",
        ]
    )
    for strat_name, grp_map in summary["strategy_metric_links"].items():
        for grp_name, stats in grp_map.items():
            if grp_name == "diff_true_minus_false":
                ws_lnk.append(
                    [
                        strat_name,
                        grp_name,
                        None,
                        stats.get("bertscore_P"),
                        stats.get("bertscore_R"),
                        stats.get("bertscore_F1"),
                        stats.get("mean_nll"),
                        stats.get("tts_1x_fit_rate"),
                        stats.get("tts_12x_fit_rate"),
                        None,
                        None,
                        None,
                    ]
                )
            else:
                ws_lnk.append(
                    [
                        strat_name,
                        grp_name,
                        stats.get("n"),
                        stats.get("bertscore_P"),
                        stats.get("bertscore_R"),
                        stats.get("bertscore_F1"),
                        stats.get("mean_nll"),
                        stats.get("tts_1x_fit_rate"),
                        stats.get("tts_12x_fit_rate"),
                        stats.get("syl_fit_rate"),
                        stats.get("mean_syl_saved"),
                        stats.get("mean_novel_token_ratio"),
                    ]
                )
    style_header(ws_lnk)
    _auto_fit_sheet(ws_lnk)

    # 4. Kayitlar
    ws_rec = wb.create_sheet("Kayitlar")
    rec_headers = [
        "clip",
        "id",
        "method",
        "duration",
        "max_syl",
        "original_syl",
        "syl",
        "syl_saved",
        "src_sentences",
        "out_sentences",
        "sentence_dropped",
        "src_words",
        "out_words",
        "word_drop_ratio",
        "src_converbs",
        "out_converbs",
        "added_converbs",
        "zarf_fiil_added",
        "novel_token_ratio",
        "head_token_dropped",
        "kept_verb",
        "tense_shift",
        "label_present",
        *LABEL_BOOL_FIELDS,
        "ozne_dusurme",
        "anlam_kaymasi",
        "ops_count",
        "bertscore_P",
        "bertscore_R",
        "bertscore_F1",
        "nll",
        "fits_1x",
        "fits_fast",
        "original",
        "text",
        "not",
    ]
    ws_rec.append(rec_headers)
    for r in records:
        row_vals = []
        for col_name in rec_headers:
            val = r.get(col_name)
            if isinstance(val, list):
                val = ", ".join(val)
            elif col_name in ("word_drop_ratio", "novel_token_ratio") and isinstance(val, float):
                val = round(val, 4)
            row_vals.append(val)
        ws_rec.append(row_vals)
    style_header(ws_rec)
    _auto_fit_sheet(ws_rec, max_width=56)

    # 5. Tutarsizliklar
    ws_disc = wb.create_sheet("Tutarsizliklar")
    ws_disc.append(["clip", "id", "method", "code", "severity", "detail", "original", "text"])
    for d in discrepancies:
        ws_disc.append([d[k] for k in ("clip", "id", "method", "code", "severity", "detail", "original", "text")])
        fill = warn_fill if d["severity"] == "warning" else info_fill
        for cell in ws_disc[ws_disc.max_row]:
            cell.fill = fill
    style_header(ws_disc)
    _auto_fit_sheet(ws_disc, max_width=56)

    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)


def _print_summary(summary: dict[str, Any], discrepancies: list[dict[str, Any]]) -> None:
    print(f"Toplam kayıt: {summary['n_records']} (etiketli: {summary['n_labeled_records']})")
    for sub_name in ("all_overflow", "short_lt3s", "long_ge3s"):
        print(f"\n=== {sub_name} ===")
        print(
            f"{'Yöntem':<15} {'n':>3} {'Cümle↓':>8} {'ZarfFiil+':>10} {'BaşSöz↓':>8} "
            f"{'YeniTok':>8} {'Kelime↓':>8} {'Hece↓':>7} {'Ortİşl':>7}"
        )
        for m in COMP_METHODS:
            st = summary["subsets"][sub_name][m]
            print(
                f"{m:<15} {st['n']:>3} "
                f"{_fmt(st['sentence_dropped_rate'], True):>8} "
                f"{_fmt(st['zarf_fiil_added_rate'], True):>10} "
                f"{_fmt(st['head_token_dropped_rate'], True):>8} "
                f"{_fmt(st['mean_novel_token_ratio']):>8} "
                f"{_fmt(st['mean_word_drop_ratio'], True):>8} "
                f"{_fmt(st['mean_syl_saved']):>7} "
                f"{_fmt(st['mean_ops_per_item']):>7}"
            )
    if discrepancies:
        n_warn = sum(1 for d in discrepancies if d["severity"] == "warning")
        n_info = len(discrepancies) - n_warn
        print(f"\nÇapraz tutarlılık uyarıları: {len(discrepancies)} (warning={n_warn}, info={n_info})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sprint #47 Türkçe sıkıştırma işlemleri analizi.")
    ap.add_argument("--as3", type=Path, default=Path("data/processed/as3_test_results.json"))
    ap.add_argument("--labels", type=Path, default=Path("data/annotations/m3_strateji_etiketleri.json"))
    ap.add_argument("--surface-only", action="store_true", help="Etiket dosyası olmadan yalnız yüzeysel sinyalleri hesapla.")
    ap.add_argument("--out-json", type=Path, default=Path("data/processed/m3_strateji_ozet.json"))
    ap.add_argument("--from-json", type=Path, default=None, help="Önceden üretilmiş özet JSON'dan yalnız Excel/yazdırma üret (truststore gerekmez).")
    ap.add_argument("--out-xlsx", type=Path, default=None, help="İsteğe bağlı Excel raporu (openpyxl gerektirir).")
    ap.add_argument("--n-boot", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    if args.from_json is not None:
        payload = json.loads(args.from_json.read_text(encoding="utf-8"))
        summary = payload["summary"]
        records = payload["records"]
        discrepancies = payload.get("discrepancies", [])
    else:
        merge_and_check, summarize_ops = _import_ops()
        as3_data = json.loads(args.as3.read_text(encoding="utf-8"))
        items = as3_data["items"]

        labels: list[dict[str, Any]] = []
        mode = "surface_only"
        if args.surface_only:
            mode = "surface_only"
        elif args.labels.exists():
            labels = _load_labels(args.labels)
            mode = "merged"
        else:
            print(
                f"UYARI: Etiket dosyası bulunamadı ({args.labels}); yüzeysel (surface-only) modda devam ediliyor.",
                file=sys.stderr,
            )

        records, discrepancies = merge_and_check(items, labels)
        summary = summarize_ops(records, n_boot=args.n_boot, seed=args.seed)

        payload = {
            "meta": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "mode": mode,
                "as3_path": str(args.as3),
                "labels_path": str(args.labels) if mode == "merged" else None,
                "n_boot": args.n_boot,
                "seed": args.seed,
                "n_records": len(records),
                "n_labeled_records": summary["n_labeled_records"],
                "n_discrepancies": len(discrepancies),
            },
            "summary": summary,
            "discrepancies": discrepancies,
            "records": records,
        }

        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON yazıldı: {args.out_json}")

    if args.out_xlsx is not None:
        try:
            _write_xlsx(args.out_xlsx, summary, records, discrepancies)
            print(f"Excel yazıldı: {args.out_xlsx}")
        except ImportError:
            src_json = args.from_json or args.out_json
            print(
                "UYARI: 'openpyxl' kurulu değil; Excel dosyası atlandı. "
                f"Excel için sistem python'u ile çalıştırın: python scripts/analyze_compress_ops.py --from-json {src_json} --out-xlsx {args.out_xlsx}",
                file=sys.stderr,
            )

    _print_summary(summary, discrepancies)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

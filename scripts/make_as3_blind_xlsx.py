"""AS3 20 boşlukluk kör akıcılık ve anlam korunumu Excel şablonu üretir.

Sistem Python'u ile çalıştır (openpyxl yalnız sistem Python'unda kurulu):
  python scripts/make_as3_blind_xlsx.py
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

COMP_METHODS = ("llm_fit", "llm_best_of_n", "turna_m3")
CLIP_QUOTAS = {
    "sivas_bzOjtoGhtqM_3000": 8,
    "bavul_hYKtmYgIqZo_30": 6,
    "teamul_3HFwnZfNlSs_300": 6,
}

HEADERS = [
    "No",
    "Örnek ID",
    "Klip",
    "Boşluk",
    "Süre (sn)",
    "Hece Sınırı",
    "Orijinal Betimleme",
    "Aday",
    "Sıkıştırılmış Metin",
    "Hece",
    "Akıcılık (1-5)",
    "Anlam Korunumu (1-5)",
    "Not",
]
COL_WIDTHS = {
    "A": 5.0,
    "B": 10.0,
    "C": 25.0,
    "D": 8.0,
    "E": 10.0,
    "F": 11.0,
    "G": 48.0,
    "H": 7.0,
    "I": 44.0,
    "J": 7.0,
    "K": 14.0,
    "L": 20.0,
    "M": 26.0,
}

GUIDE_LINES = [
    "AS3 Kör Akıcılık ve Anlam Korunumu Değerlendirme Kılavuzu",
    "1. Bu dosyada 20 taşan test boşluğu (sivas: 8, bavul: 6, teamul: 6) için 3 sıkıştırma yönteminin çıktıları rastgele A / B / C etiketleriyle karıştırılmıştır (toplam 60 satır). Sistem adları gizlenmiştir.",
    "2. Her satırda Orijinal Betimleme ile Aday (Sıkıştırılmış Metin) karşılaştırılır. Lütfen 'Akıcılık (1-5)' ve 'Anlam Korunumu (1-5)' sütunlarını 1 ile 5 arasında tam sayı ile doldurun.",
    "3. Kısalık tek başına ceza sebebi değildir; hedef, boşluğun hece sınırı içinde doğal ve anlamı koruyan bir betimleme üretmektir.",
    "",
    "Akıcılık Rubriği (1-5):",
    "  5 - Kusursuz, doğal ve akıcı Türkçe sesli betimleme cümlesi.",
    "  4 - Doğal ve anlaşılır; çok küçük bir üslup veya seçim pürüzü var.",
    "  3 - Anlaşılır ama aksak, devrik ya da yapay/robotik duruyor.",
    "  2 - Ağır dilbilgisi/ek hatası, kip kayması veya belirgin anlatım bozukluğu var.",
    "  1 - Bozuk, yarım/kesik, anlaşılmaz ya da boş çıktı.",
    "",
    "Anlam Korunumu Rubriği (1-5):",
    "  5 - Ana görsel eylem ve öz anlam tam korunmuş; yalnız önemsiz ayrıntılar atılmış.",
    "  4 - Ana eylem ve temel katılımcılar korunmuş; küçük bir anlam/ayrıntı kaybı var.",
    "  3 - Ana eylemin bir kısmı korunmuş ama önemli bir unsur/ikinci olay kaybolmuş.",
    "  2 - Ana olay ciddi ölçüde eksik, belirsiz ya da çarpıtılmış.",
    "  1 - Ana eylem tamamen kayıp, yanlış/uydurma bilgi var ya da boş çıktı.",
    "",
    "4. İsteğe bağlı olarak 'Not' sütununa kip kayması, kesik cümle, halüsinasyon veya göze çarpan hata notu ekleyebilirsiniz.",
]


def main() -> None:
    ap = argparse.ArgumentParser(description="AS3 20 boşlukluk kör değerlendirme Excel şablonu.")
    ap.add_argument("--results", default="data/processed/as3_test_results.json")
    ap.add_argument("--out-xlsx", default="data/annotations/as3_akicilik_kor.xlsx")
    ap.add_argument("--out-key", default="data/annotations/as3_akicilik_anahtar.json")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    data = json.loads(Path(args.results).read_text(encoding="utf-8"))
    overflow = [r for r in data["items"] if r.get("is_overflow")]

    by_clip: dict[str, list[dict]] = {}
    for row in sorted(overflow, key=lambda r: (str(r["clip"]), int(r["id"]))):
        by_clip.setdefault(str(row["clip"]), []).append(row)

    rng = random.Random(args.seed)
    selected: list[dict] = []
    for clip, quota in CLIP_QUOTAS.items():
        pool = by_clip.get(clip, [])
        if len(pool) < quota:
            raise ValueError(f"{clip} için yeterli overflow boşluğu yok: {len(pool)} < {quota}")
        picked = rng.sample(pool, quota)
        picked.sort(key=lambda r: int(r["id"]))
        selected.extend(picked)

    key_items: list[dict] = []
    sheet_rows: list[tuple[int, list]] = []
    row_no = 1
    for sample_idx, item in enumerate(selected, start=1):
        ornek_id = f"AS3-{sample_idx:02d}"
        order = list(COMP_METHODS)
        rng.shuffle(order)
        mapping = {label: method for label, method in zip(("A", "B", "C"), order)}
        cand_info = {}
        for label in ("A", "B", "C"):
            method = mapping[label]
            rec = item[method]
            text = (rec.get("text") or "").strip()
            syl = int(rec.get("syl", 0) or 0)
            cand_info[label] = {"method": method, "text": text, "syl": syl}
            sheet_rows.append(
                (
                    sample_idx,
                    [
                        row_no,
                        ornek_id,
                        str(item["clip"]),
                        int(item["id"]),
                        round(float(item["duration"]), 2),
                        int(item["max_syl"]),
                        str(item["original"]),
                        label,
                        text,
                        syl,
                        None,
                        None,
                        None,
                    ],
                )
            )
            row_no += 1

        key_items.append(
            {
                "ornek_id": ornek_id,
                "clip": str(item["clip"]),
                "id": int(item["id"]),
                "duration": round(float(item["duration"]), 3),
                "max_syl": int(item["max_syl"]),
                "original": str(item["original"]),
                "mapping": mapping,
                "candidates": cand_info,
            }
        )

    wb = Workbook()
    ws_g = wb.active
    ws_g.title = "Kılavuz"
    g_align = Alignment(wrap_text=True, vertical="top")
    for idx, line in enumerate(GUIDE_LINES, start=1):
        ws_g.append([line])
        cell = ws_g.cell(idx, 1)
        cell.alignment = g_align
        if idx == 1 or line.endswith("Rubriği (1-5):"):
            cell.font = Font(name="Calibri", size=11, bold=True)
        else:
            cell.font = Font(name="Calibri", size=11)
    ws_g.column_dimensions["A"].width = 115.0
    ws_g.sheet_view.tabSelected = False

    ws_p = wb.create_sheet("Puanlama")
    ws_p.append(HEADERS)
    header_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    for cell in ws_p[1]:
        cell.font = Font(name="Calibri", size=11, bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
    ws_p.row_dimensions[1].height = 28.0

    data_font = Font(name="Calibri", size=11)
    center_align = Alignment(vertical="top", horizontal="center", wrap_text=True)
    left_align = Alignment(vertical="top", horizontal="left", wrap_text=True)
    zebra_fill = PatternFill(start_color="F5F7FA", end_color="F5F7FA", fill_type="solid")

    for excel_row, (sample_idx, vals) in enumerate(sheet_rows, start=2):
        ws_p.append(vals)
        ws_p.row_dimensions[excel_row].height = 48.0
        use_zebra = sample_idx % 2 == 0
        for col_idx in range(1, len(HEADERS) + 1):
            cell = ws_p.cell(excel_row, col_idx)
            cell.font = data_font
            cell.alignment = left_align if col_idx in (3, 7, 9, 13) else center_align
            if use_zebra:
                cell.fill = zebra_fill

    for col_letter, width in COL_WIDTHS.items():
        ws_p.column_dimensions[col_letter].width = width
    ws_p.freeze_panes = "A2"
    ws_p.auto_filter.ref = f"A1:M{len(sheet_rows) + 1}"

    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
    dv.error = "Lütfen 1 ile 5 arasında bir tam sayı girin."
    dv.errorTitle = "Geçersiz Puan"
    ws_p.add_data_validation(dv)
    dv.add(f"K2:L{len(sheet_rows) + 1}")

    ws_p.sheet_view.tabSelected = True
    wb.active = wb.sheetnames.index("Puanlama")

    out_xlsx = Path(args.out_xlsx)
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)

    key_payload = {
        "seed": args.seed,
        "source_results": args.results,
        "clip_quotas": CLIP_QUOTAS,
        "n_gaps": len(key_items),
        "n_rows": len(sheet_rows),
        "methods": list(COMP_METHODS),
        "items": key_items,
    }
    out_key = Path(args.out_key)
    out_key.parent.mkdir(parents=True, exist_ok=True)
    out_key.write_text(json.dumps(key_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Kör şablon yazıldı: {out_xlsx} ({len(key_items)} boşluk, {len(sheet_rows)} puanlama satırı)")
    print(f"Gizli anahtar yazıldı: {out_key}")
    counts = {c: sum(1 for it in key_items if it["clip"] == c) for c in CLIP_QUOTAS}
    print(f"Klip dağılımı: {counts}")


if __name__ == "__main__":
    main()

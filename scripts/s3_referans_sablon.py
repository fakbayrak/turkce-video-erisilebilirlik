"""Referans sesli betimleme şablonu (varsayılan: ön deneme 7 boşluk; --p2: 19 boşluk).
Sistem Python'u ile çalıştır (openpyxl):
  python scripts/s3_referans_sablon.py
  python scripts/s3_referans_sablon.py --p2
Girdi: data/annotations/s3_ondeneme.xlsx, (--p2 için ek: data/annotations/s3_referans_faruk.xlsx),
       data/interim/{klip}.gaps.json
Çıktı: data/annotations/s3_referans_ondeneme_faruk.xlsx (--p2: docs/puanlayici2/s3_referans_puanlayici2.xlsx)"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from s3_puanlama import ts  # noqa: E402
from tvacc.gaps import capacity  # noqa: E402

IN_XLSX = Path("data/annotations/s3_ondeneme.xlsx")
IN_SHEET = "Ön deneme"
FARUK_REF_XLSX = Path("data/annotations/s3_referans_faruk.xlsx")
FARUK_REF_SHEET = "Referans"
INTERIM_DIR = Path("data/interim")
OUT_XLSX = Path("data/annotations/s3_referans_ondeneme_faruk.xlsx")
P2_OUT_XLSX = Path("docs/puanlayici2/s3_referans_puanlayici2.xlsx")

HEADERS = [
    "Klip",
    "Boşluk",
    "Başlangıç (filmde)",
    "Bitiş (filmde)",
    "Süre (sn)",
    "Hece sınırı",
    "Video (YouTube bağlantısı)",
    "Referans betimleme",
    "Not",
]
COL_WIDTHS = {
    "A": 26.0,
    "B": 8.0,
    "C": 14.0,
    "D": 14.0,
    "E": 10.0,
    "F": 11.0,
    "G": 48.0,
    "H": 70.0,
    "I": 30.0,
}
YONERGE_LINES = [
    "Yönerge: referans sesli betimleme (SRL F1 referansı)",
    "1. Her satırdaki YouTube bağlantısından videoyu açın; boşluğun başlangıç/bitiş saatleri filmdeki zamandır.",
    "2. Boşlukta görünen en önemli görsel bilgiyi 1-2 cümleyle, şimdiki zamanda ve nesnel olarak yazın.",
    "3. Hece sınırını aşmayın (sınır boşluğun süresine göre belirlenmiştir).",
    "4. Diyalogda söylenenleri tekrarlamayın.",
    '5. Karakterin adı bilinmiyorsa görünüşüyle anın (ör. "başörtülü kadın").',
    "6. Önem ölçütü docs/s3_puanlama_rubrigi.md ile uyumlu olsun: hikayeyi anlamak için gerekli olan bilgi öncelikli.",
    '7. Yazdıklarınızı "Referans betimleme" sütununa girin; gerekirse "Not" sütununu kullanın.',
]
YONERGE_LINES_P2 = [
    "Yönerge: referans sesli betimleme",
    "1. Her satırdaki YouTube bağlantısından videoyu açın; boşluğun başlangıç/bitiş saatleri filmdeki zamandır.",
    "2. Boşlukta görünen en önemli görsel bilgiyi 1-2 cümleyle, şimdiki zamanda ve nesnel olarak yazın.",
    "3. Hece sınırını aşmayın (sınır boşluğun süresine göre belirlenmiştir).",
    "4. Diyalogda söylenenleri tekrarlamayın.",
    '5. Karakterin adı bilinmiyorsa görünüşüyle anın (ör. "başörtülü kadın").',
    "6. Önem ölçütü: hikayeyi anlamak için gerekli olan görsel bilgi önceliklidir.",
    '7. Yazdıklarınızı "Referans betimleme" sütununa girin; gerekirse "Not" sütununu kullanın.',
    "8. Boşlukta görme engelli izleyiciye aktarılması gereken kayda değer bir görsel eylem/değişiklik yoksa 'Referans betimleme' hücresine (boş) yazabilirsiniz.",
]


def parse_clip(clip: str) -> tuple[str, int]:
    """'{ad}_{video_id}_{ofset}' biçimindeki klip adından (video_id, ofset_sn) döndürür."""
    parts = clip.rsplit("_", 2)
    if len(parts) != 3 or not parts[1]:
        raise ValueError(f"Beklenmeyen klip adı biçimi: {clip}")
    offset = int(parts[2])
    if offset < 0:
        raise ValueError(f"Negatif klip ofseti: {clip}")
    return parts[1], offset


def load_unique_pairs(path: Path, sheet: str = IN_SHEET) -> list[tuple[str, int]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb[sheet]
        rows = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(rows)]
        i_clip = header.index("Klip")
        i_gap = header.index("Boşluk")
        pairs: set[tuple[str, int]] = set()
        for r in rows:
            if r[i_clip] is None or r[i_gap] is None:
                continue
            pairs.add((str(r[i_clip]).strip(), int(r[i_gap])))
    finally:
        wb.close()
    return sorted(pairs)


def build_rows(pairs: list[tuple[str, int]]) -> list[tuple]:
    gaps_by_clip: dict[str, dict[int, dict]] = {}
    out: list[tuple] = []
    for clip, gid in pairs:
        if clip not in gaps_by_clip:
            data = json.loads((INTERIM_DIR / f"{clip}.gaps.json").read_text(encoding="utf-8"))
            gaps_by_clip[clip] = {int(g["id"]): g for g in data}
        if gid not in gaps_by_clip[clip]:
            raise KeyError(f"{clip}.gaps.json içinde boşluk #{gid} bulunamadı")
        g = gaps_by_clip[clip][gid]
        video_id, offset = parse_clip(clip)
        abs_start = offset + float(g["start"])
        abs_end = offset + float(g["end"])
        duration = float(g["duration"])
        # s3_referans_faruk.xlsx ile birebir aynı kural: round(..., 1) sonrası int - 3 ve eleven fast=True kapasitesi
        yt_sec = max(0, int(round(abs_start, 1)) - 3)
        yt_url = f"https://www.youtube.com/watch?v={video_id}&t={yt_sec}s"
        max_syl = capacity(duration, "eleven", fast=True)
        out.append((clip, gid, ts(abs_start), ts(abs_end), round(duration, 1), max_syl, yt_url, None, None))
    return out


def write_template(
    rows: list[tuple],
    out_path: Path,
    yonerge_lines: list[str] = YONERGE_LINES,
) -> None:
    wb = Workbook()

    ws_y = wb.active
    ws_y.title = "Yönerge"
    y_align = Alignment(wrap_text=True, vertical="top")
    for row_idx, line in enumerate(yonerge_lines, start=1):
        ws_y.append([line])
        ws_y.cell(row_idx, 1).alignment = y_align
    ws_y["A1"].font = Font(name="Calibri", size=11, bold=True)
    ws_y.column_dimensions["A"].width = 110.0
    ws_y.sheet_view.tabSelected = False

    ws_r = wb.create_sheet("Referans")
    ws_r.append(HEADERS)
    for c in ws_r[1]:
        c.font = Font(name="Calibri", size=11, bold=True)

    data_font = Font(name="Calibri", size=11)
    link_font = Font(name="Calibri", size=11, color="FF0000FF", underline="single")
    data_align = Alignment(vertical="top", wrap_text=True)

    for row_idx, row in enumerate(rows, start=2):
        ws_r.append(list(row))
        ws_r.row_dimensions[row_idx].height = 60.0
        for col_idx in range(1, len(HEADERS) + 1):
            cell = ws_r.cell(row_idx, col_idx)
            cell.alignment = data_align
            if col_idx == 7:
                cell.hyperlink = row[6]
                cell.font = link_font
            else:
                cell.font = data_font

    for col_letter, width in COL_WIDTHS.items():
        ws_r.column_dimensions[col_letter].width = width
    ws_r.freeze_panes = "A2"

    # Excel açıldığında doğrudan Referans sekmesi aktif olsun
    ws_r.sheet_view.tabSelected = True
    wb.active = wb.sheetnames.index("Referans")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Referans sesli betimleme Excel şablonu üretir.")
    parser.add_argument(
        "--p2",
        action="store_true",
        help="İkinci puanlayıcı için 19 boşlukluk (12 ana + 7 ön deneme) şablonu docs/puanlayici2/ altına üret.",
    )
    args = parser.parse_args()

    if args.p2:
        faruk_pairs = load_unique_pairs(FARUK_REF_XLSX, FARUK_REF_SHEET)
        ondeneme_pairs = load_unique_pairs(IN_XLSX, IN_SHEET)
        assert len(faruk_pairs) == 12, (
            f"{FARUK_REF_XLSX} içinde 12 benzersiz boşluk bekleniyordu, {len(faruk_pairs)} bulundu: {faruk_pairs}"
        )
        assert len(ondeneme_pairs) == 7, (
            f"Ön denemede 7 benzersiz boşluk bekleniyordu, {len(ondeneme_pairs)} bulundu: {ondeneme_pairs}"
        )
        pairs = sorted(set(faruk_pairs) | set(ondeneme_pairs))
        assert len(pairs) == 19, f"P2 için 19 benzersiz boşluk bekleniyordu, {len(pairs)} bulundu"
        out_path = P2_OUT_XLSX
        yonerge_lines = YONERGE_LINES_P2
    else:
        pairs = load_unique_pairs(IN_XLSX)
        assert len(pairs) == 7, f"Ön denemede 7 benzersiz boşluk bekleniyordu, {len(pairs)} bulundu: {pairs}"
        out_path = OUT_XLSX
        yonerge_lines = YONERGE_LINES

    rows = build_rows(pairs)
    write_template(rows, out_path, yonerge_lines=yonerge_lines)
    print(f"{len(rows)} satır -> {out_path}")
    for r in rows:
        print(f"  {r[0]} #{r[1]:2d} | {r[2]} - {r[3]} | {r[4]} sn | {r[5]} hece | {r[6]}")


if __name__ == "__main__":
    main()

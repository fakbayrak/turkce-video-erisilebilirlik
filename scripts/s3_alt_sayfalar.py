"""Ön deneme + 2. puanlayıcı sayfaları. Sistem Python'u: python scripts/s3_alt_sayfalar.py
Girdi: data/annotations/s3_puanlama.xlsx (değişmez). Çıktı: s3_ondeneme.xlsx, s3_puanlayici2.xlsx, s3_alt_kume.json."""
import json
import random
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.datavalidation import DataValidation

A = Path("data/annotations")
SEED, N_PRE, N_MAIN = 2026, 7, 25  # 7 boşluk = 21 satır (20'ye en yakın bütün-boşluk seçimi)


def write(path, sheets, header):
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        ws.append(header)
        for r in rows:
            ws.append(r)
        n = len(rows) + 1
        for f, rg in (("1,2,3,4,5", f"G2:J{n}"), ("A,B,C", f"K2:K{n}")):
            dv = DataValidation(type="list", formula1=f'"{f}"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(rg)
        ws.freeze_panes = "A2"
    wb.save(path)


def main():
    ws = load_workbook(A / "s3_puanlama.xlsx").active
    it = ws.iter_rows(values_only=True)
    header = list(next(it))
    gaps = defaultdict(list)
    for r in it:
        gaps[(r[0], r[1])].append(list(r))
    empty = {k for k, v in gaps.items() if any(x[4] == "(boş)" for x in v)}
    clips = sorted({k[0] for k in gaps})
    rng = random.Random(SEED)
    while True:  # reddetmeli örnekleme: klip başına >=2, en fazla 1 boş-boşluk
        pre = []
        for c in clips:
            pre += rng.sample(sorted(k for k in gaps if k[0] == c), 2)
        rest = sorted(k for k in gaps if k not in pre)
        pre.append(rng.choice(rest))
        if len(empty & set(pre)) <= 1:
            break
    pool = sorted(k for k in gaps if k not in pre)
    main_ = rng.sample(pool, N_MAIN)
    rows = lambda ks: [r for k in sorted(ks) for r in gaps[k]]
    write(A / "s3_ondeneme.xlsx", {"Ön deneme": rows(pre)}, header)
    write(A / "s3_puanlayici2.xlsx", {"Ön deneme": rows(pre), "Asıl": rows(main_)}, header)
    (A / "s3_alt_kume.json").write_text(json.dumps(
        {"seed": SEED, "ondeneme": sorted(pre), "asil": sorted(main_)}, indent=1, ensure_ascii=False), encoding="utf-8")
    for c in clips:
        print(c, "ön deneme", sum(k[0] == c for k in pre), "asıl", sum(k[0] == c for k in main_))
    print("ön deneme satır", len(rows(pre)), "boş-boşluk", len(empty & set(pre)), "| asıl satır", len(rows(main_)))


if __name__ == "__main__":
    main()

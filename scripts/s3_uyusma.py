"""İki+ puanlayıcı uyuşması. Sistem Python'u: python scripts/s3_uyusma.py a.xlsx b.xlsx [...]
Bir puanlayıcının birden çok dosyası "+" ile birleştirilir: s3_ondeneme.xlsx+s3_puanlama_faruk.xlsx
Satır eşleme: (Klip, Boşluk, Kod); tüm sayfalar birleştirilir. Boş puan = eksik. Çıktı: data/processed/s3_uyusma.json"""
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, "src")
from tvacc.agreement import alpha  # noqa: E402

DIMS = {"Doğruluk": 6, "Önem": 7, "Anlaşılırlık": 8}  # sütun indeksi (0-tabanlı)
THRESH = 0.67


def load(paths):
    out = {}
    for ws in (ws for path in paths.split("+") for ws in load_workbook(path, read_only=True).worksheets):
        for r in list(ws.iter_rows(values_only=True))[1:]:
            if r[0] is None:
                continue
            for k, v in list(zip(DIMS, (r[i] for i in DIMS.values()))):
                out.setdefault((r[0], r[1], r[5]), {})[k] = int(v) if v not in (None, "") else None
            best = str(r[9] or "").strip().upper()
            if best in ("A", "B", "C"):  # En iyi: boşluk düzeyinde, hangi satırda olursa
                out.setdefault((r[0], r[1]), {})["En iyi"] = best
            elif best:
                print(f"UYARI: {ws.title} {r[0]} #{r[1]}: 'En iyi' A/B/C değil, atlandı: {r[9]!r}")
    return out


def main(paths):
    raters = [load(p) for p in paths]
    res = {}
    for d in [*DIMS, "En iyi"]:
        keys = {k for r in raters for k, v in r.items() if d in v and (len(k) == 3) == (d != "En iyi")}
        units = [[r.get(k, {}).get(d) for r in raters] for k in sorted(keys)]
        used = sum(sum(x is not None for x in u) >= 2 for u in units)
        a = alpha(units, "nominal" if d == "En iyi" else "ordinal")
        res[d] = {"alpha": a, "birim": used, "dusuk": bool(a < THRESH)}
        print(f"{d:14s} alfa={a:6.3f}  birim={used:3d}  {'ÇAPAYI GÖZDEN GEÇİR' if a < THRESH else 'tamam'}")
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    Path("data/processed/s3_uyusma.json").write_text(
        json.dumps({"dosyalar": paths, "esik": THRESH, "sonuc": res}, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1:])

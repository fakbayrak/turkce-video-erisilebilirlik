"""SRL çıkarımı: ad/fit json (gaps[].text ya da liste[].text) ya da düz metin satırlarından
data/interim/<ad>.srl.json yazar ve özet basar. Kullanım: python scripts/srl_extract.py <dosya> [--n 30] [--ek-olumsuz]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tvacc.srl import extract  # noqa: E402

EL_YAZIMI = ["Kadın kapıyı açmıyor.", "Çocuk yemeği yemeden masadan kalkıyor.",
             "Adam telefona cevap vermiyor.", "Odada kimse yok."]  # olumsuz örnek; çıktıda el_yazimi işaretlenir


def oku(path: Path) -> list[str]:
    if path.suffix != ".json":
        return [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    d = json.loads(path.read_text(encoding="utf-8"))
    items = d["gaps"] if isinstance(d, dict) else d
    return [i["text"] for i in items if i.get("text")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("girdi", nargs="+")
    ap.add_argument("--n", type=int, default=0, help="dosya başına ilk n cümle (0=hepsi)")
    ap.add_argument("--ek-olumsuz", action="store_true", help="el yazımı olumsuz cümleleri ekle")
    ap.add_argument("--ad", help="çıktı adı (varsayılan: ilk dosyanın adı)")
    a = ap.parse_args()
    sents: list[str] = []
    for g in a.girdi:
        s = oku(Path(g))
        sents += s[:a.n] if a.n else s
    n_gercek = len(sents)
    if a.ek_olumsuz:
        sents += EL_YAZIMI
    res = extract(sents)
    for i, r in enumerate(res):
        r["el_yazimi"] = i >= n_gercek
    out = Path("data/interim") / f"{a.ad or Path(a.girdi[0]).stem}.srl.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in res:
        print(("[el] " if r["el_yazimi"] else "") + r["cumle"])
        for f in r["cerceveler"]:
            roller = {k: f[k] for k in ("ozne", "nesne", "alici", "arac", "yer", "zaman") if f[k]}
            print(f"   {f['yuklem']} ({f['yuklem_yuzey']}){' DÜŞÜK-ÖZNE' if f['ozne_dusuk'] else ''}"
                  f"{' OLUMSUZ' if f['olumsuz'] else ''}{' bağlı' if f['bagli'] else ''} {roller}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()

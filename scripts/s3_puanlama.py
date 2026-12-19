"""S3 puanlama sayfası. Sistem Python'u ile çalıştır (openpyxl): python scripts/s3_puanlama.py
Çıktı: data/annotations/s3_puanlama.xlsx (sistem adsız), s3_sistem_anahtari.json (gizli), özet tablo."""
import json
import random
from pathlib import Path

I = Path("data/interim")
CLIPS = ["sivas_bzOjtoGhtqM_3000", "bavul_hYKtmYgIqZo_30", "teamul_3HFwnZfNlSs_300"]
SYS = {"S0": "{c}.fit.qwen3-vl-plus.deepseek-chat.json",
       "S1": "{c}.fit.2a-google_gemini-3.1-pro-preview.deepseek-chat.json",
       "S2": None}  # S2: 2v5-* etiketli tek dosya aranır


def find(c, s):
    if SYS[s]:
        return I / SYS[s].format(c=c)
    m = sorted(I.glob(f"{c}.fit.2v5-*.deepseek-chat.json"))
    return m[-1]


def ts(t):
    m, s = divmod(round(t, 1), 60)  # önce yuvarla: 59.96 -> "01:00.0", "00:60.0" değil
    return f"{int(m):02d}:{s:04.1f}"


def main():
    from openpyxl import Workbook  # geç içe aktarma: srl_score bu modülü openpyxl'siz venv'de içe aktarır
    from openpyxl.worksheet.datavalidation import DataValidation

    rng = random.Random(25)
    rows, key, summ, times = [], {}, [], {}
    for c in CLIPS:
        codes = ["A", "B", "C"]
        rng.shuffle(codes)
        key[c] = dict(zip(codes, SYS))
        data = {s: {g["id"]: g for g in json.loads(find(c, s).read_text(encoding="utf-8"))["gaps"]} for s in SYS}
        ids = sorted(data["S0"])
        gp = {g["id"]: g for g in json.loads((I / f"{c}.gaps.json").read_text(encoding="utf-8"))}
        for s in SYS:
            assert sorted(data[s]) == ids, (c, s)
            d = [g for g in data[s].values() if g.get("text")]
            summ.append((c, s, len(d), len(ids), sum(g["syl"] for g in d) / max(len(d), 1),
                         sum(g["fits"] for g in d) / max(len(d), 1), str(find(c, s))))
        for i in ids:
            order = list(SYS)
            rng.shuffle(order)
            for s in order:
                g = data[s][i]
                code = next(k for k, v in key[c].items() if v == s)
                times[f"{c}|{i}|{code}"] = [g["start"], g["end"]]
                rows.append([c, i, ts(gp[i]["start"]), ts(gp[i]["end"]), g.get("text") or "(boş)", code] + [None] * 5)

    wb = Workbook()
    ws = wb.active
    # rubrik: docs/s3_puanlama_rubrigi.md (2026-12-10 kararı; Zamanlama 2026-12-17 çıkarıldı); "En iyi" boşluk başına bir kez, ilk satıra
    ws.append(["Klip", "Boşluk", "Başlangıç", "Bitiş", "Betimleme", "Kod", "Doğruluk (1-5)", "Önem (1-5)",
               "Anlaşılırlık (1-5)", "En iyi (A/B/C, boşluğun ilk satırı)", "Not"])
    for r in rows:
        ws.append(r)
    n = len(rows) + 1
    for formula, rng_ in (("1,2,3,4,5", f"G2:I{n}"), ("A,B,C", f"J2:J{n}")):
        dv = DataValidation(type="list", formula1=f'"{formula}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(rng_)
    ws.freeze_panes = "A2"
    wb.save("data/annotations/s3_puanlama.xlsx")
    Path("data/annotations/s3_sistem_anahtari.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    Path("data/annotations/s3_zamanlar.json").write_text(json.dumps(times, indent=1), encoding="utf-8")
    print("klip | sistem | dolu/toplam | ort.hece | sığma | dosya")
    for r in summ:
        print(f"{r[0]} | {r[1]} | {r[2]}/{r[3]} | {r[4]:.1f} | {r[5]:.0%} | {r[6]}")


if __name__ == "__main__":
    main()

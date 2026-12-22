"""Şekil 3: S3 insan puanları (yürütücü, 36 satır) ve puanlayıcılar arası Krippendorff alfa (yürütücü-P2, Bavul)."""
import json
import sys
from collections import defaultdict

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403
from openpyxl import load_workbook  # noqa: E402
from tvacc.agreement import alpha  # noqa: E402

A = ROOT / "data/annotations"
KEY = json.loads((A / "s3_sistem_anahtari.json").read_text(encoding="utf-8"))
DIMS = {"Doğruluk": 6, "Önem": 7, "Anlaşılırlık": 8}
ADLAR = {"S0": "Taban", "S1": "Ara", "S2": "Güncel"}  # s3_insan_degerlendirme.md


def oku(f):
    rows = list(load_workbook(A / f, read_only=True).worksheets[0].iter_rows(values_only=True))[1:]
    return {(r[0], r[1], r[5]): {d: r[i] for d, i in DIMS.items()} for r in rows if r[0] and r[6] not in (None, "")}


far, p2 = oku("s3_puanlama_faruk.xlsx"), oku("s3_puanlama_puanlayici2.xlsx")
ort = defaultdict(lambda: defaultdict(list))
for (klip, _, kod), v in far.items():
    for d, x in v.items():
        ort[KEY[klip][kod]][d].append(int(x))
al = {}
for d in DIMS:
    keys = sorted(set(far) & set(p2))
    al[d] = (alpha([[int(far[k][d]), int(p2[k][d])] for k in keys], "ordinal"), len(keys))

fig, (a1, a2) = plt.subplots(1, 2, figsize=(16 * CM, 6.5 * CM), gridspec_kw={"width_ratios": [2.4, 1]})
w = 0.26
for i, s in enumerate(["S0", "S1", "S2"]):
    m = [sum(ort[s][d]) / len(ort[s][d]) for d in DIMS]
    b = a1.bar([j + (i - 1) * w for j in range(3)], m, w, label=f"{ADLAR[s]} (n={len(ort[s]['Doğruluk'])})",
               color=RENK[i], hatch=HATCH[i], edgecolor="black", linewidth=0.5)
    for r, v in zip(b, m):
        a1.text(r.get_x() + w / 2, v + 0.05, tr(v), ha="center", fontsize=7)
a1.set_xticks(range(3), list(DIMS)); a1.set_ylim(1, 5.6); a1.set_ylabel("Ortalama puan (1–5)")
eksen_virgul(a1); a1.legend(fontsize=7, loc="upper center", ncol=3); a1.set_title("Yürütücünün puanları, sistem ortalamaları")
a = [al[d][0] for d in DIMS]
bb = a2.bar(range(3), a, color="#777777", edgecolor="black", linewidth=0.5)
for r, v in zip(bb, a):
    a2.text(r.get_x() + r.get_width() / 2, v + 0.02, tr(v), ha="center", fontsize=7)
a2.axhline(0.67, color="#D55E00", ls="--", lw=1); a2.text(2.45, 0.69, "eşik 0,67", color="#D55E00", fontsize=7, ha="right")
a2.set_xticks(range(3), ["Doğr.", "Önem", "Anlaş."]); a2.set_ylim(0, 1); eksen_virgul(a2)
a2.set_ylabel("Krippendorff α (sıralı)"); a2.set_title(f"Puanlayıcılar arası (n={al['Doğruluk'][1]} satır)")
fig.tight_layout(); kaydet(fig, "s3_insan_puanlari.png")
print({d: (round(x, 2), n) for d, (x, n) in al.items()}, {s: {d: round(sum(v) / len(v), 2) for d, v in ort[s].items()} for s in ort})

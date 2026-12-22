"""Şekil 9: AS1 karakter adlandırma (insan alt kümesi, 67 segment) ve AS2 ablasyonu (insan alt kümesi, n=43).
Kaynak: data/processed/as1_results.json, data/processed/eval_systems.json."""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

P = ROOT / "data/processed"
a1 = json.loads((P / "as1_results.json").read_text(encoding="utf-8"))["sonuc"]["varsayilan"]["toplam_tum"]
ev = json.loads((P / "eval_systems.json").read_text(encoding="utf-8"))
fig, (a, b) = plt.subplots(1, 2, figsize=(16 * CM, 7 * CM), gridspec_kw={"width_ratios": [1, 1.25]})
plt.rcParams.update({"font.size": 9})

# Sol: AS1
kos = [("Diyalog", "konusmaci_a_insan"), ("Fotoğraf", "konusmaci_b_insan"), ("Birleşik", "konusmaci_c_insan")]
met = [("F1", "f1"), ("Kesinlik", "kesinlik"), ("Kapsama", "kapsam")]
w = 0.26
for j, (ml, mk) in enumerate(met):
    v = [a1[k][mk] for _, k in kos]
    xs = [i + (j - 1) * w for i in range(3)]
    a.bar(xs, v, w, color=RENK[j], hatch=HATCH[j], edgecolor="black", linewidth=.5, label=ml)
    for x, y in zip(xs, v): a.text(x, y + .015, tr(y), ha="center", fontsize=7)
a.set_xticks(range(3), [k for k, _ in kos], fontsize=9); a.set_ylim(0, 1); eksen_virgul(a, "y", 1)
a.set_title("AS1: karakter adlandırma (67 segment)", fontsize=9); a.legend(fontsize=7.5, loc="upper left", frameon=False, ncol=3, columnspacing=.8, handlelength=1.2)
a.set_ylim(0, 1.12)

# Sağ: AS2
ks = ["tam", "m2siz", "genis", "m1siz", "m3suz"]
etk = ["Tam", "M2'siz", "Geniş", "M1'siz", "M3'süz"]
met2 = [("chrF", "chrf"), ("SRL F1", "srl_f1")]
w = 0.38
for j, (ml, mk) in enumerate(met2):
    v = [ev["sistemler"][f"abl:{k}"]["summary"][mk]["human"]["mean"] for k in ks]
    xs = [i + (j - .5) * w for i in range(5)]
    cols = [RENK[j] if k == "tam" else "#BBBBBB" for k in ks]
    bars = b.bar(xs, v, w, color=cols, hatch=HATCH[j * 2], edgecolor=["black" if k == "tam" else "#555555" for k in ks], linewidth=[1.4 if k == "tam" else .5 for k in ks])
    for x, y in zip(xs, v): b.text(x, y + .006, tr(y), ha="center", fontsize=7)
    if mk == "chrf":
        for k in ("m2siz", "m1siz"):
            p = ev["eslesmis_tam_vs"][f"abl:{k}"]["human"]["chrf"]["wilcoxon_p"]
            i = ks.index(k); b.text(xs[i], v[i] + .028, f"p={tr(p)}", ha="center", fontsize=7.5, color="#D55E00", fontweight="bold")
b.set_xticks(range(5), etk, fontsize=9); eksen_virgul(b, "y", 2); b.set_ylim(0, .4)
b.set_title("AS2: ablasyon (insan alt kümesi, n=43)", fontsize=9)
from matplotlib.patches import Patch  # noqa: E402
b.legend(handles=[Patch(fc=RENK[0], hatch=HATCH[0], ec="black", label="chrF (tam vurgulu)"), Patch(fc=RENK[1], hatch=HATCH[2], ec="black", label="SRL F1")],
         fontsize=7.5, loc="upper left", frameon=False, ncol=2, columnspacing=.8)
fig.tight_layout(); kaydet(fig, "as1_as2_sonuc.png")

"""Şekil 2: insan-insan tavanı (Faruk-P2) ile 3 sistemin tek referans (Faruk) altındaki metrikleri; 19 boşluk."""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

d = json.loads((ROOT / "data/processed/s3_coklu_referans.json").read_text(encoding="utf-8"))
tav = d["human_human_ceiling"]["birlesik"]
ss = d["slices"]["birlesik"]["system_summary"]
ad = {"S0": "Taban", "S1": "Ara", "S2": "Güncel"}
# (başlık, tavan, {sistem: değer}); SRL mikro F1, diğerleri tümce ortalaması (BLEU/chrF tavan: sent_*)
M = [("SRL F1", tav["srl_v0"]["p2_vs_faruk"]["F1"], {s: ss[s]["srl_micro"]["tek_faruk"]["F1"] for s in ad}),
     ("chrF", tav["bleu_chrf"]["ortalama"]["sent_chrf"], {s: ss[s]["row_means"]["tek_faruk"]["chrf"] for s in ad}),
     ("BERTScore F1", tav["bertscore"]["ortalama"]["F1"], {s: ss[s]["row_means"]["tek_faruk"]["bertscore_f1"] for s in ad}),
     ("BLEU-4", tav["bleu_chrf"]["ortalama"]["sent_bleu"], {s: ss[s]["row_means"]["tek_faruk"]["bleu"] for s in ad})]
fig, axs = plt.subplots(1, 4, figsize=(16 * CM, 5.5 * CM))
for ax, (t, tv, sv) in zip(axs, M):
    v = [tv, *sv.values()]
    for i, x in enumerate(v):
        ax.bar(i, x, color=["#555555", *RENK[:3]][i], hatch=["", *HATCH[:3]][i], edgecolor="black", linewidth=0.5)
        ax.text(i, x + max(v) * 0.02, tr(x), ha="center", fontsize=6.5)
    ax.set_xticks(range(4), ["İnsan\ntavanı", *[ad[s] for s in ad]], fontsize=6.5)
    ax.set_title(t, fontsize=8); ax.set_ylim(0, max(v) * 1.15); eksen_virgul(ax, "y", 2)
axs[0].set_ylabel("Puan (0–1)")
fig.suptitle(f"İnsan–insan tavanı ve sistemler (tek insan referansı, {d['slices']['birlesik']['n_gaps']} boşluk)", fontsize=8.5)
fig.tight_layout(); kaydet(fig, "insan_tavani.png")

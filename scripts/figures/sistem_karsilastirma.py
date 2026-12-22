"""Şekil 10: Modüler hat ve dört uçtan uca modelin insan alt kümesindeki davranış ve kalite ölçüleri.
Kaynak: data/processed/eval_systems.json (scripts/eval_systems.py)."""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

ev = json.loads((ROOT / "data/processed/eval_systems.json").read_text(encoding="utf-8"))["sistemler"]
sis = [("Modüler (tam)", "abl:tam"), ("Modüler (eski)", "modular:son"), ("Gemini 3.1 Pro", "e2e:gemini-3.1-pro"), ("Gemini 3.8 Flash", "e2e:gemini-3.8-flash"),
       ("Qwen3.5-Omni-Plus", "e2e:qwen3.5-omni-plus"), ("Qwen3-Omni-Flash", "e2e:qwen3-omni-flash")]
paneller = [("Davranış", [("Doldurma", "fill"), ("Doğru susma", "silence"), ("Hece sığma", "fit")], 1.15),
            ("Referansla örtüşme", [("chrF", "chrf"), ("BERTScore", "bertscore"), ("SRL F1", "srl_f1")], .8)]
fig, eks = plt.subplots(1, 2, figsize=(16 * CM, 7.5 * CM))
plt.rcParams.update({"font.size": 9})
w = 0.135
for a, (baslik, met, ust) in zip(eks, paneller):
    for j, (ad, k) in enumerate(sis):
        v = [ev[k]["summary"][mk]["human"]["mean"] for _, mk in met]
        xs = [i + (j - 2.5) * w for i in range(len(met))]
        a.bar(xs, v, w, color=RENK[j], hatch=HATCH[j], edgecolor="black", linewidth=1.2 if j == 0 else .4, label=ad)
        for x, y in zip(xs, v): a.text(x, y + .012, tr(y), ha="center", fontsize=5, rotation=90)
    a.set_xticks(range(len(met)), [m for m, _ in met], fontsize=9); a.set_ylim(0, ust); eksen_virgul(a, "y", 1)
    a.set_title(f"{baslik} (insan alt kümesi)", fontsize=9)
h, l = eks[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=6, fontsize=7, frameon=False, columnspacing=.8, handlelength=1.2)
fig.tight_layout(rect=(0, .08, 1, 1)); kaydet(fig, "sistem_karsilastirma.png")

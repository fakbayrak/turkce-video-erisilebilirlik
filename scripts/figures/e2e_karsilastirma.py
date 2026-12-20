"""Şekil 4: #46 uçtan uca çok kipli modeller, 6 klip toplamı. Kaynak: data/interim/e2e/ozet.json."""
import json
import sys
from collections import defaultdict

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

rows = json.loads((ROOT / "data/interim/e2e/ozet.json").read_text(encoding="utf-8"))
ad = {"gemini-3.1-pro": "Gemini 3.1 Pro", "gemini-3.8-flash": "Gemini 3.8 Flash",
      "qwen3.5-omni-plus": "Qwen3.5-Omni-Plus", "qwen3-omni-flash": "Qwen3-Omni-Flash"}
T = defaultdict(lambda: defaultdict(float))
for r in rows:
    t = T[r["model"]]
    if r["cond"] == "bosluklu":
        t["fit_ok"] += r["fit_ok"]; t["fit_n"] += r["fit_n"]; t["gaps"] += r["gaps"]
    else:
        t["ov"] += r["overlap_s"]; t["ad"] += r["ad_s"]
    t["usd"] += r["cost_usd"]
ms = list(ad)
V = [("Hece sığma oranı\n(boşluklu koşul)", [100 * T[m]["fit_ok"] / T[m]["fit_n"] for m in ms], "{}/{}", [(T[m]["fit_ok"], T[m]["fit_n"]) for m in ms]),
     ("Doldurulan boşluk oranı\n(boşluklu koşul)", [100 * T[m]["fit_n"] / T[m]["gaps"] for m in ms], "{}/{}", [(T[m]["fit_n"], T[m]["gaps"]) for m in ms]),
     ("Diyalogla çakışma\n(serbest koşul, betimleme süresi içinde)", [100 * T[m]["ov"] / T[m]["ad"] for m in ms], None, None)]
fig, axs = plt.subplots(1, 3, figsize=(16 * CM, 6.8 * CM))
for ax, (t, v, f, ab) in zip(axs, V):
    bars = ax.bar(range(4), v, color=RENK[:4], hatch=HATCH[:4], edgecolor="black", linewidth=.5)
    for i, (r, x) in enumerate(zip(bars, v)):
        ax.text(i, x + 1.5, tr(x, 0) + "%" if f is None else tr(x, 0) + "%\n" + f.format(int(ab[i][0]), int(ab[i][1])), ha="center", fontsize=6)
    ax.set_xticks(range(4), ["Gemini\n3.1 Pro", "Gemini\n3.8 Flash", "Qwen3.5\nOmni-Plus", "Qwen3\nOmni-Flash"], fontsize=6)
    ax.set_ylim(0, 118 if f else max(v) * 1.35); ax.set_title(t, fontsize=7)
axs[0].set_ylabel("%")
fig.suptitle("Uçtan uca çok kipli modeller (6 klip toplamı)", fontsize=8.5)
fig.tight_layout(); kaydet(fig, "e2e_karsilastirma.png")
print({m: {k: round(v, 3) for k, v in T[m].items()} for m in ms})

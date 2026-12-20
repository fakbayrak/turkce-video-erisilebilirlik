"""Şekil 3: M3 sıkıştırma (taşan 49 boşluk): TTS sığma, anlam korunumu, strateji kullanımı."""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

P = ROOT / "data/processed"
as3 = json.loads((P / "as3_test_results.json").read_text(encoding="utf-8"))["summary"]["overflow"]
st = json.loads((P / "m3_strateji_ozet.json").read_text(encoding="utf-8"))["summary"]["subsets"]["all_overflow"]
N = {"tts_only": "Yalnız TTS\nhızlandırma", "llm_fit": "LLM sığdırma\n(llm_fit)", "llm_best_of_n": "En iyi-5\n(best-of-N)",
     "turna_m3": "TURNA\n(damıtılmış)"}
n = as3["tts_only"]["n"]

fig = plt.figure(figsize=(16 * CM, 12.5 * CM))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.15], hspace=0.55, wspace=0.28)
a = fig.add_subplot(gs[0, 0]); b = fig.add_subplot(gs[0, 1]); c = fig.add_subplot(gs[1, :])
w = 0.38
for j, (k, lab, col, h) in enumerate([("tts_1x_fit_rate", "1,0× hız", RENK[0], ""), ("tts_12x_fit_rate", "≤1,2× hız", RENK[1], "//")]):
    v = [as3[m][k] * 100 for m in N]
    bars = a.bar([i + (j - .5) * w for i in range(4)], v, w, color=col, hatch=h, edgecolor="black", linewidth=.5, label=lab)
    for r, x in zip(bars, v):
        a.text(r.get_x() + w / 2, x + 1.5, tr(x, 0), ha="center", fontsize=6)
a.set_xticks(range(4), list(N.values()), fontsize=5.5); a.set_ylim(0, 128); a.set_ylabel("Boşluğa sığan çıktı (%)")
a.set_title(f"Gerçek TTS ile sığma (n={n})", fontsize=8); a.legend(fontsize=6, loc="upper left", ncol=2)
M = {k: N[k] for k in ["llm_fit", "llm_best_of_n", "turna_m3"]}
bot = [0] * 3
for (key, lab, col, h) in [("anlam_kaymasi_yok", "Anlam korundu", RENK[2], ""), ("anlam_kaymasi_hafif", "Hafif eksik", RENK[1], "//"),
                           ("anlam_kaymasi_agir", "Ağır hata", RENK[5], "xx")]:
    v = [st[m]["strategies"][key]["rate"] * 100 for m in M]
    b.bar(range(3), v, 0.6, bottom=bot, color=col, hatch=h, edgecolor="black", linewidth=.5, label=lab)
    for i, (x, y) in enumerate(zip(v, bot)):
        if x >= 6: b.text(i, y + x / 2, tr(x, 0), ha="center", va="center", fontsize=6.5, bbox=dict(fc="white", ec="none", pad=.5, alpha=.8))
    bot = [p + q for p, q in zip(bot, v)]
b.set_xticks(range(3), list(M.values()), fontsize=5.5); b.set_ylim(0, 100); b.set_ylabel("Çıktıların oranı (%)")
b.set_title("Anlam korunumu (dil hakemi, n=49)", fontsize=8); b.legend(fontsize=5.5, loc="upper center", bbox_to_anchor=(.5, -.28), ncol=3, frameon=False)
S = [("ekle_yogunlastirma", "Ek ile\nyoğunlaştırma"), ("zarf_fiil", "Zarf-fiil\nbirleştirme"), ("sozcuk_degistirme", "Sözcük\ndeğiştirme"),
     ("ozne_dusurme_kisaltma", "Özne\nkısaltma"), ("cumle_olay_atma", "Cümle/olay\natma"), ("sifat_zarf_eksiltme", "Sıfat/zarf\neksiltme")]
w = 0.26
for j, m in enumerate(M):
    v = [st[m]["strategies"][k]["rate"] * 100 for k, _ in S]
    bars = c.bar([i + (j - 1) * w for i in range(len(S))], v, w, color=RENK[j + 3 if j == 0 else j + 3], hatch=HATCH[j], edgecolor="black", linewidth=.5,
                 label=M[m].replace("\n", " "))
    for r, x in zip(bars, v):
        c.text(r.get_x() + w / 2, x + 1.2, tr(x, 0), ha="center", fontsize=5.5)
c.set_xticks(range(len(S)), [s for _, s in S], fontsize=6.5); c.set_ylim(0, 108); c.set_ylabel("Strateji kullanan çıktı (%)")
c.set_title("Dilbilimsel sıkıştırma stratejilerinin kullanım oranı (n=49)", fontsize=8); c.legend(fontsize=6, ncol=3, loc="upper left")
kaydet(fig, "m3_sikistirma.png")

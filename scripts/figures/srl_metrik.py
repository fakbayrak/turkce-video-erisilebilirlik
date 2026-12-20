"""Şekil 8: SRL LLM çıkarımı hakem uzlaşısı (#27). Kaynak: data/annotations/srl_hakem/sonuc.json."""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

s = json.loads((ROOT / "data/annotations/srl_hakem/sonuc.json").read_text(encoding="utf-8"))
n = s["cerceve_cifti"]
fig, (a, b) = plt.subplots(1, 2, figsize=(16 * CM, 6 * CM), gridspec_kw={"width_ratios": [1, 1.2]})
v = [s["uyusan"], s["karar_verilen_ayrisan"], n - s["uyusan"] - s["karar_verilen_ayrisan"]]
lab = [f"İki çıkarım uyuştu", "Ayrıştı, hakem karar verdi", "Ayrıştı, diğer"]
a.barh(range(3), v, color=[RENK[2], RENK[1], "#999999"], hatch=["", "//", ".."], edgecolor="black", linewidth=.5)
for i, x in enumerate(v): a.text(x + 2, i, f"{x} (%{tr(100 * x / n, 0)})", va="center", fontsize=7)
a.set_yticks(range(3), lab, fontsize=7); a.invert_yaxis(); a.set_xlim(0, n * 1.3); a.grid(axis="y", visible=False)
a.set_xlabel("Çerçeve çifti sayısı"); a.set_title(f"Hakem uzlaşısı ({n} çerçeve çifti)", fontsize=8)
d = [100 * s["deepseek_dogruluk"], 100 * s["claude_dogruluk"]]
bars = b.bar(range(2), d, 0.5, color=[RENK[0], RENK[3]], hatch=["", "//"], edgecolor="black", linewidth=.5)
for r, x in zip(bars, d): b.text(r.get_x() + .25, x + 1, f"%{tr(x, 1)}", ha="center", fontsize=7)
b.set_xticks(range(2), ["DeepSeek", "Claude"]); b.set_ylim(0, 100); b.set_ylabel("Tahmini çerçeve doğruluğu (%)")
b.set_title(f"Çıkarım doğruluğu (birlikte yanılma %{tr(100 * s['birlikte_yanilma'], 0)}, n={s['kontrol_n']} kontrol)", fontsize=7.5)
fig.tight_layout(); kaydet(fig, "srl_metrik.png")

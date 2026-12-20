"""Şekil 6: klip başına yüz tespiti sayısı ve adı bulunan tespit oranı. Kaynak: data/interim/*.faces.json."""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

R = []
for f in sorted((ROOT / "data/interim").glob("*.faces.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    det = d["detections"]
    R.append((d["clip"].replace("_", " ").rsplit(" ", 1)[0].split(" ")[0] + (" " + d["clip"].rsplit("_", 1)[1] if d["clip"].startswith("sivas") else ""), len(det), sum(x.get("name") not in (None, "Belirsiz") for x in det), len(d["clusters"])))
fig, (a, b) = plt.subplots(1, 2, figsize=(16 * CM, 5.8 * CM))
x = range(len(R))
a.bar(x, [r[1] for r in R], color=RENK[0], edgecolor="black", linewidth=.5)
for i, r in enumerate(R): a.text(i, r[1] * 1.02, str(r[1]), ha="center", fontsize=6.5)
a.set_xticks(x, [r[0].replace(" ", "\n") for r in R], fontsize=6.5); a.set_ylabel("Yüz tespiti sayısı"); a.set_title("Klip başına tespit", fontsize=8)
o = [100 * r[2] / r[1] for r in R]
b.bar(x, o, color=RENK[2], hatch="//", edgecolor="black", linewidth=.5)
for i, (v, r) in enumerate(zip(o, R)): b.text(i, v + 1.5, tr(v, 0) + "%", ha="center", fontsize=6.5)
b.set_xticks(x, [r[0].replace(" ", "\n") + f"\n({r[3]} küme)" for r in R], fontsize=6.5); b.set_ylim(0, 112)
b.set_ylabel("Adı bulunan tespit (%)"); b.set_title("Kadro eşlemesiyle adlandırılan oran", fontsize=8)
fig.tight_layout(); kaydet(fig, "yuz_kumeleme.png")
print(R)

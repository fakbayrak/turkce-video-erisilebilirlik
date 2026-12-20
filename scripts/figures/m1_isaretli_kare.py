"""Şekil 5: M1 görsel işaretleme örneği (cd klibi, boşluk 1, son kare): işaretsiz ve işaretli kare + iki betimleme."""
import json
import sys
import textwrap

import numpy as np
from PIL import Image

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

KLIP, GAP = "cd_8qpR3Xbqq6A_1416", 1
g = {k: json.loads((ROOT / f"data/interim/m1_marking/{KLIP}.{k}.json").read_text(encoding="utf-8"))["gaps"][GAP]
     for k in ("plain", "marked")}


def kare(p):  # np.fromfile: yol "ğ" içeriyor; PIL de açar ama göreli/ASCII dışı güvenliği için bayt okunur
    import cv2
    im = cv2.imdecode(np.fromfile(ROOT / p.replace("\\", "/"), np.uint8), cv2.IMREAD_COLOR)
    im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    return Image.fromarray(im).resize((640, int(640 * im.shape[0] / im.shape[1])))  # telif: düşük çözünürlük


fig, axs = plt.subplots(2, 2, figsize=(16 * CM, 6 * CM), gridspec_kw={"height_ratios": [3, 0.9], "hspace": 0.05, "wspace": 0.08})
for j, (k, t) in enumerate([("plain", "İşaretsiz kare"), ("marked", "İşaretli kare (adlı, renkli çerçeve)")]):
    axs[0, j].imshow(kare(g[k]["frames"][-1])); axs[0, j].axis("off"); axs[0, j].set_title(t, fontsize=7.5)
    leg = ", ".join(f"{a} ({b})" for a, b in g[k]["legend"]) if k == "marked" else ""
    axs[1, j].axis("off")
    axs[1, j].text(0.02, 0.95, textwrap.fill("Betimleme: “" + g[k]["betimleme"] + "”", 42) + (f"\nLejant: {leg}" if leg else ""),
                   va="top", fontsize=7, transform=axs[1, j].transAxes)
for a in axs[1]: a.grid(False)
kaydet(fig, "m1_isaretli_kare.png")

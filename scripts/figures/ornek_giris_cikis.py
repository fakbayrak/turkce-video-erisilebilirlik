"""Şekil 7: cd klibinden zaman çizelgesi: diyalog, boşluklar, yerleştirilen betimlemeler ve adlı altyazı kartları."""
import json
import re
import sys
import textwrap

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _ortak import *  # noqa: E402,F403

C = "cd_8qpR3Xbqq6A_1416"; I = ROOT / "data/interim"
seg = json.loads((I / f"{C}.json").read_text(encoding="utf-8"))["segments"]
fit = json.loads((I / f"{C}.fit.qwen3-vl-plus.deepseek-chat.json").read_text(encoding="utf-8"))["gaps"]
gaps = json.loads((I / f"{C}.gaps.json").read_text(encoding="utf-8"))
T1 = max(g["end"] for g in gaps) + 4


def sn(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


cues = []
for blk in (I / f"{C}.named.srt").read_text(encoding="utf-8").strip().split("\n\n"):
    ln = blk.split("\n")
    m = re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", ln[1])
    cues.append((sn(*m.groups()[:4]), sn(*m.groups()[4:]), " ".join(ln[2:])))
cues = [c for c in cues if c[0] < T1]
spk = sorted({s["speaker"] for s in seg}); col = {s: RENK[i % 6] for i, s in enumerate(spk)}

fig = plt.figure(figsize=(16 * CM, 8.2 * CM))
ax = fig.add_axes([0.12, 0.52, 0.86, 0.44])
LAN = {"Altyazı": 3, "Diyalog": 2, "Boşluk": 1, "Betimleme": 0}
for c in cues: ax.broken_barh([(c[0], c[1] - c[0])], (3 - .35, .7), facecolor="#dddddd", edgecolor="black", lw=.4)
for s in seg:
    if s["start"] < T1: ax.broken_barh([(s["start"], s["end"] - s["start"])], (2 - .35, .7), facecolor=col[s["speaker"]], edgecolor="black", lw=.4, alpha=.9)
for g in gaps: ax.broken_barh([(g["start"], g["end"] - g["start"])], (1 - .35, .7), facecolor="#888888", edgecolor="black", lw=.4, hatch="//")
for k, g in enumerate(fit):
    ax.broken_barh([(g["start"], g["end"] - g["start"])], (-.35, .7), facecolor="#E69F00", edgecolor="black", lw=.6)
    ax.text(g["start"] + (g["end"] - g["start"]) / 2, 0, str(k + 1), ha="center", va="center", fontsize=7, weight="bold")
ax.set_yticks(list(LAN.values()), list(LAN)); ax.set_xlim(0, T1); ax.set_xlabel("Klip zamanı (sn)"); ax.grid(axis="x", alpha=.3); ax.grid(axis="y", visible=False)
ax.set_title(f"Örnek: {C.split('_')[0]} klibi, 0–{T1:.0f}. saniye (renk = konuşmacı)", fontsize=8)
tx = fig.add_axes([0.02, 0.0, 0.96, 0.38]); tx.axis("off")
sat = ["Yerleştirilen betimlemeler (boşluğa sığacak biçimde kısaltılmış):"]
sat += [f"{k + 1}. [{g['start']:.1f}–{g['end']:.1f} sn, {g['duration']:.1f} sn boşluk] “{g['text']}”" for k, g in enumerate(fit)]
sat += ["", "Adlı altyazı kartları (ilk üçü):"] + [f"[{a:.1f}–{b:.1f} sn] {t}" for a, b, t in cues[:3]]
tx.text(0, 1, "\n".join(textwrap.fill(s, 105, subsequent_indent="    ") for s in sat), va="top", fontsize=7, linespacing=1.5)
kaydet(fig, "ornek_giris_cikis.png")

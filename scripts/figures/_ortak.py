"""Rapor şekilleri için ortak stil: Arial/DejaVu, renk körü dostu (Okabe-Ito) renkler, 200 dpi, ~16 cm genişlik."""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/rapor/sekiller"
sys.path.insert(0, str(ROOT / "src"))
RENK = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"]
HATCH = ["", "//", "..", "xx", "\\\\", "--"]  # gri baskıda ayırt etmek için
CM = 1 / 2.54
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.axisbelow": True, "axes.grid": True, "axes.grid.axis": "y",
                     "grid.alpha": 0.3, "axes.formatter.use_locale": False})


def tr(x, nd=2):
    """Ondalık ayırıcı virgül."""
    return f"{x:.{nd}f}".replace(".", ",")


def kaydet(fig, ad):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / ad, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("yazıldı", OUT / ad)


def eksen_virgul(ax, axis="y", nd=1):
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: tr(v, nd))
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(f)

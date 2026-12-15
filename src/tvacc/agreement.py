"""Krippendorff alfa (saf Python). Veri: birimler listesi, her biri puan listesi (None = eksik)."""
from collections import Counter


def alpha(units, level="ordinal"):
    """level: 'nominal' | 'ordinal' | 'interval'. Birim başına >=2 dolu puan gerekir, diğerleri atlanır."""
    units = [[v for v in u if v is not None] for u in units]
    units = [u for u in units if len(u) >= 2]
    n = Counter(v for u in units for v in u)
    N = sum(n.values())
    cats = sorted(n)
    if N < 2:
        return float("nan")
    # eşleşme (coincidence) matrisi
    o = Counter()
    for u in units:
        m = len(u)
        c = Counter(u)
        for a in c:
            for b in c:
                o[a, b] += c[a] * (c[b] - (a == b)) / (m - 1)
    cum = {}
    s = 0
    for k in cats:
        cum[k] = s
        s += n[k]

    def d2(a, b):
        if a == b:
            return 0.0
        if level == "nominal":
            return 1.0
        if level == "interval":
            return float(a - b) ** 2
        lo, hi = sorted((a, b), key=cats.index)
        return (sum(n[k] for k in cats[cats.index(lo):cats.index(hi) + 1]) - (n[lo] + n[hi]) / 2) ** 2

    do = sum(o[a, b] * d2(a, b) for a in cats for b in cats) / N
    de = sum(n[a] * n[b] * d2(a, b) for a in cats for b in cats) / (N * (N - 1))
    return 1.0 if de == 0 else 1 - do / de

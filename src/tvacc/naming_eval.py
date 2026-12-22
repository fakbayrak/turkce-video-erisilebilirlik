"""AS1 karakter adlandırma deneyi için saf (modelsiz) eşleme ve metrik yardımcıları."""
from __future__ import annotations

from collections import Counter
from typing import Any

SKIP_GOLD = {"", "Belirsiz"}  # doğrusu bilinmeyen altın konuşmacı: değerlendirmeye girmez


def overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def match_segment(g: dict, sys_segs: list[dict], min_frac: float = 0.5) -> int | None:
    """Altın segmentle en çok zaman örtüşen sistem segmentinin indeksi (örtüşme/kısa süre >= min_frac)."""
    best, bi = 0.0, None
    for i, s in enumerate(sys_segs):
        o = overlap(g["start"], g["end"], s["start"], s["end"])
        if o > best:
            best, bi = o, i
    if bi is None:
        return None
    shorter = min(g["end"] - g["start"], sys_segs[bi]["end"] - sys_segs[bi]["start"])
    return bi if shorter > 0 and best / shorter >= min_frac else None


def prf(c: dict[str, int]) -> dict[str, float | None]:
    """Konuşmacı sayaçları {n, named, correct} -> kapsam, kesinlik, doğruluk(=duyarlılık), F1."""
    n, named, ok = c.get("n", 0), c.get("named", 0), c.get("correct", 0)
    cov = named / n if n else None
    p = ok / named if named else None
    r = ok / n if n else None
    f1 = 2 * p * r / (p + r) if p and r else (0.0 if n else None)
    return {"n": n, "kapsam": cov, "kesinlik": p, "duyarlilik": r, "f1": f1}


def add(a: dict[str, int], b: dict[str, int]) -> dict[str, int]:
    out: Counter = Counter(a)
    out.update(b)
    return dict(out)


def speaker_counts(pairs: list[tuple[str, str | None]]) -> dict[str, int]:
    """(altın ad, sistem adı|None) çiftleri -> sayaç. Altın özel kod (DisSes...) için verilen her ad yanlıştır."""
    pairs = [(g, p) for g, p in pairs if g not in SKIP_GOLD]
    return {"n": len(pairs), "named": sum(1 for _, p in pairs if p),
            "correct": sum(1 for g, p in pairs if p and p == g)}


def gap_names(dets: list[dict], t0: float, t1: float, name_of, min_det: int = 2) -> set[str]:
    """[t0,t1] içinde >= min_det tespitle görülen adlar. name_of(det) -> ad|None."""
    c = Counter(n for d in dets if t0 <= d["t"] <= t1 and (n := name_of(d)))
    return {n for n, k in c.items() if k >= min_det}


def face_counts(pairs: list[tuple[set[str], set[str]]]) -> dict[str, int]:
    """(altın küme, tahmin kümesi) çiftleri -> mikro tp/fp/fn."""
    return {"tp": sum(len(g & p) for g, p in pairs), "fp": sum(len(p - g) for g, p in pairs),
            "fn": sum(len(g - p) for g, p in pairs)}


def face_prf(c: dict[str, int]) -> dict[str, float | None]:
    tp, fp, fn = c.get("tp", 0), c.get("fp", 0), c.get("fn", 0)
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else (0.0 if tp + fn else None)
    return {"kesinlik": p, "duyarlilik": r, "f1": f1, **c}

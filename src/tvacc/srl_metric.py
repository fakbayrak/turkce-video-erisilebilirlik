"""SRL çerçeve metriği: aday çerçeveleri referansa karşı P/R/F1.

Çerçeve puanı = yuklem_benz * (0.5 + 0.5 * rol_ort); olumsuzluk uyuşmazlığı -> 0.
  yuklem_benz: lemma eşitse 1, değilse karakter 3-gram F; < YUKLEM_ESIK ise 0.
  rol_ort: ozne/nesne/alici/arac/yer/zaman'dan en az bir tarafta dolu olanların 3-gram F ortalaması
           (biri boşsa 0, ikisi de boşsa rol sayılmaz; hiç rol yoksa rol_ort=1).
Boşluk içinde açgözlü eşleme (en yüksek puan önce). P = eşleşen puan / aday sayısı, R = / referans sayısı.
Aday ve referans ikisi de boşsa skor None (sayılmaz); biri boşsa P=R=F1=0.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable

ROLLER = ("ozne", "nesne", "alici", "arac", "yer", "zaman")
YUKLEM_ESIK = 0.5
N = 3
SimFn = Callable[[str | None, str | None], float]


def lower_tr(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def ngram_f(a: str | None, b: str | None, n: int = N) -> float:
    """Karakter n-gram F1 (chrF benzeri, β=1); kısa metinde tüm dizge tek gram."""
    a, b = lower_tr(a or "").strip(), lower_tr(b or "").strip()
    if not a or not b:
        return 0.0
    def grams(s):
        return Counter(s[i:i + n] for i in range(max(len(s) - n + 1, 1)))
    ga, gb = grams(a), grams(b)
    ov = sum((ga & gb).values())
    if not ov:
        return 0.0
    p, r = ov / sum(ga.values()), ov / sum(gb.values())
    return 2 * p * r / (p + r)


def predicate_sim(
    a: dict,
    b: dict,
    sim_fn: SimFn | None = None,
    threshold: float = YUKLEM_ESIK,
) -> float:
    ay, by = a.get("yuklem"), b.get("yuklem")
    an, bn = lower_tr(ay or "").strip(), lower_tr(by or "").strip()
    if an and an == bn:
        return 1.0
    fn = sim_fn or ngram_f
    s = fn(ay, by)
    return s if s > 0 and s >= threshold else 0.0


def role_sims(a: dict, b: dict, sim_fn: SimFn | None = None) -> dict[str, float]:
    """Yalnız en az bir tarafta dolu roller."""
    fn = sim_fn or ngram_f
    return {r: fn(a.get(r), b.get(r)) for r in ROLLER if a.get(r) or b.get(r)}


def frame_score(
    a: dict,
    b: dict,
    pred_sim_fn: SimFn | None = None,
    role_sim_fn: SimFn | None = None,
    pred_threshold: float = YUKLEM_ESIK,
) -> tuple[float, dict[str, float]]:
    if bool(a.get("olumsuz")) != bool(b.get("olumsuz")):
        return 0.0, {}
    ps = predicate_sim(a, b, sim_fn=pred_sim_fn, threshold=pred_threshold)
    if ps <= 0:
        return 0.0, {}
    rs = role_sims(a, b, sim_fn=role_sim_fn)
    ort = sum(rs.values()) / len(rs) if rs else 1.0
    return ps * (0.5 + 0.5 * ort), rs


def match_gap(
    cand: list[dict],
    ref: list[dict],
    pred_sim_fn: SimFn | None = None,
    role_sim_fn: SimFn | None = None,
    pred_threshold: float = YUKLEM_ESIK,
) -> tuple[float, list[dict[str, float]]]:
    """Açgözlü eşleme; (eşleşen puan toplamı, eşleşen çiftlerin rol benzerlikleri)."""
    pairs = sorted(
        (
            (frame_score(c, r, pred_sim_fn=pred_sim_fn, role_sim_fn=role_sim_fn, pred_threshold=pred_threshold), i, j)
            for i, c in enumerate(cand)
            for j, r in enumerate(ref)
        ),
        key=lambda x: -x[0][0],
    )
    uc, ur, total, roles = set(), set(), 0.0, []
    for (sc, rs), i, j in pairs:
        if sc <= 0 or i in uc or j in ur:
            continue
        uc.add(i), ur.add(j)
        total += sc
        roles.append(rs)
    return total, roles


def score(
    gaps: list[tuple[list[dict], list[dict]]],
    pred_sim_fn: SimFn | None = None,
    role_sim_fn: SimFn | None = None,
    pred_threshold: float = YUKLEM_ESIK,
) -> dict | None:
    """gaps: [(aday_çerçeveleri, referans_çerçeveleri)] boşluk başına. Hepsi boşsa None."""
    nc = sum(len(c) for c, _ in gaps)
    nr = sum(len(r) for _, r in gaps)
    if nc == 0 and nr == 0:
        return None
    tot, rolls = 0.0, []
    for c, r in gaps:
        t, rs = match_gap(
            c,
            r,
            pred_sim_fn=pred_sim_fn,
            role_sim_fn=role_sim_fn,
            pred_threshold=pred_threshold,
        )
        tot += t
        rolls += rs
    p, rec = tot / nc if nc else 0.0, tot / nr if nr else 0.0
    f1 = 2 * p * rec / (p + rec) if p + rec else 0.0
    rol = {k: sum(x[k] for x in rolls if k in x) / n
           for k in ROLLER if (n := sum(1 for x in rolls if k in x))}
    return {"P": p, "R": rec, "F1": f1, "n_aday": nc, "n_ref": nr, "rol": rol}

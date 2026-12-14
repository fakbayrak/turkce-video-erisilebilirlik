"""SRL puanlama: python scripts/srl_score.py [aday=S0,S1,S2] [referans=S2]
Her klipte adayın boşluk betimlemelerini referansınkine karşı çerçeve P/R/F1 ile puanlar (boşluk id'siyle eşler).
Çıktı: data/processed/srl_score.json; çıkarım önbelleği data/interim/srl_cache.json."""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from s3_puanlama import CLIPS, SYS, find  # noqa: E402

from tvacc import srl  # noqa: E402
from tvacc.srl_metric import score  # noqa: E402

CACHE = Path("data/interim/srl_cache.json")


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?…])\s+", (text or "").strip()) if s]


def extract_cached(sents, context, cache):
    """Önbellekte olmayan cümleleri tek toplu çağrıyla çıkarır. Anahtar: cümle + bağlam hash'i."""
    ctx = hashlib.md5("|".join(context[-3:]).encode()).hexdigest()[:8]
    keys = [f"{s}||{ctx}" for s in sents]
    if sents and not all(k in cache for k in keys):
        for k, r in zip(keys, srl.extract(sents, context)):
            cache[k] = r["cerceveler"]
    return [cache[k] for k in keys]


def clip_frames(clip, sysname, cache):
    """{boşluk id: çerçeveler}; bağlam = aynı sistemin önceki boşluk cümleleri."""
    gaps = json.loads(find(clip, sysname).read_text(encoding="utf-8"))["gaps"]
    sents = [(g["id"], s) for g in gaps for s in sentences(g.get("text"))]
    flat = extract_cached([s for _, s in sents], [], cache)  # tek akış: özne taşıma boşluklar arası da işler
    out = {g["id"]: [] for g in gaps}
    for (i, _), f in zip(sents, flat):
        out[i] += f
    return out


def main():
    cands = (sys.argv[1] if len(sys.argv) > 1 else "S0,S1,S2").split(",")
    ref = sys.argv[2] if len(sys.argv) > 2 else "S2"
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    res = {}
    try:
        for c in CLIPS:
            rf = clip_frames(c, ref, cache)
            for s in cands:
                cf = clip_frames(c, s, cache)
                r = score([(cf.get(i, []), rf[i]) for i in rf])
                res[f"{c}|{s}|ref={ref}"] = r
                if r:
                    print(f"{c} {s} vs {ref}: P={r['P']:.2f} R={r['R']:.2f} F1={r['F1']:.2f} "
                          f"({r['n_aday']}/{r['n_ref']}) roller=" + " ".join(f"{k}:{v:.2f}" for k, v in r["rol"].items()))
    finally:
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    out = Path("data/processed/srl_score.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

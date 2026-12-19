"""SRL puanlama: python scripts/srl_score.py [aday=S0,S1,S2] [referans=S2 | referans.xlsx]
Her klipte adayın boşluk betimlemelerini referansınkine karşı çerçeve P/R/F1 ile puanlar (boşluk id'siyle eşler).
Referans bir .xlsx dosyasıysa (ör. data/annotations/s3_referans_faruk.xlsx) yalnız doldurulmuş boşluklar değerlendirilir,
klip toplamlarına ek olarak tüm referans boşlukları üzerinden genel (ALL) ve boşluk bazlı (per_gap) skorlar yazılır.
Çıktı: data/processed/srl_score.json (xlsx için srl_score_human.json); çıkarım önbelleği data/interim/srl_cache.json."""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from s3_puanlama import CLIPS, find  # noqa: E402

from tvacc import srl  # noqa: E402
from tvacc.ref_metrics import load_human_references  # noqa: E402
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


def xlsx_frames(human_refs, clip, cache):
    """İnsan referans metinlerinden {boşluk id: çerçeveler}; yalnızca ardışık boşluklar arasında bağlam ve düşük özne taşır."""
    gmap = human_refs.get(clip, {})
    out, prev_id, ctx_acc, run_ids, run_sent_frames = {}, None, [], [], []

    def _flush():
        if not run_ids:
            return
        srl.carry_subjects(run_sent_frames)
        for gid_, fs in zip(run_ids, run_sent_frames):
            out.setdefault(gid_, []).extend(fs)
        run_ids.clear()
        run_sent_frames.clear()

    for gid in sorted(gmap):
        if prev_id is None or gid != prev_id + 1:
            _flush()
            ctx_acc = []
        sents = sentences(gmap[gid])
        out.setdefault(gid, [])
        frames = [[dict(f) for f in fs] for fs in extract_cached(sents, ctx_acc, cache)]
        for fs in frames:
            run_ids.append(gid)
            run_sent_frames.append(fs)
        ctx_acc = (ctx_acc + sents)[-3:]
        prev_id = gid
    _flush()
    return out


def main():
    cands = (sys.argv[1] if len(sys.argv) > 1 else "S0,S1,S2").split(",")
    ref = sys.argv[2] if len(sys.argv) > 2 else "S2"
    is_xlsx = ref.lower().endswith(".xlsx")
    human_refs = load_human_references(ref) if is_xlsx else None
    ref_tag = Path(ref).stem if is_xlsx else ref
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    res, per_gap = {}, {}
    all_pairs = {s: [] for s in cands}
    try:
        for c in CLIPS:
            rf = xlsx_frames(human_refs, c, cache) if is_xlsx else clip_frames(c, ref, cache)
            if not rf:
                continue
            for s in cands:
                cf = clip_frames(c, s, cache)
                pairs = [(cf.get(i, []), rf[i]) for i in sorted(rf)]
                all_pairs[s] += pairs
                r = score(pairs)
                res[f"{c}|{s}|ref={ref_tag}"] = r
                if r:
                    print(f"{c} {s} vs {ref_tag}: P={r['P']:.2f} R={r['R']:.2f} F1={r['F1']:.2f} "
                          f"({r['n_aday']}/{r['n_ref']}) roller=" + " ".join(f"{k}:{v:.2f}" for k, v in r["rol"].items()))
                if is_xlsx:
                    for i in sorted(rf):
                        per_gap[f"{c}|{i}|{s}"] = score([(cf.get(i, []), rf[i])])
        if is_xlsx:
            for s in cands:
                r = score(all_pairs[s])
                res[f"ALL|{s}|ref={ref_tag}"] = r
                if r:
                    print(f"ALL {s} vs {ref_tag}: P={r['P']:.3f} R={r['R']:.3f} F1={r['F1']:.3f} "
                          f"({r['n_aday']}/{r['n_ref']}) roller=" + " ".join(f"{k}:{v:.2f}" for k, v in r["rol"].items()))
            res["per_gap"] = per_gap
    finally:
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    out = Path("data/processed/srl_score_human.json" if is_xlsx else "data/processed/srl_score.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

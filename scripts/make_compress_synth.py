"""Sıkıştırma verisi üretici: python scripts/make_compress_synth.py --limit 40 --provider qwen --out ... --max-calls 40"""
import argparse
import json
import random
import statistics as st
from pathlib import Path

from tvacc.compress_data import QuotaStop, collect_sources, compress_batch, kept_verb, targets
from tvacc.gaps import count_syllables

ap = argparse.ArgumentParser()
ap.add_argument("--limit", type=int, default=40, help="kaynak cümle sayısı (0 = hepsi)")
ap.add_argument("--provider", default="deepseek")
ap.add_argument("--batch", type=int, default=5)
ap.add_argument("--max-calls", type=int, default=40)
ap.add_argument("--out", default="data/processed/compress_synth.jsonl")
a = ap.parse_args()

src = collect_sources()
random.Random(0).shuffle(src)
rows = [{"kaynak": s, "kaynak_hece": count_syllables(s), "hedef_hece": t, "klip": c, "model": a.provider}
        for c, s in (src[: a.limit] if a.limit else src) for t in targets(count_syllables(s))]
budget, out = [a.max_calls], []
try:
    for i in range(0, len(rows), a.batch):
        out += compress_batch(rows[i:i + a.batch], a.provider, budget)
except QuotaStop:
    print("ÇAĞRI SINIRINDA DURDU")
except Exception as e:  # 429/kota vb.: ücretli yola düşme, dur
    print("HATA, durdu:", type(e).__name__, str(e)[:200])
out = [r for r in out if r["deneme"]]
Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
n = len(out) or 1
print(f"{a.provider}: çift {len(out)}/{len(rows)}, ilk-deneme tuttu {sum(r['tuttu'] and r['deneme']==1 for r in out)/n:.2f}, "
      f"son tuttu {sum(r['tuttu'] for r in out)/n:.2f}, geçerli {sum(r['gecerli'] for r in out)/n:.2f}, "
      f"yüklem korundu {sum(kept_verb(r['kaynak'], r['cikti']) for r in out)/n:.2f}, çağrı {a.max_calls-budget[0]}")
if out:
    e = [r["etiket_hece"] for r in out if r["gecerli"]]
    print("etiket_hece geçerli: n", len(e), "min/medyan/maks", min(e), st.median(e), max(e))

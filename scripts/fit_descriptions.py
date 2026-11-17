"""Betimlemeleri hece kapasitesine sığdırma tabanı. Kullanım:
python scripts/fit_descriptions.py data/interim/<klip>.desc.<vlm>.json [--provider deepseek] [--model M] [--rate fast|normal]"""
import argparse
import json
import re
from pathlib import Path

from tvacc.fit import fit
from tvacc.gaps import capacity
from tvacc.llm import default_model

ap = argparse.ArgumentParser()
ap.add_argument("desc")
ap.add_argument("--provider", default="deepseek")
ap.add_argument("--model")
ap.add_argument("--rate", choices=["fast", "normal"], default="fast")
ap.add_argument("--max-retries", type=int, default=2)
args = ap.parse_args()

model = args.model or default_model(args.provider)
src = Path(args.desc)
data = json.loads(src.read_text(encoding="utf-8"))

results = []
for g in data["gaps"]:
    max_syl = g.get("max_syl") or capacity(g["duration"], data.get("engine", "eleven"), fast=args.rate == "fast")
    r = fit(g["betimleme"], max_syl, args.provider, model, args.max_retries, priority=g.get("onemli_an", ""))
    results.append({**{k: g[k] for k in ("id", "start", "end", "duration")}, **r})
    if r["skipped"]:
        print(f"#{g['id']:02d} ATLANDI ({r['skipped']})")
        continue
    mark = "sığıyor" if r["fits"] else "TAŞIYOR"
    print(f"#{g['id']:02d} {r['original_syl']} -> {r['syl']}/{r['max_syl']} hece, {r['attempts']} deneme, {mark}")
    print(f"    önce : {r['original']}\n    sonra: {r['text']}")

done = [r for r in results if not r["skipped"]]
first = sum(r["fits"] and r["attempts"] <= 1 for r in done)
print(f"Sığan: {sum(r['fits'] for r in done)}/{len(done)} (tek denemede {first}), atlanan: {len(results) - len(done)}")

name = src.name.replace(".desc.", ".fit.").removesuffix(".json")
out = src.with_name(f"{name}.{re.sub(r'[^A-Za-z0-9.-]', '_', model)}.json")
out.write_text(json.dumps({"vlm": data["model"], "provider": args.provider, "model": model, "rate": args.rate,
                           "gaps": results}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"-> {out}")

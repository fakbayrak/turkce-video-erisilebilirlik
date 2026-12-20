"""Sentetik sıkıştırma verisini süzer ve gruplu train/val böler (#39a)."""
from __future__ import annotations

import argparse
import collections
import json
import statistics as st
from pathlib import Path

from tvacc.compress_data import (
    filter_compress_rows,
    format_turna_input,
    load_allowed_clips,
    split_grouped,
)


def _syl_stats(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0, "min": None, "median": None, "max": None}
    vals = [r["etiket_hece"] for r in rows]
    return {"n": len(vals), "min": min(vals), "median": st.median(vals), "max": max(vals)}


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    path.write_text(text, encoding="utf-8")


def _pick_diverse_rejected(samples: list[dict], limit: int = 5) -> list[dict]:
    seen_reasons: set[str] = set()
    picked: list[dict] = []
    for s in samples:
        if s["sebep"] not in seen_reasons:
            seen_reasons.add(s["sebep"])
            picked.append(s)
        if len(picked) >= limit:
            break
    for s in samples:
        if len(picked) >= limit:
            break
        if s not in picked:
            picked.append(s)
    return picked


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default="data/processed/compress_synth.jsonl")
    ap.add_argument("--splits", default="data/annotations/splits.json")
    ap.add_argument("--train-out", default="data/processed/compress_train.jsonl")
    ap.add_argument("--val-out", default="data/processed/compress_val.jsonl")
    ap.add_argument("--report", default="data/processed/compress_filter_report.json")
    ap.add_argument("--val-ratio", type=float, default=0.10)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    raw_rows = [
        json.loads(line)
        for line in Path(a.inp).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    allowed_clips, test_clips = load_allowed_clips(Path(a.splits))
    kept, info = filter_compress_rows(raw_rows, allowed_clips=allowed_clips, test_clips=test_clips)

    for r in kept:
        r["input"] = format_turna_input(r["kaynak"], r["etiket_hece"])

    train, val = split_grouped(kept, val_ratio=a.val_ratio, seed=a.seed)
    train_srcs = {r["kaynak"] for r in train}
    val_srcs = {r["kaynak"] for r in val}
    overlap = len(train_srcs & val_srcs)
    assert overlap == 0, f"train/val kaynak çakışması tespit edildi: {overlap}"

    _write_jsonl(Path(a.train_out), train)
    _write_jsonl(Path(a.val_out), val)

    report = {
        "kaynak_dosya": a.inp,
        "train_dosya": a.train_out,
        "val_dosya": a.val_out,
        "val_ratio": a.val_ratio,
        "seed": a.seed,
        "sayac": info["sayac"],
        "alt_sebepler": info["alt_sebepler"],
        "kalan_benzersiz_kaynak": len(train_srcs | val_srcs),
        "train_satir": len(train),
        "train_benzersiz_kaynak": len(train_srcs),
        "val_satir": len(val),
        "val_benzersiz_kaynak": len(val_srcs),
        "kaynak_cakismasi": overlap,
        "klip_dagilimi": dict(collections.Counter(r["klip"] for r in kept)),
        "kept_verb_orani": round(sum(r["kept_verb"] for r in kept) / len(kept), 4) if kept else 0.0,
        "tuttu_orani": round(sum(bool(r.get("tuttu")) for r in kept) / len(kept), 4) if kept else 0.0,
        "hece_tumu": _syl_stats(kept),
        "hece_train": _syl_stats(train),
        "hece_val": _syl_stats(val),
        "elenen_5_ornek": _pick_diverse_rejected(info["elenen_ornekler"], limit=5),
        "kalan_5_ornek": [
            {
                "input": r["input"],
                "cikti": r["cikti"],
                "kaynak_hece": r["kaynak_hece"],
                "etiket_hece": r["etiket_hece"],
                "kept_verb": r["kept_verb"],
                "tuttu": bool(r.get("tuttu")),
            }
            for r in kept[:5]
        ],
    }
    report_path = Path(a.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("SAYAÇ:", json.dumps(report["sayac"], ensure_ascii=False))
    print("ALT SEBEPLER:", json.dumps(report["alt_sebepler"], ensure_ascii=False))
    print(f"TRAIN: {len(train)} satır / {len(train_srcs)} kaynak | hece={report['hece_train']}")
    print(f"VAL:   {len(val)} satır / {len(val_srcs)} kaynak | hece={report['hece_val']} | çakışma={overlap}")
    print(f"KLİP:  {report['klip_dagilimi']}")
    print(f"kept_verb={report['kept_verb_orani']:.2f}, tuttu={report['tuttu_orani']:.2f}")
    print("\nELENEN 5 ÖRNEK:")
    for s in report["elenen_5_ornek"]:
        print(f"  [{s['sebep']}] {s['kaynak_hece']}->{s['etiket_hece']} | {s['kaynak']} => {s['cikti']}")
    print("\nKALAN 5 ÖRNEK:")
    for s in report["kalan_5_ornek"]:
        print(f"  [{s['kaynak_hece']}->{s['etiket_hece']}] {s['input']} => {s['cikti']}")


if __name__ == "__main__":
    main()

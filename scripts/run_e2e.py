"""#46 uçtan uca çok kipli AD koşusu. Proje kökünden: .venv\\Scripts\\python.exe scripts\\run_e2e.py --probe --model gemini-3.1-pro

--probe: en kısa klipte, koşul (b), tek çağrı; ölçülen maliyetten 12 çağrılık tahmini yazar.
--summary: data/interim/e2e/ozet.json + ozet.md üretir (çağrı yapmaz).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tvacc import omni  # noqa: E402

RESEARCH_EST = {"gemini-3.1-pro": 2.1, "gemini-3.8-flash": 0.7, "qwen3.5-omni-plus": 2.3, "qwen3-omni-flash": 1.1}
PROBE_CLIP = "cd_8qpR3Xbqq6A_1416"  # en kısa klip (90 sn)


def clips(which: str) -> list[str]:
    sp = json.loads((omni.ROOT / "data/annotations/splits.json").read_text(encoding="utf-8"))
    return sp["dev"] + sp["test"] if which == "all" else sp[which]


def summary() -> None:
    rows = omni.summarize()
    (omni.E2E / "ozet.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["| model | klip | koşul | n | bozuk/boş | çakışma sn (oran) | hece sığma | maliyet $ |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        ov = f'{r["overlap_s"]} ({r["overlap_ratio"]})' if "overlap_s" in r else "-"
        fit = f'{r["fit_ok"]}/{r["fit_n"]} ({r["fit_ratio"]}) / {r["gaps"]} boşluk' if "fit_ok" in r else "-"
        md.append(f'| {r["model"]} | {r["clip"]} | {r["cond"]} | {r["n"]} | {r["bad"]} | {ov} | {fit} | {r["cost_usd"]} |')
    for m in sorted({r["model"] for r in rows}):
        md.append(f"\n{m} toplam: {sum(r['cost_usd'] for r in rows if r['model'] == m):.3f} $")
    (omni.E2E / "ozet.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=list(omni.MODELS))
    ap.add_argument("--clip")
    ap.add_argument("--split", choices=["dev", "test", "all"])
    ap.add_argument("--cond", choices=["serbest", "bosluklu", "hepsi"], default="hepsi")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.summary:
        return summary()
    if not a.model:
        ap.error("--model gerekli")
    if a.probe:
        r = omni.run_clip(a.model, PROBE_CLIP, "bosluklu")
        per_sec = r["cost_usd"] / r["duration"]
        total_sec = sum(omni.video_info(c) for c in clips("all"))
        est = per_sec * total_sec * 2  # iki koşul; (a) çıktısı genelde (b)'den uzun, bu yüzden alt sınır sayılır
        print(json.dumps({"model": a.model, "calls": r["calls"], "items": r["items"][:3], "bad": r["bad"],
                          "probe_usd": r["cost_usd"], "est_12_calls_usd": round(est, 3),
                          "research_est": RESEARCH_EST[a.model],
                          "skip_full_run": est > 2 * RESEARCH_EST[a.model]}, ensure_ascii=False, indent=1))
        return
    cl = [a.clip] if a.clip else clips(a.split or "all")
    conds = ["serbest", "bosluklu"] if a.cond == "hepsi" else [a.cond]
    for c in cl:
        for cond in conds:
            try:
                r = omni.run_clip(a.model, c, cond)
                print(f"{a.model} {c} {cond}: {len(r['items'])} betimleme, bozuk {r['bad']}, {r['cost_usd']} $")
            except Exception as e:  # noqa: BLE001 — bir klip düşse de diğerleri koşsun
                print(f"HATA {a.model} {c} {cond}: {type(e).__name__}: {str(e)[:200]}")


if __name__ == "__main__":
    main()

"""#46 uçtan uca + modüler hat + AS2/ablasyon ortak ölçümü (boşluk düzeyi, referans = ref_ad.json).

Çalıştırma (proje kökünden; ablasyon dosyaları sonradan gelince de aynı komut):
  .\\.venv\\Scripts\\python.exe scripts/eval_systems.py [--systems e2e,modular,abl]
Çıktı: data/processed/eval_systems.json. SRL çıkarımı yalnız DeepSeek (önbellekli); LLM hakem yok.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
sys.path.insert(0, "src")
sys.path.insert(0, "scripts")

ANN, INTERIM = Path("data/annotations"), Path("data/interim")
OUT = Path("data/processed/eval_systems.json")
E2E_MODELS = ["gemini-3.1-pro", "gemini-3.8-flash", "qwen3.5-omni-plus", "qwen3-omni-flash"]
ABL = ["tam", "m2siz", "genis", "m1siz"]
MODULAR_TAG = "2v5-gemini-3.1-pro-preview.deepseek-chat"  # README/run_pipeline: son modüler çıktı fit.<vlm>.<llm>.json
METRICS = ["chrf", "bertscore", "bleu", "srl_f1"]
EMPTY = "(boş)"


def clip_list() -> list[str]:
    sp = json.loads((ANN / "splits.json").read_text(encoding="utf-8"))
    return sp["dev"] + sp["test"]


def load_refs(clips: list[str]) -> list[dict]:
    """Her boşluk için {clip, gid, ref, max_syl, subset}; '(boş)' -> ref=''. alan yoksa insan."""
    rows = []
    for c in clips:
        for g in json.loads((ANN / f"{c}.ref_ad.json").read_text(encoding="utf-8"))["gaps"]:
            t = (g.get("text") or "").strip()
            rows.append({"clip": c, "gid": g["gap_id"], "ref": "" if t == EMPTY else t,
                         "max_syl": g.get("max_syl"), "subset": "silver" if g.get("source") == "silver_vlm" else "human"})
    return rows


def _items(d, field: str | None) -> dict[int, str]:
    lst = d if isinstance(d, list) else d.get("gaps") or d.get("items") or []
    out = {}
    for g in lst:
        gid = g["gap_id"] if "gap_id" in g else g["id"]
        t = g.get(field) if field and field in g else g.get("betimleme", g.get("text"))
        out[gid] = (t or "").strip()
    return out


def load_system(name: str, clip: str) -> dict[int, str] | None:
    """Sistem çıktısı {gid: metin}; dosya yoksa None. Eksik boşluk = boş."""
    kind, _, key = name.partition(":")
    if kind == "e2e":
        p, field = INTERIM / "e2e" / key / f"{clip}.bosluklu.json", None
    elif kind == "modular":
        p, field = INTERIM / f"{clip}.fit.{MODULAR_TAG}.json", None
    else:  # abl:<kosul> ; m3suz = tam dosyasının betimleme_ham alanı
        p = INTERIM / "ablation" / ("tam" if key == "m3suz" else key) / f"{clip}.json"
        field = "betimleme_ham" if key == "m3suz" else None
    if not p.exists():
        return None
    return _items(json.loads(p.read_text(encoding="utf-8")), field)


def fill_silence(ref: str, cand: str) -> dict:
    """doldurma: ref dolu iken cand dolu mu; susma: ref boş iken cand boş mu (diğeri None)."""
    return {"fill": bool(cand) if ref else None, "silence": (not cand) if not ref else None}


def split_means(rows: list[dict], key: str) -> dict:
    """insan / gümüş / tümü ortalaması (None'lar atlanır)."""
    out = {}
    for sub, f in (("human", lambda r: r["subset"] == "human"), ("silver", lambda r: r["subset"] == "silver"), ("all", lambda r: True)):
        v = [r[key] for r in rows if f(r) and r.get(key) is not None]
        out[sub] = {"mean": sum(v) / len(v) if v else None, "n": len(v)}
    return out


def score_system(name, refs, texts, bs, frames_of, srl_score):
    from tvacc.gaps import count_syllables
    from tvacc.ref_metrics import bleu_chrf_pair
    rows = []
    for r in refs:
        t = texts.get(r["clip"])
        if t is None:
            continue  # bu klip için sistem dosyası yok
        cand = t.get(r["gid"], "")
        row = {**r, "cand": cand, **fill_silence(r["ref"], cand)}
        row["fit"] = (count_syllables(cand) <= r["max_syl"]) if cand and r["max_syl"] is not None else None
        if r["ref"]:
            pr = bleu_chrf_pair(cand, r["ref"])
            row.update(chrf=pr["chrf"], bleu=pr["bleu"], bertscore=bs[(cand, r["ref"])]["F1"] if cand else 0.0)
            s = srl_score([(frames_of(name, r["clip"], r["gid"], True), frames_of(name, r["clip"], r["gid"], False))])
            row["srl_f1"] = s["F1"] if s else None
        rows.append(row)
    summ = {k: split_means(rows, k) for k in ["fill", "silence", "fit", *METRICS]}
    return rows, summ


def paired(base: list[dict], other: list[dict]) -> dict:
    """tam ile koşul arası eşleştirilmiş fark; chrF/BERTScore Wilcoxon, doldurma McNemar. insan ve tümü."""
    from scipy.stats import wilcoxon
    from tvacc.as3_eval import mcnemar_exact
    b = {(r["clip"], r["gid"]): r for r in base}
    o = {(r["clip"], r["gid"]): r for r in other}
    keys = sorted(set(b) & set(o))
    out = {}
    for sub in ("human", "all"):
        ks = [k for k in keys if sub == "all" or b[k]["subset"] == "human"]
        d = {}
        for m in ("chrf", "bertscore"):
            x = [(o[k][m] - b[k][m]) for k in ks if b[k].get(m) is not None]
            try:
                p = float(wilcoxon(x).pvalue) if any(v != 0 for v in x) else 1.0
            except ValueError:
                p = None
            d[m] = {"n": len(x), "mean_diff": sum(x) / len(x) if x else None, "wilcoxon_p": p}
        fk = [k for k in ks if b[k]["fill"] is not None]
        d["fill"] = mcnemar_exact([bool(b[k]["fill"]) for k in fk], [bool(o[k]["fill"]) for k in fk])
        out[sub] = d
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", default="e2e,modular,abl", help="e2e, modular, abl (tam,m2siz,genis,m1siz,m3suz)")
    a = ap.parse_args()
    want = a.systems.split(",")
    names = ([f"e2e:{m}" for m in E2E_MODELS] if "e2e" in want else []) + (["modular:son"] if "modular" in want else []) \
        + ([f"abl:{c}" for c in ABL + ["m3suz"]] if "abl" in want else [])
    clips = clip_list()
    refs = load_refs(clips)
    texts = {n: {c: t for c in clips if (t := load_system(n, c)) is not None} for n in names}
    texts = {n: t for n, t in texts.items() if t}
    missing = [n for n in names if n not in texts]

    from srl_score import CACHE, xlsx_frames
    from tvacc import srl
    from tvacc.ref_metrics import bertscore_pairs, BERTURK_LAYER, BERTURK_MODEL
    from tvacc.srl_metric import score
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    n0, calls = len(cache), [0]
    orig = srl.extract

    def counting(sents, context=(), **kw):
        calls[0] += 1
        return orig(sents, context, **kw)
    srl.extract = counting

    def frames_for(txt: dict[str, dict[int, str]]):
        return {c: xlsx_frames(txt, c, cache) for c in txt}
    ref_txt = {c: {r["gid"]: r["ref"] for r in refs if r["clip"] == c} for c in clips}
    ref_fr = frames_for(ref_txt)
    cand_fr = {n: frames_for({c: {r["gid"]: t[c].get(r["gid"], "") for r in refs if r["clip"] == c} for c in t}) for n, t in texts.items()}
    if True:
        if len(cache) > n0:  # başka süreç yazmış olabilir: birleştirerek yaz
            cur = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
            CACHE.write_text(json.dumps({**cur, **cache}, ensure_ascii=False), encoding="utf-8")

    def frames_of(name, clip, gid, is_cand):
        return (cand_fr[name] if is_cand else ref_fr)[clip].get(gid, [])

    pairs = sorted({(r["cand"], r["ref"]) for n in texts for r in [
        {"cand": texts[n][q["clip"]].get(q["gid"], ""), "ref": q["ref"]} for q in refs if q["clip"] in texts[n]] if r["cand"] and r["ref"]})
    bs = dict(zip(pairs, bertscore_pairs(pairs, model_name=BERTURK_MODEL, layer=BERTURK_LAYER)))

    res, allrows = {}, {}
    for n in texts:
        rows, summ = score_system(n, refs, texts[n], bs, frames_of, score)
        allrows[n] = rows
        res[n] = {"clips": sorted(texts[n]), "n_gaps": len(rows), "summary": summ}
    paired_res = {}
    if "abl:tam" in allrows:
        for n in allrows:
            if n.startswith("abl:") and n != "abl:tam":
                paired_res[n] = paired(allrows["abl:tam"], allrows[n])

    serbest = {}
    if (INTERIM / "e2e" / "ozet.json").exists():
        for e in json.loads((INTERIM / "e2e" / "ozet.json").read_text(encoding="utf-8")):
            if e.get("cond") == "serbest":
                s = serbest.setdefault(e["model"], {"overlap_s": 0.0, "ad_s": 0.0, "n_clips": 0})
                s["overlap_s"] += e.get("overlap_s") or 0
                s["ad_s"] += e.get("ad_s") or 0
                s["n_clips"] += 1
        for s in serbest.values():
            s["overlap_ratio"] = s["overlap_s"] / s["ad_s"] if s["ad_s"] else None
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out = {"n_gaps_ref": {s: sum(1 for r in refs if r["subset"] == s) for s in ("human", "silver")},
           "uyari": "silver referanslar Gemini 3.1 Pro ile üretildi; Gemini tabanlı sistemler orada kayrılır, ana sonuç insan alt kümesi.",
           "modular_dosya": MODULAR_TAG, "deepseek_srl_cagri": calls[0], "yeni_srl_onbellek_anahtari": len(cache) - n0,
           "eksik_sistemler": missing, "sistemler": res, "eslesmis_tam_vs": paired_res, "e2e_serbest_cakisma": serbest,
           "gaplar": allrows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"DeepSeek SRL çağrısı: {calls[0]}; eksik sistem: {missing}; yazıldı: {OUT}")
    for n, r in res.items():
        h = r["summary"]
        f = lambda k: (lambda v: "—" if v is None else f"{v:.3f}")(h[k]["human"]["mean"])
        print(f"{n:28s} n={r['n_gaps']:3d} insan: dold={f('fill')} sus={f('silence')} sığ={f('fit')} chrF={f('chrf')} BS={f('bertscore')} BLEU={f('bleu')} SRL={f('srl_f1')}")


if __name__ == "__main__":
    main()

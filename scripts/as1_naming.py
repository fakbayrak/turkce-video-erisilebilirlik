"""AS1 (#37) karakter adlandırma deneyi -> data/processed/as1_results.json

  .venv\\Scripts\\python.exe scripts/as1_naming.py
Koşullar: (a) yalnız diyalog, (b) yalnız kadro fotoğrafı, (c) birleşim; ayrıca altın girdili (a)/(c).
Yüz gömmeleri data/processed/as1_cache/ altında önbelleklenir (ilk koşuda GPU/InsightFace gerekir).
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tvacc import faces as F  # noqa: E402
from tvacc.active_speaker import build, speaker_names  # noqa: E402
from tvacc.naming import analyze_clip, find_cast_path, load_cast  # noqa: E402
from tvacc.naming_eval import (add, face_counts, face_prf, gap_names, match_segment, prf,  # noqa: E402
                               speaker_counts)

ANN, INTERIM, RAW = Path("data/annotations"), Path("data/interim"), Path("data/raw")
OUT, CACHE = Path("data/processed/as1_results.json"), Path("data/processed/as1_cache")
SIMS = [0.30, 0.35, 0.40, 0.45, 0.50, 0.55]
MARGINS = [0.02, 0.05, 0.10]
MIN_DET = 2  # boşlukta bir adın sayılması için en az tespit (2 fps'te tek kare gürültüsünü eler)
SUBSETS = ("insan", "gumus")


def jl(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def subset(rec: dict) -> str:
    return "gumus" if rec.get("source") == "silver_vlm" else "insan"


_APP: dict = {}


def load_dets(clip: str, cast: dict, cast_dir: Path):
    f = CACHE / f"{clip}.npz"
    if not f.exists():
        if "app" not in _APP:
            _APP["app"], _ = F.load_face_analysis((640, 640))
        app = _APP["app"]
        cembs = F.build_cast_embeddings(app, cast_dir, cast)
        dets = F.detect_video(app, RAW / f"{clip}.mp4")
        CACHE.mkdir(parents=True, exist_ok=True)
        np.savez(f, t=[d["t"] for d in dets], bbox=[d["bbox"] for d in dets],
                 score=[d["det_score"] for d in dets], emb=np.stack([d["emb"] for d in dets]),
                 names=list(cembs), cmat=np.stack(list(cembs.values())) if cembs else np.zeros((0, 512), np.float32))
    z = np.load(f)
    dets = [{"t": float(t), "bbox": list(b), "det_score": float(s), "emb": e}
            for t, b, s, e in zip(z["t"], z["bbox"], z["score"], z["emb"])]
    return dets, {n: v for n, v in zip(z["names"].tolist(), z["cmat"])}


def face_obj(dets, cembs, sim, margin):
    ds = [dict(d) for d in dets]
    res = F.assign_all(ds, cembs, sim, margin)
    return {"clusters": res["clusters"], "detections": ds, "cast_names": sorted(cembs)}


def load_clip(clip: str) -> dict:
    cp = find_cast_path(clip)
    cast = load_cast(cp)
    tr = jl(INTERIM / f"{clip}.json")
    tg = {s["segment_id"]: s for s in jl(ANN / f"{clip}.transcript_gold.json")["segments"]}
    ch = jl(ANN / f"{clip}.characters.json")
    gold = []
    for k in ch["konusmacilar"]:
        t = tg[k["segment_id"]]
        if t["halusinasyon"] or not k["konusmaci"]:
            continue
        gold.append({"id": k["segment_id"], "start": t["start"], "end": t["end"], "text": t["gold_text"],
                     "name": k["konusmaci"], "source": subset(k)})
    dets, cembs = load_dets(clip, cast, cp.parent)
    dm = analyze_clip(clip, tr, cast, cast_path=cp)["speaker_map"]
    # altın girdi: konuşmacı kimliği gizlenir (ad yerine S0, S1... etiketi), sınırlar ve metin altından
    labels: dict[str, str] = {}
    for g in gold:
        g["label"] = labels.setdefault(g["name"], f"S{len(labels)}")
    tr_g = {"segments": [{"start": g["start"], "end": g["end"], "text": g["text"], "speaker": g["label"]} for g in gold]}
    dm_g = analyze_clip(clip, tr_g, cast, cast_path=cp)["speaker_map"]
    return {"clip": clip, "cast": cast, "tr": tr, "gold": gold, "gaps": ch["bosluklar"], "dets": dets, "cembs": cembs,
            "dm": {s: i["ad"] if i["durum"] == "atandi" else None for s, i in dm.items()},
            "tr_g": tr_g, "dm_g": dm_g,
            "cast_all": {c["ad"] for c in cast["karakterler"]}}


def evaluate(c: dict, sim: float, margin: float, errors: list | None = None) -> dict:
    fo = face_obj(c["dets"], c["cembs"], sim, margin)
    tr, gold = c["tr"], c["gold"]
    res_b, res_c = build(c["clip"], tr, fo, {}), build(c["clip"], tr, fo, c["dm"] and {
        s: {"ad": n, "durum": "atandi"} for s, n in c["dm"].items() if n})
    maps = {"a": c["dm"], "b": speaker_names(res_b), "c": speaker_names(res_c)}
    sys_segs = [s for s in tr["segments"] if s.get("speaker")]
    out: dict = {}
    for cond, m in maps.items():
        for sub in SUBSETS:
            pairs = []
            for g in gold:
                if g["source"] != sub:
                    continue
                i = match_segment(g, sys_segs)
                pred = m.get(sys_segs[i]["speaker"]) if i is not None else None
                pairs.append((g["name"], pred))
                if errors is not None and cond == "c" and pred and pred != g["name"] and g["name"] not in ("Belirsiz",):
                    errors.append({"klip": c["clip"], "start": g["start"], "end": g["end"], "metin": g["text"],
                                   "altin": g["name"], "sistem": pred, "sistem_speaker": sys_segs[i]["speaker"]})
            out[f"konusmaci_{cond}_{sub}"] = speaker_counts(pairs)
    # altın girdili koşu
    tr_g = c["tr_g"]
    dm_g = {s: i["ad"] if i["durum"] == "atandi" else None for s, i in c["dm_g"].items()}
    res_cg = build(c["clip"], tr_g, fo, {s: {"ad": n, "durum": "atandi"} for s, n in dm_g.items() if n})
    for cond, m in (("a", dm_g), ("c", speaker_names(res_cg))):
        for sub in SUBSETS:
            out[f"konusmaci_altin_{cond}_{sub}"] = speaker_counts(
                [(g["name"], m.get(g["label"])) for g in gold if g["source"] == sub])
    # boşluktaki görünen karakterler
    cl_c = {int(k): v["ad"] for k, v in res_c["kumeler"].items()}
    nm_b = lambda d: d["name"] if d["name"] != F.UNKNOWN else None  # noqa: E731
    nm_c = lambda d: cl_c.get(d["cluster"])  # noqa: E731
    photo = set(fo["cast_names"])
    for cond, nm in (("b", nm_b), ("c", nm_c)):
        for sub in SUBSETS:
            gs = [g for g in c["gaps"] if subset({"source": g.get("source")}) == sub]
            pr = [({n for n in g["gorunen_karakterler"] if n in c["cast_all"]},
                   gap_names(fo["detections"], g["start"], g["end"], nm, MIN_DET)) for g in gs]
            out[f"yuz_{cond}_{sub}"] = face_counts(pr)
            out[f"yuz_{cond}_fotolu_{sub}"] = face_counts([(a & photo, b) for a, b in pr])
    return out


def total(per_clip: dict, clips: list[str]) -> dict:
    keys = {k for cl in clips for k in per_clip[cl]}
    return {k: {kk: sum(per_clip[cl][k][kk] for cl in clips if k in per_clip[cl]) for kk in per_clip[clips[0]][k]}
            for k in keys}


def metrics(counts: dict) -> dict:
    return {k: (face_prf(v) if k.startswith("yuz") else prf(v)) for k, v in sorted(counts.items())}


def main() -> None:
    sp = jl(ANN / "splits.json")
    dev, test = sp["dev"], sp["test"]
    ctx = {c: load_clip(c) for c in dev + test}
    # --- #33 eşik taraması: yalnız dev; amaç = (b) konuşmacı F1 ile (b) yüz F1 ortalaması
    sweep = []
    for sim, mar in itertools.product(SIMS, MARGINS):
        pc = {c: evaluate(ctx[c], sim, mar) for c in dev}
        t = total(pc, dev)
        sp_b = prf(add(t["konusmaci_b_insan"], t["konusmaci_b_gumus"]))["f1"] or 0.0
        fc = face_prf(add(t["yuz_b_insan"], t["yuz_b_gumus"]))["f1"] or 0.0
        sweep.append({"match_sim": sim, "match_margin": mar, "konusmaci_b_f1": round(sp_b, 4),
                      "yuz_b_f1": round(fc, 4), "amac": round((sp_b + fc) / 2, 4)})
    # eşitlikte yüksek eşik/marj (daha az yanlış ad) tercih edilir
    best = max(sweep, key=lambda r: (r["amac"], r["match_sim"], r["match_margin"]))
    configs = {"varsayilan": (F.MATCH_SIM, F.MATCH_MARGIN), "secilen": (best["match_sim"], best["match_margin"])}
    result = {"ayar": {"min_det": MIN_DET, "esik_tarama": sweep, "secilen": best, "varsayilan": {
        "match_sim": F.MATCH_SIM, "match_margin": F.MATCH_MARGIN}, "dev": dev, "test": test}, "sonuc": {}}
    errors: list = []
    for name, (sim, mar) in configs.items():
        pc = {c: evaluate(ctx[c], sim, mar, errors if name == "secilen" else None) for c in dev + test}
        result["sonuc"][name] = {
            "klip": {c: metrics(pc[c]) for c in pc},
            "toplam_test": metrics(total(pc, test)), "toplam_dev": metrics(total(pc, dev)),
            "toplam_tum": metrics(total(pc, dev + test)),
        }
    result["hatalar_c_secilen"] = errors
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print("secilen", best)
    for name in configs:
        print(name, "TUM / insan")
        for k, v in result["sonuc"][name]["toplam_tum"].items():
            if k.endswith("insan"):
                print("  ", k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()})


if __name__ == "__main__":
    main()

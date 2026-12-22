"""#18/#16: altın veriyle ASR (WER/CER), konuşmacı ayrımı ve AST ses olayı ölçümü.
Çalıştır: .venv\\Scripts\\python.exe scripts/eval_asr_sounds.py  (API çağrısı yok, yalnız okur)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "src")
from scipy.optimize import linear_sum_assignment  # noqa: E402

from tvacc.naming import tr_lower  # noqa: E402

ANN, INT = Path("data/annotations"), Path("data/interim")
OUT = Path("data/processed/asr_sounds_eval.json")
THRESHOLDS = [0.0, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70]  # AST skor tabanı (varsayılan eşiklerin üstüne)
IOU_MIN = 0.3


def norm(text: str) -> list[str]:
    """Küçük harf (Türkçe), [köşeli etiket] ve noktalama sil, kelimelere böl."""
    t = tr_lower(re.sub(r"\[[^\]]*\]", " ", text))
    return re.sub(r"[^\w\s]|_", " ", t).split()


def lev(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def error_rates(pairs: list[tuple[str, str]]) -> dict:
    """pairs=(altın, sistem). WER kelime, CER karakter (boşluksuz değil, tek boşluklu)."""
    we = wn = ce = cn = 0
    for ref, hyp in pairs:
        r, h = norm(ref), norm(hyp)
        we += lev(r, h); wn += len(r)
        rc, hc = " ".join(r), " ".join(h)
        ce += lev(list(rc), list(hc)); cn += len(rc)
    return {"n_seg": len(pairs), "wer": round(we / wn, 4) if wn else None, "cer": round(ce / cn, 4) if cn else None,
            "ref_words": wn}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def eval_asr(clip: str) -> dict:
    gold = load(ANN / f"{clip}.transcript_gold.json")["segments"]
    sys_segs = load(INT / f"{clip}.json")["segments"]
    groups = {"insan": [], "gumus": [], "tumu": []}
    hal = 0
    for g in gold:
        if g["halusinasyon"]:
            hal += 1
            continue
        if not norm(g["gold_text"]):  # yalnız [etiket] -> kelime yok
            continue
        pair = (g["gold_text"], sys_segs[g["segment_id"]]["text"])
        groups["tumu"].append(pair)
        groups["gumus" if g.get("source") == "silver_vlm" else "insan"].append(pair)
    return {**{k: error_rates(v) for k, v in groups.items()},
            "halusinasyon": {"n": hal, "oran": round(hal / len(gold), 4) if gold else None, "n_segment": len(gold)}}


def eval_speaker(clip: str) -> dict:
    ch = load(ANN / f"{clip}.characters.json")["konusmacilar"]
    gold = {g["segment_id"]: g for g in load(ANN / f"{clip}.transcript_gold.json")["segments"]}
    sys_segs = load(INT / f"{clip}.json")["segments"]
    rows = [(c["konusmaci"], sys_segs[c["segment_id"]].get("speaker"), c["end"] - c["start"], c.get("source", "human"))
            for c in ch if c["konusmaci"] and not gold[c["segment_id"]]["halusinasyon"] and sys_segs[c["segment_id"]].get("speaker")]
    if not rows:
        return {"n_seg": 0}
    g_names = sorted({r[0] for r in rows}); s_names = sorted({r[1] for r in rows})
    m = np.zeros((len(g_names), len(s_names)))
    for g, s, d, _ in rows:
        m[g_names.index(g), s_names.index(s)] += d  # süre ağırlıklı çakışma
    ri, ci = linear_sum_assignment(-m)
    mp = {s_names[c]: g_names[r] for r, c in zip(ri, ci)}  # SPEAKER_xx -> altın ad
    out = {"eslesme": mp, "n_gold_konusmaci": len(g_names), "n_sistem_konusmaci": len(s_names)}
    for name, sel in (("tumu", rows), ("insan", [r for r in rows if r[3] == "human"]), ("gumus", [r for r in rows if r[3] != "human"])):
        if sel:
            ok = [mp.get(s) == g for g, s, _, _ in sel]
            tot = sum(d for *_, d, _ in sel)
            out[name] = {"n_seg": len(sel), "dogruluk_seg": round(sum(ok) / len(sel), 4),
                         "dogruluk_sure": round(sum(d for o, (_, _, d, _) in zip(ok, sel) if o) / tot, 4)}
    return out


def match(pred, gold) -> tuple[int, int, int, dict]:
    """Etikete göre açgözlü eşleme; TP, FP, FN ve etiket başına sayaçlar."""
    per: dict[str, list[int]] = {}
    tp = 0
    used: set[int] = set()
    for p in pred:
        hit = None
        for i, g in enumerate(gold):
            if i in used or g["label"] != p["label"]:
                continue
            inter = min(p["end"], g["end"]) - max(p["start"], g["start"])
            iou = inter / (max(p["end"], g["end"]) - min(p["start"], g["start"]))
            ctr = lambda e: (e["start"] + e["end"]) / 2  # noqa: E731
            if iou >= IOU_MIN or g["start"] <= ctr(p) <= g["end"] or p["start"] <= ctr(g) <= p["end"]:
                hit = i
                break
        c = per.setdefault(p["label"], [0, 0, 0])
        if hit is None:
            c[1] += 1
        else:
            used.add(hit); c[0] += 1; tp += 1
    for i, g in enumerate(gold):
        if i not in used:
            per.setdefault(g["label"], [0, 0, 0])[2] += 1
    return tp, len(pred) - tp, len(gold) - tp, per


def prf(tp, fp, fn) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3),
            "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def eval_sounds(clips: list[str], floor: float, source: str | None = None) -> dict:
    TP = FP = FN = 0
    per_all: dict[str, list[int]] = {}
    diger = 0
    for clip in clips:
        gold_all = load(ANN / f"{clip}.sounds_gold.json") or []
        gold = [g for g in gold_all if source is None or g.get("source", "human") == source]
        diger += sum(g["label"].startswith("diger:") for g in gold)
        # shortcut: diger:* etiketler AST beyaz listesinde yok -> kapsam dışı (ayrıca sayılır)
        gold = [g for g in gold if not g["label"].startswith("diger:")]
        pred = [e for e in load(INT / f"{clip}.sounds.json") or [] if e["score"] >= floor]
        tp, fp, fn, per = match(pred, gold)
        TP += tp; FP += fp; FN += fn
        for k, v in per.items():
            a = per_all.setdefault(k, [0, 0, 0])
            for i in range(3):
                a[i] += v[i]
    return {**prf(TP, FP, FN), "diger_kapsam_disi": diger, "etiket": {k: prf(*v) for k, v in sorted(per_all.items())}}


def main() -> None:
    sp = json.loads((ANN / "splits.json").read_text(encoding="utf-8"))
    dev, test = sp["dev"], sp["test"]
    res = {"asr": {c: eval_asr(c) for c in dev + test}, "konusmaci": {c: eval_speaker(c) for c in dev + test}}
    # toplam ASR (klipler birleşik)
    allp: dict[str, list] = {"insan": [], "gumus": [], "tumu": []}
    for c in dev + test:
        for g in load(ANN / f"{c}.transcript_gold.json")["segments"]:
            if g["halusinasyon"] or not norm(g["gold_text"]):
                continue
            pr = (g["gold_text"], load(INT / f"{c}.json")["segments"][g["segment_id"]]["text"])
            allp["tumu"].append(pr); allp["gumus" if g.get("source") == "silver_vlm" else "insan"].append(pr)
    res["asr_toplam"] = {k: error_rates(v) for k, v in allp.items()}
    sweep = {str(t): eval_sounds(dev, t) for t in THRESHOLDS}
    best = max(THRESHOLDS, key=lambda t: sweep[str(t)]["f1"])  # dev F1 en yüksek; eşitlikte küçük taban
    res["ses"] = {"tarama_dev": {k: {x: v[x] for x in ("tp", "fp", "fn", "precision", "recall", "f1")} for k, v in sweep.items()},
                  "secilen_taban": best, "varsayilan_taban": 0.0,
                  "test_secilen": eval_sounds(test, best), "test_varsayilan": eval_sounds(test, 0.0),
                  "dev_secilen": sweep[str(best)],
                  "test_secilen_insan": eval_sounds(test, best, "human"), "test_secilen_gumus": eval_sounds(test, best, "silver_vlm")}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"asr_toplam": res["asr_toplam"], "secilen": best}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

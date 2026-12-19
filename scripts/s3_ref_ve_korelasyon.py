"""#29 Karşılaştırma metrikleri (BLEU, chrF, BERTScore) ve #30 AS4 Spearman korelasyonları.
Çalıştırma: .\\.venv\\Scripts\\python.exe scripts/s3_ref_ve_korelasyon.py
Girdiler:
  - data/annotations/s3_referans_faruk.xlsx (12 insan referansı)
  - data/annotations/s3_puanlama_faruk.xlsx (36 uzman puanı)
  - data/annotations/s3_sistem_anahtari.json
  - data/processed/srl_score_human.json (scripts/srl_score.py çıktısı)
  - data/processed/*.ad.s3-S*.eval.draft.json (görsel kesinlik)
  - data/processed/s3_panel_*_asil.json (LLM hakemleri)
Çıktı: data/processed/s3_ref_ve_korelasyon.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from s3_puanlama import find  # noqa: E402

from tvacc.ref_metrics import (  # noqa: E402
    BERTURK_LAYER,
    BERTURK_MODEL,
    bertscore_pairs,
    bleu_chrf_corpus,
    bleu_chrf_pair,
    load_human_references,
    read_xlsx_sheets,
    spearman,
)

REF_XLSX = Path("data/annotations/s3_referans_faruk.xlsx")
HUMAN_XLSX = Path("data/annotations/s3_puanlama_faruk.xlsx")
KEY_JSON = Path("data/annotations/s3_sistem_anahtari.json")
SRL_HUMAN_JSON = Path("data/processed/srl_score_human.json")
OUT_JSON = Path("data/processed/s3_ref_ve_korelasyon.json")
SYSTEMS = ("S0", "S1", "S2")


def _opt_float(cell: str) -> float | None:
    s = (cell or "").strip()
    return float(s) if s else None


def load_human_scores() -> dict[tuple[str, int, str], dict[str, float | None]]:
    key = json.loads(KEY_JSON.read_text(encoding="utf-8"))
    sheets = read_xlsx_sheets(HUMAN_XLSX)
    out: dict[tuple[str, int, str], dict[str, float | None]] = {}
    for rows in sheets.values():
        if not rows or "Klip" not in [h.strip() for h in rows[0]]:
            continue
        for r in rows[1:]:
            if len(r) < 8 or not r[0].strip() or not r[1].strip() or not r[5].strip():
                continue
            d = _opt_float(r[6]) if len(r) > 6 else None
            o = _opt_float(r[7]) if len(r) > 7 else None
            a = _opt_float(r[8]) if len(r) > 8 else None
            if d is None and o is None and a is None:
                continue
            clip = r[0].strip()
            gap = int(float(r[1]))
            sysname = key[clip][r[5].strip()]
            out[(clip, gap, sysname)] = {
                "Doğruluk": d,
                "Önem": o,
                "Anlaşılırlık": a,
                "Doğruluk+Önem": ((d + o) / 2.0) if (d is not None and o is not None) else None,
            }
    return out


def load_visual_precision() -> dict[tuple[str, int, str], float | None]:
    out: dict[tuple[str, int, str], float | None] = {}
    for p in Path("data/processed").glob("*.ad.s3-S*.eval.draft.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        clip = d["clip"]
        sysname = d["system"].replace("s3-", "")
        for item in d.get("hallucination", {}).get("items", []):
            claims = item.get("claims") or []
            sup = sum(1 for c in claims if c.get("durum") == "destekleniyor")
            con = sum(1 for c in claims if c.get("durum") == "celisiyor")
            out[(clip, int(item["id"]), sysname)] = (sup / (sup + con)) if (sup + con) > 0 else None
    return out


def load_panel_scores() -> dict[str, dict[tuple[str, int, str], dict[str, float | None]]]:
    key = json.loads(KEY_JSON.read_text(encoding="utf-8"))
    panels: dict[str, dict[tuple[str, int, str], dict[str, float | None]]] = {}
    for judge in ("gemini", "claude", "qwen"):
        p = Path(f"data/processed/s3_panel_{judge}_asil.json")
        if not p.exists():
            continue
        rows = json.loads(p.read_text(encoding="utf-8"))
        jmap: dict[tuple[str, int, str], dict[str, float | None]] = {}
        for r in rows:
            if not r.get("parsed"):
                continue
            clip, gap, code = r["clip"], int(r["gap"]), r["code"]
            sysname = key[clip][code]
            vals = {
                dim: (float(r[dim]) if r.get(dim) is not None else None)
                for dim in ("Doğruluk", "Önem", "Anlaşılırlık")
            }
            if any(v is not None for v in vals.values()):
                jmap[(clip, gap, sysname)] = vals
        panels[judge] = jmap
    return panels


def main() -> None:
    refs = load_human_references(REF_XLSX)
    human = load_human_scores()
    srl_data = json.loads(SRL_HUMAN_JSON.read_text(encoding="utf-8"))
    srl_gap = srl_data.get("per_gap", {})
    vis_prec = load_visual_precision()
    panels = load_panel_scores()

    # Aday metinlerini topla: [(clip, gap, sys, cand, ref)]
    records: list[dict] = []
    for clip in sorted(refs):
        sys_gaps = {
            s: {g["id"]: (g.get("text") or "").strip() for g in json.loads(find(clip, s).read_text(encoding="utf-8"))["gaps"]}
            for s in SYSTEMS
        }
        for gap in sorted(refs[clip]):
            ref_text = refs[clip][gap]
            for s in SYSTEMS:
                records.append({
                    "clip": clip,
                    "gap": gap,
                    "system": s,
                    "cand": sys_gaps[s].get(gap, ""),
                    "ref": ref_text,
                })

    # BERTScore toplu hesapla
    bs_list = bertscore_pairs([(r["cand"], r["ref"]) for r in records])
    for r, bs in zip(records, bs_list):
        bc = bleu_chrf_pair(r["cand"], r["ref"])
        gkey = f"{r['clip']}|{r['gap']}|{r['system']}"
        if gkey not in srl_gap:
            raise KeyError(f"srl_score_human.json içinde eksik boşluk anahtarı: {gkey} (önce scripts/srl_score.py çalıştırın)")
        sg = srl_gap[gkey]
        r["bleu"] = bc["bleu"]
        r["chrf"] = bc["chrf"]
        r["bertscore_p"] = bs["P"]
        r["bertscore_r"] = bs["R"]
        r["bertscore_f1"] = bs["F1"]
        r["srl_p"] = sg["P"] if sg is not None else None
        r["srl_r"] = sg["R"] if sg is not None else None
        r["srl_f1"] = sg["F1"] if sg is not None else None
        r["vis_prec"] = vis_prec.get((r["clip"], r["gap"], r["system"]))
        r["human"] = human.get((r["clip"], r["gap"], r["system"]))

    # Sistem bazlı özet (#29)
    system_summary: dict[str, dict] = {}
    by_clip_summary: dict[str, dict[str, dict]] = {}
    ref_tag = REF_XLSX.stem
    for s in SYSTEMS:
        sub = [r for r in records if r["system"] == s]
        bc_all = bleu_chrf_corpus([(r["cand"], r["ref"]) for r in sub])
        srl_all = srl_data.get(f"ALL|{s}|ref={ref_tag}", {})
        system_summary[s] = {
            "n_gaps": len(sub),
            "corpus_bleu": bc_all["corpus_bleu"],
            "sent_bleu": bc_all["sent_bleu"],
            "corpus_chrf": bc_all["corpus_chrf"],
            "sent_chrf": bc_all["sent_chrf"],
            "bertscore_p": sum(r["bertscore_p"] for r in sub) / len(sub),
            "bertscore_r": sum(r["bertscore_r"] for r in sub) / len(sub),
            "bertscore_f1": sum(r["bertscore_f1"] for r in sub) / len(sub),
            "srl_p": srl_all.get("P"),
            "srl_r": srl_all.get("R"),
            "srl_f1": srl_all.get("F1"),
        }
        for clip in sorted(refs):
            csub = [r for r in sub if r["clip"] == clip]
            cbc = bleu_chrf_corpus([(r["cand"], r["ref"]) for r in csub])
            csrl = srl_data.get(f"{clip}|{s}|ref={ref_tag}", {})
            by_clip_summary.setdefault(clip, {})[s] = {
                "n_gaps": len(csub),
                "corpus_bleu": cbc["corpus_bleu"],
                "corpus_chrf": cbc["corpus_chrf"],
                "bertscore_f1": sum(r["bertscore_f1"] for r in csub) / len(csub),
                "srl_f1": csrl.get("F1"),
            }

    # #30 AS4: Spearman korelasyonları (n=36 satır)
    scored = [r for r in records if r["human"] is not None]
    metric_series: dict[str, list[float | None]] = {
        "SRL F1": [r["srl_f1"] for r in scored],
        "SRL P": [r["srl_p"] for r in scored],
        "SRL R": [r["srl_r"] for r in scored],
        "BLEU-4 (tümce)": [r["bleu"] for r in scored],
        "chrF (tümce)": [r["chrf"] for r in scored],
        "BERTScore F1": [r["bertscore_f1"] for r in scored],
        "BERTScore P": [r["bertscore_p"] for r in scored],
        "BERTScore R": [r["bertscore_r"] for r in scored],
        "Görsel kesinlik (Claude)": [r["vis_prec"] for r in scored],
    }
    for jname, jlabel in (("gemini", "LLM-hakem Gemini"), ("claude", "LLM-hakem Claude"), ("qwen", "LLM-hakem Qwen")):
        if jname in panels:
            for dim in ("Doğruluk", "Önem", "Anlaşılırlık"):
                metric_series[f"{jlabel} ({dim})"] = [
                    panels[jname].get((r["clip"], r["gap"], r["system"]), {}).get(dim) for r in scored
                ]
    if all(j in panels for j in ("gemini", "claude", "qwen")):
        for dim in ("Doğruluk", "Önem"):
            vals: list[float | None] = []
            for r in scored:
                k = (r["clip"], r["gap"], r["system"])
                js = [
                    panels[j][k][dim]
                    for j in ("gemini", "claude", "qwen")
                    if k in panels[j] and panels[j][k].get(dim) is not None
                ]
                vals.append(sum(js) / len(js) if len(js) == 3 else None)
            metric_series[f"LLM-hakem 3'lü ort. ({dim})"] = vals

    human_dims = ("Doğruluk", "Önem", "Anlaşılırlık", "Doğruluk+Önem")
    correlations: dict[str, dict[str, dict]] = {}
    for mname, xs in metric_series.items():
        correlations[mname] = {
            hdim: spearman(xs, [r["human"][hdim] for r in scored])
            for hdim in human_dims
        }

    print("=== #29 Sistem Bazlı Referans Metrikleri (12 boşluk) ===")
    print(f"{'Sistem':6s} | {'BLEU':6s} | {'chrF':6s} | {'BERT-F1':7s} | {'SRL-P':6s} | {'SRL-R':6s} | {'SRL-F1':6s}")
    for s in SYSTEMS:
        m = system_summary[s]
        print(
            f"{s:6s} | {m['corpus_bleu']:.3f}  | {m['corpus_chrf']:.3f}  | {m['bertscore_f1']:.3f}   | "
            f"{(m['srl_p'] or 0):.3f}  | {(m['srl_r'] or 0):.3f}  | {(m['srl_f1'] or 0):.3f}"
        )

    print("\n=== #30 AS4 Spearman Korelasyonları (n=36 satır) ===")
    print(f"{'Metrik':28s} | {'Doğruluk':15s} | {'Önem':15s} | {'Anlaşılırlık':15s} | {'Doğ.+Önem':15s}")
    for mname, cmap in correlations.items():
        cols = []
        for hdim in human_dims:
            c = cmap[hdim]
            if c["rho"] is None:
                cols.append(f"{'—':15s}")
            else:
                cols.append(f"{c['rho']:+.3f} (p={c['p']:.2f})")
        print(f"{mname:28s} | " + " | ".join(cols))

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(
            {
                "berturk_model": BERTURK_MODEL,
                "berturk_layer": BERTURK_LAYER,
                "n_reference_gaps": sum(len(v) for v in refs.values()),
                "n_scored_rows": len(scored),
                "system_summary": system_summary,
                "by_clip_summary": by_clip_summary,
                "correlations": correlations,
                "rows": records,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()

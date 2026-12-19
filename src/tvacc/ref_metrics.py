"""Referans tabanlı karşılaştırma metrikleri (#29: BLEU, chrF, BERTScore), stdlib .xlsx okuyucu ve #30 Spearman korelasyonu."""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from nltk.translate.bleu_score import SmoothingFunction, corpus_bleu, sentence_bleu
from nltk.translate.chrf_score import corpus_chrf, sentence_chrf
from scipy.stats import spearmanr

_NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
_SMOOTH = SmoothingFunction().method1
_WORD_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
BERTURK_MODEL = "dbmdz/bert-base-turkish-cased"
BERTURK_LAYER = 9  # bert-score resmi katman eşlemesi (dbmdz/bert-base-turkish-cased -> 9)


def _col_index(cell_ref: str) -> int:
    idx = 0
    for ch in cell_ref:
        if ch.isalpha():
            idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
        else:
            break
    return max(idx - 1, 0)


def read_xlsx_sheets(path: str | Path) -> dict[str, list[list[str]]]:
    """openpyxl gerektirmeden .xlsx sayfalarını {sayfa_adı: [[hücre, ...], ...]} olarak okur."""
    out: dict[str, list[list[str]]] = {}
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            sroot = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in sroot.findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {
            r.attrib["Id"]: r.attrib["Target"]
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        }
        for sh in wb.findall(".//m:sheet", _NS):
            name = sh.attrib["name"]
            rid = sh.attrib[f"{{{_NS['r']}}}id"]
            rel_target = rels[rid].lstrip("/")
            target = rel_target if rel_target.startswith("xl/") else f"xl/{rel_target}"
            root = ET.fromstring(z.read(target))
            rows: list[list[str]] = []
            for row in root.findall(".//m:row", _NS):
                cells: dict[int, str] = {}
                for pos, c in enumerate(row.findall("m:c", _NS)):
                    col = _col_index(c.attrib["r"]) if "r" in c.attrib else pos
                    ctype = c.attrib.get("t")
                    v = c.find("m:v", _NS)
                    is_el = c.find("m:is", _NS)
                    if ctype == "s" and v is not None and v.text is not None:
                        val = shared[int(v.text)]
                    elif is_el is not None:
                        val = "".join(t.text or "" for t in is_el.iter(f"{{{_NS['m']}}}t"))
                    elif v is not None and v.text is not None:
                        val = v.text
                    else:
                        val = ""
                    cells[col] = val
                if cells:
                    max_c = max(cells)
                    rows.append([cells.get(i, "") for i in range(max_c + 1)])
            out[name] = rows
    return out


def load_human_references(path: str | Path) -> dict[str, dict[int, str]]:
    """s3_referans_faruk.xlsx 'Referans' sayfasından {klip: {boşluk_id: referans_metin}} yükler."""
    sheets = read_xlsx_sheets(path)
    rows = sheets["Referans"] if "Referans" in sheets else next(iter(sheets.values()), [])
    if not rows:
        return {}
    header = [h.strip() for h in rows[0]]
    i_clip = header.index("Klip")
    i_gap = header.index("Boşluk")
    i_ref = header.index("Referans betimleme")
    out: dict[str, dict[int, str]] = {}
    for r in rows[1:]:
        need = max(i_clip, i_gap, i_ref)
        if len(r) <= need or not r[i_clip].strip() or not r[i_gap].strip():
            continue
        text = r[i_ref].strip()
        if not text:
            continue
        norm = text.replace("İ", "i").replace("I", "ı").lower()
        if norm == "(boş)" or text == "-":
            text = ""
        out.setdefault(r[i_clip].strip(), {})[int(float(r[i_gap]))] = text
    return out


def tokenize_tr(text: str) -> list[str]:
    clean = (text or "").replace("İ", "i").replace("I", "ı").lower().strip()
    return _WORD_RE.findall(clean)


def bleu_chrf_pair(cand: str, ref: str) -> dict[str, float]:
    """Tek (aday, referans) çifti için tümce düzeyinde yumuşatılmış BLEU-4 ve chrF."""
    cand_s, ref_s = (cand or "").strip(), (ref or "").strip()
    if not cand_s or not ref_s:
        return {"bleu": 0.0, "chrf": 0.0}
    ct, rt = tokenize_tr(cand_s), tokenize_tr(ref_s)
    bleu = float(sentence_bleu([rt], ct, smoothing_function=_SMOOTH)) if ct and rt else 0.0
    chrf = float(sentence_chrf(ref_s, cand_s))
    return {"bleu": bleu, "chrf": chrf}


def bleu_chrf_corpus(pairs: list[tuple[str | None, str | None]]) -> dict[str, float]:
    """[(aday, referans), ...] listesi için derlem BLEU-4, chrF3 (NLTK varsayılanı β=3, makro-ort.) ve tümce ortalamaları."""
    if not pairs:
        return {"corpus_bleu": 0.0, "corpus_chrf": 0.0, "sent_bleu": 0.0, "sent_chrf": 0.0}
    clean = [((c or "").strip(), (r or "").strip()) for c, r in pairs]
    refs_tok = [[tokenize_tr(r)] for _, r in clean]
    cands_tok = [tokenize_tr(c) for c, _ in clean]
    c_bleu = float(corpus_bleu(refs_tok, cands_tok, smoothing_function=_SMOOTH))
    c_chrf = float(corpus_chrf([r for _, r in clean], [c for c, _ in clean]))
    per = [bleu_chrf_pair(c, r) for c, r in clean]
    return {
        "corpus_bleu": c_bleu,
        "corpus_chrf": c_chrf,
        "sent_bleu": sum(x["bleu"] for x in per) / len(per),
        "sent_chrf": sum(x["chrf"] for x in per) / len(per),
    }


def bertscore_pairs(
    pairs: list[tuple[str, str]],
    model_name: str = BERTURK_MODEL,
    layer: int = BERTURK_LAYER,
) -> list[dict[str, float]]:
    """BERTurk katman gömmeleri üzerinden kozinüs açgözlü eşleme ile BERTScore P/R/F1 (Zhang vd., 2020)."""
    if not pairs:
        return []
    import torch
    from transformers import AutoModel, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(model_name)
    mdl = AutoModel.from_pretrained(model_name).to(device).eval()

    unique_texts = sorted({t.strip() for c, r in pairs for t in (c, r) if t and t.strip()})
    emb_cache: dict[str, "torch.Tensor"] = {}
    special_ids = set(tok.all_special_ids)

    with torch.no_grad():
        for t in unique_texts:
            enc = tok(t, return_tensors="pt", truncation=True, max_length=512).to(device)
            out = mdl(**enc, output_hidden_states=True)
            hs = out.hidden_states[min(layer, len(out.hidden_states) - 1)][0]
            ids = enc["input_ids"][0].tolist()
            keep = [i for i, tid in enumerate(ids) if tid not in special_ids]
            if not keep:  # yalnızca özel simge kaldıysa boş say
                continue
            vecs = hs[keep]
            vecs = torch.nn.functional.normalize(vecs, p=2, dim=-1)
            emb_cache[t] = vecs.cpu()

    results: list[dict[str, float]] = []
    for cand, ref in pairs:
        cs, rs = (cand or "").strip(), (ref or "").strip()
        if cs not in emb_cache or rs not in emb_cache:
            results.append({"P": 0.0, "R": 0.0, "F1": 0.0})
            continue
        vc, vr = emb_cache[cs], emb_cache[rs]
        sim = vc @ vr.T  # [len_c, len_r]
        p = float(sim.max(dim=1).values.mean().item())
        r = float(sim.max(dim=0).values.mean().item())
        f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0.0
        results.append({"P": p, "R": r, "F1": f1})
    return results


def spearman(xs: list[float | None], ys: list[float | None]) -> dict[str, float | int | None]:
    """Eksik/NaN olmayan çiftler üzerinden Spearman rho ve iki kuyruklu p-değeri."""
    pts = [
        (fx, fy)
        for x, y in zip(xs, ys)
        if x is not None and y is not None and not math.isnan(fx := float(x)) and not math.isnan(fy := float(y))
    ]
    n = len(pts)
    if n < 3:
        return {"rho": None, "p": None, "n": n}
    xv, yv = [p[0] for p in pts], [p[1] for p in pts]
    if len(set(xv)) < 2 or len(set(yv)) < 2:
        return {"rho": None, "p": None, "n": n}
    res = spearmanr(xv, yv)
    rho, pval = float(res.statistic), float(res.pvalue)
    if math.isnan(rho):
        return {"rho": None, "p": None, "n": n}
    return {"rho": rho, "p": pval, "n": n}

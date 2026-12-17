"""#27: 100 cümlede DeepSeek ve Claude SRL çerçevelerini karşılaştırır; insan kararı için data/annotations/srl_karar.json yazar.
Uyuşma = metrik alanlarında (yuklem, roller, olumsuz) birebir aynı (küçük harf, boşluk kırpılmış).
Kullanım (proje kökünden, venv): .venv\\Scripts\\python.exe scripts/srl_llm_uyusma.py
Ardından (sistem Python'u): python scripts/srl_karar_xlsx.py"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from srl_ek_sablon import build_pool  # noqa: E402
from tvacc.srl import extract  # noqa: E402
from tvacc.srl_metric import ROLLER, frame_score, lower_tr  # noqa: E402

SABLON = Path("data/annotations/srl_etiket_sablonu.json")
EK = Path("data/annotations/srl_etiket_ek.json")
OUT = Path("data/annotations/srl_karar.json")
N_KONTROL = 20
ALAN = ("yuklem",) + ROLLER + ("olumsuz",)


def norm(f: dict | None, k: str):
    v = (f or {}).get(k)
    return bool(v) if k == "olumsuz" else lower_tr(v or "").strip()


def pair(a: list[dict], b: list[dict]) -> list[tuple[dict | None, dict | None]]:
    """Açgözlü eşleme (srl_metric ile aynı ölçüt); eşleşmeyen çerçeveler karşısı None ile döner."""
    cand = sorted(((frame_score(x, y)[0], i, j) for i, x in enumerate(a) for j, y in enumerate(b)), key=lambda t: -t[0])
    ua, ub, out = set(), set(), []
    for sc, i, j in cand:
        if sc > 0 and i not in ua and j not in ub:
            ua.add(i), ub.add(j)
            out.append((a[i], b[j]))
    out += [(a[i], None) for i in range(len(a)) if i not in ua] + [(None, b[j]) for j in range(len(b)) if j not in ub]
    return out


def main() -> None:
    sab = json.loads(SABLON.read_text(encoding="utf-8"))
    ek = json.loads(EK.read_text(encoding="utf-8"))
    cumle = [s["cumle"] for s in sab]
    # şablon: iki LLM de güncel istemle, aynı sırayla (bağlam = önceki cümleler)
    ds = {s["no"]: r["cerceveler"] for s, r in zip(sab, extract(cumle, provider="deepseek"))}
    cl = {s["no"]: r["cerceveler"] for s, r in zip(sab, extract(cumle, provider="claude"))}
    # ek: DeepSeek önerisi bugünkü istemle hazır; Claude aynı tam dizilerle (aynı bağlam) çıkarılır
    by_src = {(p["klip"], p["sistem"], p["bosluk"]): p["cerceveler"] for p in build_pool("claude")}
    for s in ek:
        k = s["kaynak"]
        ds[s["no"]], cl[s["no"]] = s["onerilen"], by_src[(k["klip"], k["sistem"], k["bosluk"])]
    rnd = random.Random(27)
    rows = []
    for s in sab + ek:
        for a, b in pair(ds[s["no"]], cl[s["no"]]):
            fark = [k for k in ALAN if norm(a, k) != norm(b, k)] if a and b else ["yüklem eksik"]
            rows.append({"no": s["no"], "cumle": s["cumle"], "deepseek": a, "claude": b, "fark": fark,
                         "a_deepseek": rnd.random() < 0.5})  # kör: A/B sırası rastgele
    agree = [r for r in rows if not r["fark"]]
    for r in rnd.sample(agree, min(N_KONTROL, len(agree))):
        r["kontrol"] = True
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"cümle={len(sab) + len(ek)} çerçeve_çifti={len(rows)} uyuşan={len(agree)} ({len(agree) / len(rows):.0%}) "
          f"ayrışan={len(rows) - len(agree)} kontrol={min(N_KONTROL, len(agree))} -> {OUT}")


if __name__ == "__main__":
    main()

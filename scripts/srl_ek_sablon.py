"""#27 için SRL şablonuna ek cümleler: S3 puanlama betimlemelerinden örneklem + LLM önerisi.
Her (klip, sistem) dizisi zaman sırasıyla bütün olarak çıkarılır (düşük özne bağlamı doğru olsun), sonra örneklenir.
Kullanım (proje kökünden, venv): .venv\\Scripts\\python.exe scripts/srl_ek_sablon.py --n 64
Ardından (sistem Python'u): python scripts/srl_template_xlsx.py data/annotations/srl_etiket_ek.json data/annotations/srl_etiket_ek.xlsx"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
from s3_llm_panel import KEY, XLSX, read_xlsx  # noqa: E402
from tvacc.srl import extract  # noqa: E402

OUT = Path("data/annotations/srl_etiket_ek.json")
ILK_NO = 37  # srl_etiket_sablonu.json 1-36


def build_pool(provider: str = "deepseek") -> list[dict]:
    """S3 betimlemeleri (boş hariç), (klip, sistem) dizisi zaman sırasıyla bütün olarak çıkarılır."""
    key = json.loads(KEY.read_text(encoding="utf-8"))
    seqs: dict = {}  # (klip, sistem) -> [(boşluk, metin)]
    for r in read_xlsx(XLSX):
        t = r["text"].strip()
        if t and t != "(boş)":
            seqs.setdefault((r["clip"], key[r["clip"]][r["code"]]), []).append((r["gap"], t))
    pool = []
    for (clip, sys_), items in sorted(seqs.items()):
        items.sort()
        for (gap, _), res in zip(items, extract([t for _, t in items], provider=provider)):
            pool.append({"klip": clip, "sistem": sys_, "bosluk": gap, **res})
    return pool


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=64)
    ap.add_argument("--seed", type=int, default=27)
    a = ap.parse_args()
    pool = build_pool()
    # sistem başına eşit pay (sistem kimliği şablonda gösterilmez, yalnız json'da kayıtlı)
    rnd = random.Random(a.seed)
    by = {s: [p for p in pool if p["sistem"] == s] for s in sorted({p["sistem"] for p in pool})}
    pick = [p for s, ps in by.items() for p in rnd.sample(ps, min(len(ps), a.n // len(by) + (s == min(by)) * (a.n % len(by))))]
    pick.sort(key=lambda p: (p["klip"], p["sistem"], p["bosluk"]))  # sıralı: düşük öznenin kaynağı bir önceki satırda görünsün
    out = [{"no": ILK_NO + i, "cumle": p["cumle"], "onerilen": p["cerceveler"], "durum": None, "duzeltilmis": None, "not": None,
            "kaynak": {k: p[k] for k in ("klip", "sistem", "bosluk")}} for i, p in enumerate(pick)]
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"havuz={len(pool)} seçilen={len(out)} çerçeve={sum(len(o['onerilen']) for o in out)} -> {OUT}")


if __name__ == "__main__":
    main()

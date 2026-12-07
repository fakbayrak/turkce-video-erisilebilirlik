"""Yerdekiler kontrol listesini Claude hakemiyle sürüm sürüm puanlar.
Kullanım: python scripts/judge_checklist.py w2 w3 w3v w4v w4g eski [--repeat w4v,w4g:3] ; yeni sürüm: ... w5g
Madde #9 (zamanlama) metinle karar verilemez: hakem dışı, puana katılmaz."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
from tvacc.evaluate import _claude  # noqa: E402
from tvacc.llm import parse_json  # noqa: E402

V = "yerdekiler_huqBz7K8REQ_180"
KONTROL = Path(f"data/annotations/{V}.kontrol.json")
OUT = Path(f"data/interim/{V}.checklist_judge.json")
HAKEM_DISI = {9}
PATHS = {
    "w2": f"data/processed/{V}.ad.2a-gemini-3.1-pro-preview.w2.deepseek-chat.json",
    "eski": f"data/processed/{V}.ad.2a-gemini-3.1-pro-preview.deepseek-chat.json",
}
PROMPT = """Bir sesli betimleme (görme engelliler için video anlatımı) değerlendiriyorsun. Aşağıda bir videonun betimlemeleri (başlangıç saniyesi + metin) ve kullanıcının işaret ettiği kontrol maddeleri var.
Her madde için, maddenin zamanı çevresindeki (±5 sn) betimlemelere bak ve "beklenen" durumun anlatılıp anlatılmadığına, "hata"nın giderilip giderilmediğine karar ver. Yalnız metne dayan, tahmin yürütme.
karar: "cozuldu" (beklenen açıkça anlatılıyor), "kismen" (kısmen/muğlak), "hayir" (yok ya da hata sürüyor).
Yanıtı yalnız JSON ver: {"maddeler": [{"id": 1, "karar": "cozuldu|kismen|hayir", "gerekce": "kısa", "ilgili_betimleme": "alıntı"}]}

BETİMLEMELER:
%s

MADDELER:
%s
%s"""


def load_descs(ver: str) -> list[tuple[float, str]]:
    p = Path(PATHS.get(ver) or f"data/interim/{V}.fit.2a-gemini-3.1-pro-preview.{ver}.deepseek-chat.json")
    for tag in ("2v", "2v5"):  # video günlüklü hat (stage1_tag: seyrek "2v-", sık "2v5-")
        if not p.exists():
            p = Path(f"data/interim/{V}.fit.{tag}-gemini-3.1-pro-preview.{ver}.deepseek-chat.json")
    d = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(d, dict):  # fit dosyası: boşluk başlangıcı zaman sayılır (yerleşim kayması yok sayılır)
        return [(g["start"], g["text"]) for g in d["gaps"] if g.get("text") and not g.get("skipped")]
    return [(a["at"], a["text"]) for a in d if a.get("placed") and a.get("text")]


def parse_verdicts(raw: str) -> dict[int, dict]:
    obj = parse_json(raw) or {}
    out = {}
    for m in obj.get("maddeler", []):
        if m.get("karar") in ("cozuldu", "kismen", "hayir"):
            out[int(m["id"])] = m
    return out


def summarize(verdicts: dict[int, dict]) -> dict:
    n = lambda k: sum(1 for i, m in verdicts.items() if m["karar"] == k and i not in HAKEM_DISI)
    c, k = n("cozuldu"), n("kismen")
    return {"cozuldu": c, "kismen": k, "puan": c + 0.5 * k}


def judge(ver: str, items: list[dict], run: int) -> dict:
    descs = "\n".join(f"[{t:.1f} sn] {x}" for t, x in load_descs(ver))
    madde = "\n".join(f'#{m["id"]} (t={m["t"]} sn): hata: {m["hata"]} | beklenen: {m["beklenen"]}'
                      for m in items if m["id"] not in HAKEM_DISI)
    # koşu etiketi önbellek anahtarını değiştirir: tekrarlar gerçekten yeniden sorulur
    raw = _claude(PROMPT % (descs, madde, f"(koşu {run})" if run else ""))
    return parse_verdicts(raw) if raw else {}


def main(argv: list[str]) -> None:
    vers, rep = [], {}
    it = iter(argv)
    for a in it:
        if a == "--repeat":  # örn. w4v,w4g:3  (toplam koşu)
            names, _, n = next(it).partition(":")
            rep = {s: int(n or 3) for s in names.split(",")}
        else:
            vers.append(a)
    items = json.loads(KONTROL.read_text(encoding="utf-8"))["maddeler"]
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for v in vers:
        runs = [judge(v, items, r) for r in range(rep.get(v, 1))]
        res[v] = {"hakem_disi": sorted(HAKEM_DISI),
                  "maddeler": [{"id": i, **m} for i, m in sorted(runs[0].items())],
                  "ozet": summarize(runs[0]),
                  "tekrarlar": [{"ozet": summarize(r), "kararlar": {str(i): m["karar"] for i, m in r.items()}}
                                for r in runs]}
        print(v, res[v]["ozet"], [r["ozet"]["puan"] for r in res[v]["tekrarlar"]])
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])

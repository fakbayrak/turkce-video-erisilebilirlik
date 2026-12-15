"""Hece etiketli sentetik sıkıştırma verisi (#38): kaynak toplama, hedef hesaplama, toplu LLM + kodla doğrulama."""
from __future__ import annotations

import json
from pathlib import Path

from tvacc.gaps import count_syllables
from tvacc.llm import chat, parse_json

RATIOS = (0.7, 0.5, 0.35)
MIN_TARGET = 6
TOL = 1  # |gerçek - hedef| <= TOL "tuttu"; kısa-uzun etiket doğruluğu için iki yönlü

SYSTEM = """Sen Türkçe sesli betimleme editörüsün. Her öğedeki betimlemeyi, verilen hedef hece sayısına olabildiğince yakın (hedefi aşmadan) kısaltırsın.
Kurallar: önce asıl eylemi ve kimin yaptığını koru (özne + ana yüklem + nesne), sonra ayrıntıyı at; zaman/kip değiştirme (şimdiki zaman kalsın); yeni bilgi ekleme; film terimi kullanma; doğal, dilbilgisi doğru Türkçe.
Türkçede hece sayısı ünlü sayısıdır. Yanıt yalnız JSON: {"sonuclar":[{"id":0,"metin":"..."}]}"""


def targets(src_syl: int) -> list[int]:
    """Kaynağın oranlarına göre tekil hedefler; en az MIN_TARGET, kaynaktan küçük olmalı."""
    ts = {max(MIN_TARGET, round(src_syl * r)) for r in RATIOS}
    return sorted((t for t in ts if t < src_syl), reverse=True)


def held(syl: int, target: int, text: str = "x") -> bool:
    return bool(text) and abs(syl - target) <= TOL


def collect_sources(root: Path = Path(".")) -> list[tuple[str, str]]:
    """(klip, cümle) — yalnız dev+reserve; test klipleri hiç okunmaz."""
    splits = json.loads((root / "data/annotations/splits.json").read_text(encoding="utf-8"))
    seen, out = set(), []
    for clip in splits["dev"] + splits["reserve"]:
        for f in sorted((root / "data/interim").glob(f"{clip}.*.json")):
            if ".desc." not in f.name and ".fit." not in f.name:
                continue
            for g in json.loads(f.read_text(encoding="utf-8")).get("gaps", []):
                for s in [g.get("original"), g.get("betimleme"), *(g.get("cumleler") or [])]:
                    s = (s or "").strip()
                    if s and s not in seen and count_syllables(s) > MIN_TARGET:
                        seen.add(s)
                        out.append((clip, s))
    return out


def valid(src: str, out: str) -> bool:
    """Elenecekler: boş, kaynakla aynı, kaynaktan uzun çıktı."""
    return bool(out) and out != src and count_syllables(out) <= count_syllables(src)


def kept_verb(src: str, out: str) -> bool:
    """Kaba içerik ölçüsü: kaynağın son kelimesinin (ana yüklem) ilk 4 harfi çıktıda geçiyor mu."""
    w = src.rstrip(" .!?").split()[-1].lower()[:4]
    return w in out.lower()


def _ask(provider, messages) -> dict[int, str]:
    raw = chat(provider, messages, json_mode=True)
    res = (parse_json(raw) or {}).get("sonuclar") or []  # bozuk JSON -> boş -> gecerli=false
    return {r["id"]: (r.get("metin") or "").strip() for r in res if isinstance(r, dict) and "id" in r}


class QuotaStop(Exception):
    pass


def compress_batch(items: list[dict], provider: str = "deepseek", budget: list[int] | None = None) -> list[dict]:
    """items: {kaynak, hedef_hece,...}. cikti/cikti_hece/etiket_hece/tuttu/gecerli/deneme ekler.
    budget=[kalan_çağrı] paylaşılan sayaç; bitince QuotaStop. En fazla 2 geri bildirim turu."""
    def prompt(ids, note=""):
        return note + json.dumps([{"id": i, "betimleme": items[i]["kaynak"], "hedef_hece": items[i]["hedef_hece"]} for i in ids],
                                 ensure_ascii=False)
    for it in items:
        it.update(cikti="", cikti_hece=0, etiket_hece=0, tuttu=False, gecerli=False, deneme=0)
    pending = list(range(len(items)))
    user = prompt(pending)
    for attempt in (1, 2, 3):
        if budget is not None:
            if budget[0] <= 0:
                raise QuotaStop
            budget[0] -= 1
        got = _ask(provider, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}])
        for i in pending:
            t = got.get(i, "")
            it = items[i]
            n = count_syllables(t)
            it.update(cikti=t, cikti_hece=n, etiket_hece=n, deneme=attempt, tuttu=held(n, it["hedef_hece"], t),
                      gecerli=valid(it["kaynak"], t))
        pending = [i for i in pending if not items[i]["tuttu"]]
        if not pending:
            break
        fb = "; ".join(f'id {i}: {items[i]["cikti_hece"]} hece oldu, hedef {items[i]["hedef_hece"]} '
                       f'({abs(items[i]["cikti_hece"] - items[i]["hedef_hece"])} hece '
                       f'{"fazla" if items[i]["cikti_hece"] > items[i]["hedef_hece"] else "az"})' for i in pending)
        user = prompt(pending, f"Önceki denemede hece sayıları tutmadı ({fb}). Yalnız bu öğeleri hedefe yaklaştırarak yeniden yaz; yine özne+ana yüklem+nesneyi koru.\n")
    return items

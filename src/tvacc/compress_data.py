"""Hece etiketli sentetik sıkıştırma verisi (#38): kaynak toplama, hedef hesaplama, toplu LLM + kodla doğrulama."""
from __future__ import annotations

import json
import random
import re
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


MIN_SYL_DROP = 2
MAX_SYL_RATIO = 0.90
MIN_WORDS = 2
MIN_STEM_OVERLAP = 0.30

_TR_LETTERS = "A-Za-zÇĞİÖŞÜÂÎÛçğıöşüâîû"
_WORD_RE = re.compile(f"[{_TR_LETTERS}]+")
# Geniş/geçmiş zaman son ekleri (şimdiki -yor/-yorlar dışındaki son çekimli yüklem).
_NON_PRESENT_END_RE = re.compile(
    r"(?:[aeıioöuü]r|d[ıiuü]|t[ıiuü]|m[ıiuü]ş)(?:lar|ler)?$"
)
_DANGLING_WORD_RE = re.compile(
    r"\b(?:ve|ile|ama|veya|ya|ki|de|da|ise|için|gibi)\s*[.!?\"')]?$"
)
_BAD_PUNCT_RE = re.compile(r"[,;:]\s*[.!?]|[.!?]\s*[.,;:]|\s[.,;:]|\.\.|,,")
_TRUNCATED_ABBR_RE = re.compile(rf"\b[{_TR_LETTERS}]\.\s*$")
_EDGE_SINGLE_QUOTE_RE = re.compile(r"(?:^|[\s:])'|'(?:\s|$|[.,;!?])")
# Varoluş / sıfat olan ve -r ile biten sık yanlış pozitifler.
_NON_VERB_FINAL_WORDS = {"var", "ağır", "biber", "peynir", "şeker", "çadır", "demir", "kömür", "mısır", "yazar", "pazar", "kenar", "duvar", "haber"}


def _tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _tr_words(text: str) -> list[str]:
    return _WORD_RE.findall(_tr_lower(text))


def _stems(text: str) -> set[str]:
    return {w[:3] if len(w) >= 3 else w for w in _tr_words(text) if len(w) >= 2}


def load_allowed_clips(
    splits_path: Path = Path("data/annotations/splits.json"),
) -> tuple[set[str], set[str]]:
    """splits.json'dan (izinli dev+reserve, yasak test) klip kümelerini döndürür."""
    splits = json.loads(Path(splits_path).read_text(encoding="utf-8"))
    return set(splits["dev"]) | set(splits["reserve"]), set(splits["test"])


def has_tense_shift(src: str, out: str) -> bool:
    """Kaynak -yor şimdiki zamanken çıktıda -ar/-er/-dı/-mış vb. kip kayması varsa True."""
    sws = _tr_words(src)
    ows = _tr_words(out)
    if not sws or not ows:
        return False
    sw_set = set(sws)
    last_s, last_o = sws[-1], ows[-1]
    if (
        last_s.endswith(("yor", "yorlar"))
        and not last_o.endswith(("yor", "yorlar"))
        and len(last_o) >= 4
        and last_o not in sw_set
        and last_o not in _NON_VERB_FINAL_WORDS
        and _NON_PRESENT_END_RE.search(last_o)
    ):
        return True
    # Çok cümleli / isim yüklemli sonlarda iç cümle -yor -> aynı kök geniş/geçmiş zaman kayması.
    for ow in ows:
        if len(ow) < 4 or ow in sw_set or ow in _NON_VERB_FINAL_WORDS:
            continue
        if not _NON_PRESENT_END_RE.search(ow):
            continue
        stem = _NON_PRESENT_END_RE.sub("", ow)
        if len(stem) >= 2 and any(
            re.fullmatch(re.escape(stem) + r"[ıiuü]?yor(?:lar)?", sw) for sw in sw_set
        ):
            return True
    return False


def has_format_or_content_defect(src: str, out: str) -> str | None:
    """Bozuk noktalama, kesik son, aşırı kısa parça veya halüsinasyon varsa sebep kodu döndürür."""
    t = out.strip()
    if t.count("(") != t.count(")") or t.count("[") != t.count("]") or t.count('"') % 2 != 0:
        return "dengesiz_ayrac"
    if len(_EDGE_SINGLE_QUOTE_RE.findall(t)) % 2 != 0:
        return "dengesiz_ayrac"
    if t[-1] not in ".!?\"')":
        return "kesik_son"
    if _BAD_PUNCT_RE.search(t) or _TRUNCATED_ABBR_RE.search(t):
        return "bozuk_noktalama"
    if _DANGLING_WORD_RE.search(_tr_lower(t)):
        return "kesik_son"
    if len(_tr_words(t)) < MIN_WORDS:
        return "cok_kisa"
    src_stems = _stems(src)
    out_stems = _stems(t)
    if not out_stems or not src_stems:
        return "halusinasyon"
    overlap = len(src_stems & out_stems) / len(out_stems)
    if overlap < MIN_STEM_OVERLAP:
        return "halusinasyon"
    return None


def filter_compress_rows(
    rows: list[dict],
    allowed_clips: set[str] | None = None,
    test_clips: set[str] | None = None,
    min_target: int = MIN_TARGET,
    min_drop: int = MIN_SYL_DROP,
    max_ratio: float = MAX_SYL_RATIO,
) -> tuple[list[dict], dict]:
    """Sentetik sıkıştırma satırlarını kurallarla süzer ve tekilleştirir.

    Test klibi veya izin verilmeyen klip görülürse ValueError fırlatır.
    """
    if allowed_clips is None or test_clips is None:
        default_allowed, default_test = load_allowed_clips()
        allowed_clips = default_allowed if allowed_clips is None else allowed_clips
        test_clips = default_test if test_clips is None else test_clips

    counts = {
        "baslangic": len(rows),
        "gecersiz_veya_kisa": 0,
        "az_kisalmis": 0,
        "kip_kaymasi": 0,
        "bozuk_bicim_veya_icerik": 0,
        "tekillestirme": 0,
    }
    sub_reasons: dict[str, int] = {}
    rejected_samples: list[dict] = []
    candidates: list[dict] = []

    def reject(reason: str, row: dict, detail: str | None = None) -> None:
        counts[reason] += 1
        key = detail or reason
        sub_reasons[key] = sub_reasons.get(key, 0) + 1
        if len(rejected_samples) < 50:
            rejected_samples.append({
                "sebep": key,
                "kaynak": row.get("kaynak", ""),
                "cikti": row.get("cikti", ""),
                "kaynak_hece": row.get("kaynak_hece"),
                "etiket_hece": row.get("etiket_hece"),
                "klip": row.get("klip"),
            })

    for row in rows:
        clip = row.get("klip")
        if clip in test_clips:
            raise ValueError(f"Test klibi sızıntısı reddedildi: {clip}")
        if clip not in allowed_clips:
            raise ValueError(f"İzin verilmeyen klip (dev/reserve dışı): {clip}")

        src = (row.get("kaynak") or "").strip()
        out = (row.get("cikti") or "").strip()
        if not row.get("gecerli") or not src or not out or src == out:
            reject("gecersiz_veya_kisa", row, "gecersiz")
            continue
        out_syl = count_syllables(out)
        src_syl = count_syllables(src)
        if row.get("etiket_hece") != out_syl or out_syl < min_target or out_syl > src_syl:
            reject("gecersiz_veya_kisa", row, "hece_tutarsiz_veya_kisa")
            continue
        if row.get("kaynak_hece") != src_syl:
            reject("gecersiz_veya_kisa", row, "kaynak_hece_tutarsiz")
            continue
        if (src_syl - out_syl) < min_drop or (out_syl / src_syl) > max_ratio:
            reject("az_kisalmis", row)
            continue
        if has_tense_shift(src, out):
            reject("kip_kaymasi", row)
            continue
        defect = has_format_or_content_defect(src, out)
        if defect is not None:
            reject("bozuk_bicim_veya_icerik", row, defect)
            continue

        item = dict(row)
        item["kaynak"] = src
        item["cikti"] = out
        item["kept_verb"] = kept_verb(src, out)
        candidates.append(item)

    best: dict[tuple[str, int], dict] = {}
    for item in candidates:
        key = (item["kaynak"], item["etiket_hece"])
        score = (
            1 if item["kept_verb"] else 0,
            1 if item.get("tuttu") else 0,
            -abs(item["etiket_hece"] - item.get("hedef_hece", item["etiket_hece"])),
            -int(item.get("deneme", 99)),
        )
        prev = best.get(key)
        if prev is None:
            best[key] = item
        else:
            prev_score = (
                1 if prev["kept_verb"] else 0,
                1 if prev.get("tuttu") else 0,
                -abs(prev["etiket_hece"] - prev.get("hedef_hece", prev["etiket_hece"])),
                -int(prev.get("deneme", 99)),
            )
            counts["tekillestirme"] += 1
            if score > prev_score:
                reject_item = prev
                best[key] = item
            else:
                reject_item = item
            if len(rejected_samples) < 50:
                rejected_samples.append({
                    "sebep": "tekillestirme",
                    "kaynak": reject_item["kaynak"],
                    "cikti": reject_item["cikti"],
                    "kaynak_hece": reject_item["kaynak_hece"],
                    "etiket_hece": reject_item["etiket_hece"],
                    "klip": reject_item.get("klip"),
                })

    kept = list(best.values())
    counts["kalan"] = len(kept)
    return kept, {"sayac": counts, "alt_sebepler": sub_reasons, "elenen_ornekler": rejected_samples}


def format_turna_input(kaynak: str, hedef_hece: int) -> str:
    """Eğitim ve çıkarım için tek standart TURNA girdi biçimi."""
    return f"kisalt <hece:{int(hedef_hece)}>: {kaynak.strip()}"


def split_grouped(
    rows: list[dict],
    val_ratio: float = 0.10,
    seed: int = 42,
) -> tuple[list[dict], list[dict]]:
    """Kaynak cümleye göre gruplu bölme (aynı kaynak hem train hem val'de yer almaz)."""
    groups: dict[str, list[dict]] = {}
    for row in rows:
        key = row["kaynak"].strip()
        groups.setdefault(key, []).append(row)
    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    if len(keys) <= 1 or val_ratio <= 0:
        n_val = 0
    else:
        n_val = min(len(keys) - 1, max(1, round(len(keys) * val_ratio)))
    val_keys = set(keys[:n_val])
    train: list[dict] = []
    val: list[dict] = []
    for key in keys:
        (val if key in val_keys else train).extend(groups[key])
    return train, val

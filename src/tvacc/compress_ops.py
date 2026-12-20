"""Türkçe sıkıştırma işlemleri analizi (#47): yüzeysel/biçimbilimsel sinyaller, birleştirme, anlamlılık ve strateji-metrik ilişkisi."""
from __future__ import annotations

import math
import re
from typing import Any

from tvacc.as3_eval import mcnemar_exact, paired_bootstrap
from tvacc.compress_data import _tr_lower, _tr_words, has_format_or_content_defect, has_tense_shift, kept_verb
from tvacc.gaps import count_syllables

COMP_METHODS: tuple[str, ...] = ("llm_fit", "llm_best_of_n", "turna_m3")
COMPARISONS: tuple[tuple[str, str], ...] = (
    ("turna_m3", "llm_fit"),
    ("turna_m3", "llm_best_of_n"),
    ("llm_best_of_n", "llm_fit"),
)
OZNE_VALUES: tuple[str, ...] = ("yok", "kisaltma", "tam")
ANLAM_VALUES: tuple[str, ...] = ("yok", "hafif_eksik", "agir_hata")
LABEL_BOOL_FIELDS: tuple[str, ...] = (
    "zarf_fiil",
    "sifat_zarf_eksiltme",
    "cumle_olay_atma",
    "ekle_yogunlastirma",
    "sozcuk_degistirme",
)
SURFACE_BINARY_FIELDS: tuple[str, ...] = (
    "sentence_dropped",
    "zarf_fiil_added",
    "head_token_dropped",
)
LABEL_BINARY_SUMMARY_KEYS: tuple[str, ...] = (
    "zarf_fiil",
    "ozne_dusurme_tam",
    "ozne_dusurme_kisaltma",
    "ozne_dusurme_herhangi",
    "sifat_zarf_eksiltme",
    "cumle_olay_atma",
    "ekle_yogunlastirma",
    "sozcuk_degistirme",
    "anlam_kaymasi_agir",
)
STRATEGY_LINK_BOOL_KEYS: tuple[str, ...] = (
    "zarf_fiil",
    "ozne_dusurme_herhangi",
    "ozne_dusurme_tam",
    "sifat_zarf_eksiltme",
    "cumle_olay_atma",
    "ekle_yogunlastirma",
    "sozcuk_degistirme",
    "sentence_dropped",
    "zarf_fiil_added",
    "head_token_dropped",
)

# shortcut: `;` Türkçe sesli betimlemede sıkça `.` yerine bağımsız yan cümle ayırıcısı olarak kullanılır; gerçek liste-içi noktalı virgül çıkarsa ayrıştırıcı geliştirilmeli.
_SENT_SPLIT_RE = re.compile(r"[.!?;]+")
_DUP_VOWEL_RE = re.compile(r"([aeıioöuü])\1+")

_VOWELS = frozenset("aeıioöuü")
_VOICELESS = frozenset("fstkçşhp")
_HIGH_HARMONY: dict[str, str] = {
    "a": "ı",
    "ı": "ı",
    "e": "i",
    "i": "i",
    "o": "u",
    "u": "u",
    "ö": "ü",
    "ü": "ü",
}
_LOW_HARMONY: dict[str, str] = {
    "a": "a",
    "ı": "a",
    "o": "a",
    "u": "a",
    "e": "e",
    "i": "e",
    "ö": "e",
    "ü": "e",
}

_KEN_TENSE_RE = re.compile(
    r"^([a-zçğıöşüâîû]{2,}?)(?:[aeıiuü]r|yor|m[ıiuü]ş|[ae]c[ae]k|m[ae]z|m[ae]kt[ae]|d[ıiuü]kt[ae])ken$"
)
_KEN_SPECIAL_CONVERBS = frozenset(
    {
        "iken",
        "derken",
        "yerken",
        "varken",
        "yokken",
        "değilken",
        "hazırken",
        "küçükken",
        "çocukken",
        "gençken",
        "büyükken",
        "yalnızken",
        "açken",
        "tokken",
        "sağken",
        "ölüyken",
    }
)
_KEN_BLACKLIST = frozenset(
    {
        "erken",
        "diken",
        "köken",
        "etken",
        "manken",
        "mesken",
        "yelken",
        "ülken",
        "sirken",
        "tüken",
        "çöken",
        "ürken",
        "çeken",
        "döken",
        "söken",
        "büken",
        "eken",
        "seken",
        "teken",
        "leken",
        "öfken",
    }
)
_IP_BLACKLIST = frozenset(
    {
        "sahip",
        "ekip",
        "garip",
        "tabip",
        "hatip",
        "rakip",
        "takip",
        "tertip",
        "nasip",
        "cazip",
        "katip",
        "kâtip",
        "kulüp",
        "grup",
        "kalıp",
        "üslup",
        "mektup",
        "şurup",
        "kutup",
        "galip",
        "talip",
        "salip",
        "muhip",
        "nesip",
        "meczup",
        "mahcup",
        "mağlup",
        "mensup",
        "mergup",
        "matlup",
        "yakup",
        "eyüp",
    }
)
_ARAK_BLACKLIST = frozenset(
    {
        "gerek",
        "durak",
        "tarak",
        "çorak",
        "çırak",
        "varak",
        "direk",
        "yürek",
        "kürek",
        "börek",
        "çörek",
        "çeyrek",
        "çerek",
        "terek",
        "orak",
    }
)
_INCA_BLACKLIST = frozenset(
    {
        "ince",
        "karınca",
        "sakınca",
        "düşünce",
        "boyunca",
        "oyunca",
        "onca",
        "bunca",
        "şunca",
        "yalınca",
        "yonca",
        "kanca",
        "amca",
        "fince",
        "çince",
        "latince",
    }
)
_MADAN_BLACKLIST = frozenset(
    {
        "sinemadan",
        "elmadan",
        "kremadan",
        "temadan",
        "şemadan",
        "hurmadan",
        "yarımadan",
        "damadan",
        "yamadan",
        "kamadan",
        "armadan",
        "aşamadan",
    }
)
_HEAD_STOPWORDS = frozenset(
    {
        "bir",
        "bu",
        "şu",
        "o",
        "ve",
        "ile",
        "de",
        "da",
        "ise",
        "ama",
        "fakat",
        "ancak",
        "sonra",
        "önce",
        "artık",
        "hemen",
        "yine",
        "hala",
        "hâlâ",
        "çok",
        "daha",
        "en",
        "hiç",
        "her",
        "bazı",
        "tüm",
        "bütün",
        "diğer",
        "öteki",
        "ya",
        "hem",
        "ne",
        "mi",
        "mı",
        "mu",
        "mü",
    }
)

_DIKCE_RE = re.compile(r"^([a-zçğıöşüâîû]{2,})([dt])([ıiuü])kç([ae])$")
_MADAN_RE = re.compile(r"^([a-zçğıöşüâîû]{2,})m([ae])d([ae])n$")
_INCA_RE = re.compile(r"^([a-zçğıöşüâîû]{2,})([ıiuü])nc([ae])$")
_ARAK_RE = re.compile(r"^([a-zçğıöşüâîû]{2,})([ae])r([ae])k$")
_IP_RE = re.compile(r"^([a-zçğıöşüâîû]{2,})([ıiuü])p$")


def _last_vowel(text: str) -> str | None:
    for ch in reversed(text):
        if ch in _VOWELS:
            return ch
        if ch == "â":
            return "a"
        if ch == "î":
            return "i"
        if ch == "û":
            return "u"
    return None


def _strip_buffer_y(stem: str) -> str:
    if len(stem) >= 3 and stem.endswith("y") and stem[-2] in _VOWELS:
        return stem[:-1]
    return stem


def _converb_root(word: str) -> str | None:
    """Türkçe zarf-fiil ise normalize fiil kökünü, değilse None döndürür."""
    w = _DUP_VOWEL_RE.sub(r"\1", word)
    if len(w) < 4:
        return None

    # 1. -ken (fiil zaman eki + -ken, özel ek-fiil/sıfat -ken veya -yken)
    if w.endswith("ken"):
        if w in _KEN_BLACKLIST:
            return None
        if w in _KEN_SPECIAL_CONVERBS:
            return "i" if w == "iken" else w[:-3]
        m = _KEN_TENSE_RE.match(w)
        if m:
            return m.group(1)
        if w.endswith("yken") and len(w) >= 6 and w[-5] in _VOWELS:
            return w[:-4]
        return None

    # 2. -dıkça/-dikçe/-dukça/-dükçe/-tıkça/-tikçe/-tukça/-tükçe
    m = _DIKCE_RE.match(w)
    if m:
        stem, cons, v1, v2 = m.groups()
        lv = _last_vowel(stem)
        if lv is not None and _HIGH_HARMONY[lv] == v1 and _LOW_HARMONY[lv] == v2:
            expected_cons = "t" if stem[-1] in _VOICELESS else "d"
            if cons == expected_cons:
                return stem
        return None

    # 3. -madan/-meden
    m = _MADAN_RE.match(w)
    if m and w not in _MADAN_BLACKLIST:
        stem, v1, v2 = m.groups()
        lv = _last_vowel(stem)
        if lv is not None and v1 == v2 and _LOW_HARMONY[lv] == v1:
            return stem
        return None

    # 4. -ınca/-ince/-unca/-ünce / -yınca/-yince/-yunca/-yünce
    m = _INCA_RE.match(w)
    if m and w not in _INCA_BLACKLIST:
        stem = _strip_buffer_y(m.group(1))
        v1, v2 = m.group(2), m.group(3)
        lv = _last_vowel(stem)
        if len(stem) >= 2 and lv is not None and _HIGH_HARMONY[lv] == v1 and _LOW_HARMONY[lv] == v2:
            return stem
        return None

    # 5. -arak/-erek / -yarak/-yerek
    m = _ARAK_RE.match(w)
    if m and w not in _ARAK_BLACKLIST:
        stem = _strip_buffer_y(m.group(1))
        v1, v2 = m.group(2), m.group(3)
        lv = _last_vowel(stem)
        if len(stem) >= 2 and lv is not None and v1 == v2 and _LOW_HARMONY[lv] == v1:
            return stem
        return None

    # 6. -ıp/-ip/-up/-üp / -yıp/-yip/-yup/-yüp
    m = _IP_RE.match(w)
    if m and w not in _IP_BLACKLIST:
        stem = _strip_buffer_y(m.group(1))
        v1 = m.group(2)
        lv = _last_vowel(stem)
        if len(stem) >= 2 and lv is not None and _HIGH_HARMONY[lv] == v1:
            return stem
        return None

    return None


def detect_converbs(text: str) -> list[str]:
    """Metindeki Türkçe zarf-fiil biçimlerini sırasıyla döndürür (küçük harf)."""
    return [w for w in _tr_words(text or "") if _converb_root(w) is not None]


def count_sentences(text: str) -> int:
    """Noktalama (`.`, `!`, `?`, `;`) ile ayrılmış sözcük içeren cümle/yan cümle sayısını döndürür."""
    if not text or not text.strip():
        return 0
    return sum(1 for seg in _SENT_SPLIT_RE.split(text) if _tr_words(seg))


def novel_token_ratio(src: str, out: str) -> float:
    """Çıktıda olup kaynakta tam veya 4+ harf önek eşleşmesi bulunmayan kelimelerin oranı."""
    out_words = _tr_words(out or "")
    if not out_words:
        return 0.0
    src_words = _tr_words(src or "")
    src_set = set(src_words)
    src_pref4 = {w[:4] for w in src_words if len(w) >= 4}
    novel = sum(
        1 for w in out_words if not (w in src_set or (len(w) >= 4 and w[:4] in src_pref4))
    )
    return float(novel / len(out_words))


def _head_token_dropped(src: str, out: str) -> bool:
    src_words = _tr_words(src or "")
    if not src_words:
        return False
    out_words = _tr_words(out or "")
    if not out_words:
        return True
    content = [w for w in src_words if w not in _HEAD_STOPWORDS]
    heads = (content if content else src_words)[:2]
    out_set = set(out_words)
    out_pref4 = {w[:4] for w in out_words if len(w) >= 4}
    return not any(h in out_set or (len(h) >= 4 and h[:4] in out_pref4) for h in heads)


def extract_surface_ops(
    src: str,
    out: str,
    src_syl: int | None = None,
    out_syl: int | None = None,
) -> dict[str, Any]:
    """Kaynak ve sıkıştırılmış çıktı arasındaki yüzeysel/biçimbilimsel sinyalleri hesaplar."""
    src_clean = (src or "").strip()
    out_clean = (out or "").strip()

    src_sentences = count_sentences(src_clean)
    out_sentences = count_sentences(out_clean)
    src_words = _tr_words(src_clean)
    out_words = _tr_words(out_clean)
    s_syl = count_syllables(src_clean) if src_syl is None else int(src_syl)
    o_syl = count_syllables(out_clean) if out_syl is None else int(out_syl)

    src_converbs = detect_converbs(src_clean)
    out_converbs = detect_converbs(out_clean)
    src_roots = {r for w in src_converbs if (r := _converb_root(w)) is not None}
    added_converbs = [
        w for w in out_converbs if (r := _converb_root(w)) is not None and r not in src_roots
    ]

    word_drop_ratio = (len(src_words) - len(out_words)) / len(src_words) if src_words else 0.0
    if src_clean and out_clean:
        verb_kept = bool(kept_verb(src_clean, out_clean)) if src_words else False
        tense_shift = bool(has_tense_shift(src_clean, out_clean))
        defect = has_format_or_content_defect(src_clean, out_clean)
    else:
        verb_kept = False
        tense_shift = False
        defect = "bos" if not out_clean else None

    return {
        "src_sentences": src_sentences,
        "out_sentences": out_sentences,
        "sentence_dropped": out_sentences < src_sentences,
        "src_words": len(src_words),
        "out_words": len(out_words),
        "word_drop_ratio": float(word_drop_ratio),
        "src_syl": s_syl,
        "out_syl": o_syl,
        "syl_saved": s_syl - o_syl,
        "src_converbs": src_converbs,
        "out_converbs": out_converbs,
        "added_converbs": added_converbs,
        "zarf_fiil_added": bool(added_converbs),
        "novel_token_ratio": novel_token_ratio(src_clean, out_clean),
        "head_token_dropped": _head_token_dropped(src_clean, out_clean),
        "kept_verb": verb_kept,
        "tense_shift": tense_shift,
        "format_defect": defect,
    }


def _is_overflow_item(item: dict[str, Any]) -> bool:
    if "is_overflow" in item:
        return bool(item["is_overflow"])
    return int(item.get("original_syl", 0)) > int(item.get("max_syl", 0))


def _get_bs(rec: dict[str, Any], key: str) -> float | None:
    bs = rec.get("bertscore")
    if isinstance(bs, dict) and bs.get(key) is not None:
        return float(bs[key])
    alt = rec.get(f"bertscore_{key}")
    return float(alt) if alt is not None else None


def _get_fluency(rec: dict[str, Any], key: str) -> float | None:
    val = rec.get(key)
    if val is not None:
        return float(val)
    fl = rec.get("fluency")
    if isinstance(fl, dict) and fl.get(key) is not None:
        return float(fl[key])
    return None


def _normalize_enum(val: Any, allowed: tuple[str, ...], field: str, key: tuple[str, int, str]) -> str:
    s = _tr_lower(str(val or "")).strip()
    if s not in allowed:
        raise ValueError(f"Geçersiz {field} değeri ({key}): {val!r}; izinli={allowed}")
    return s


def _label_key(lbl: dict[str, Any]) -> tuple[str, int, str]:
    return (str(lbl["clip"]), int(lbl["id"]), str(lbl["method"]))


def merge_and_check(
    items: list[dict[str, Any]],
    labels: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Taşan boşluk × 3 yöntem kayıtlarını yüzeysel sinyaller ve dilbilimsel etiketlerle birleştirir."""
    label_map: dict[tuple[str, int, str], dict[str, Any]] = {}
    for lbl in labels:
        key = _label_key(lbl)
        if key in label_map:
            raise ValueError(f"Tekrarlanan etiket anahtarı: {key}")
        label_map[key] = lbl

    records: list[dict[str, Any]] = []
    discrepancies: list[dict[str, Any]] = []
    matched_keys: set[tuple[str, int, str]] = set()

    for item in items:
        if not _is_overflow_item(item):
            continue
        clip = str(item["clip"])
        item_id = int(item["id"])
        orig = str(item.get("original") or "")
        orig_syl = int(item["original_syl"]) if item.get("original_syl") is not None else None
        duration = float(item.get("duration", 0.0))
        max_syl = int(item.get("max_syl", 0))

        for method in COMP_METHODS:
            rec = item[method]
            out_text = str(rec.get("text") or "")
            out_syl = int(rec["syl"]) if rec.get("syl") is not None else None
            surface = extract_surface_ops(orig, out_text, src_syl=orig_syl, out_syl=out_syl)

            merged: dict[str, Any] = {
                "clip": clip,
                "id": item_id,
                "method": method,
                "duration": duration,
                "max_syl": max_syl,
                "original": orig,
                "original_syl": surface["src_syl"],
                "text": out_text,
                "syl": surface["out_syl"],
                "syl_fits": bool(rec.get("syl_fits", False)),
                "fits_1x": bool(rec.get("fits_1x", False)),
                "fits_fast": bool(rec.get("fits_fast", False)),
                "bertscore_P": _get_bs(rec, "P"),
                "bertscore_R": _get_bs(rec, "R"),
                "bertscore_F1": _get_bs(rec, "F1"),
                "nll": _get_fluency(rec, "nll"),
                "ppl": _get_fluency(rec, "ppl"),
                **surface,
            }

            key = (clip, item_id, method)
            lbl = label_map.get(key)
            if lbl is not None:
                matched_keys.add(key)
                ozne = _normalize_enum(lbl.get("ozne_dusurme"), OZNE_VALUES, "ozne_dusurme", key)
                anlam = _normalize_enum(lbl.get("anlam_kaymasi"), ANLAM_VALUES, "anlam_kaymasi", key)
                bool_vals = {f: bool(lbl.get(f, False)) for f in LABEL_BOOL_FIELDS}
                ops_count = sum(int(bool_vals[f]) for f in LABEL_BOOL_FIELDS) + int(ozne != "yok")

                merged.update(
                    {
                        "label_present": True,
                        **bool_vals,
                        "ozne_dusurme": ozne,
                        "anlam_kaymasi": anlam,
                        "ops_count": ops_count,
                        "not": str(lbl.get("not") or ""),
                    }
                )

                def _warn(code: str, severity: str, detail: str) -> None:
                    discrepancies.append(
                        {
                            "clip": clip,
                            "id": item_id,
                            "method": method,
                            "code": code,
                            "severity": severity,
                            "detail": detail,
                            "original": orig,
                            "text": out_text,
                        }
                    )

                if merged["zarf_fiil_added"] and not bool_vals["zarf_fiil"]:
                    _warn(
                        "zarf_fiil_otomatik_var_etiket_yok",
                        "warning",
                        f"Otomatik eklenen zarf-fiil: {merged['added_converbs']}",
                    )
                elif not merged["zarf_fiil_added"] and bool_vals["zarf_fiil"]:
                    _warn(
                        "zarf_fiil_etiket_var_otomatik_yok",
                        "info",
                        f"Etiket zarf_fiil=True ama yeni zarf-fiil tespit edilmedi (çıktı zarf-fiilleri: {merged['out_converbs']})",
                    )

                if merged["sentence_dropped"] and not bool_vals["cumle_olay_atma"] and not bool_vals["zarf_fiil"]:
                    _warn(
                        "cumle_dustu_ama_atma_ve_zarf_fiil_yok",
                        "warning",
                        f"Cümle sayısı {merged['src_sentences']} -> {merged['out_sentences']}, ama cumle_olay_atma=False ve zarf_fiil=False",
                    )

                if merged["head_token_dropped"] and ozne == "yok":
                    _warn(
                        "bas_sozcuk_dustu_ama_ozne_yok",
                        "info",
                        "Kaynağın ilk 1-2 içerik kelimesi çıktıda yok ama ozne_dusurme='yok'",
                    )
            else:
                merged.update(
                    {
                        "label_present": False,
                        **{f: None for f in LABEL_BOOL_FIELDS},
                        "ozne_dusurme": None,
                        "anlam_kaymasi": None,
                        "ops_count": None,
                        "not": "",
                    }
                )

            records.append(merged)

    for key, lbl in sorted(label_map.items()):
        if key not in matched_keys:
            discrepancies.append(
                {
                    "clip": key[0],
                    "id": key[1],
                    "method": key[2],
                    "code": "eslesmeyen_etiket",
                    "severity": "warning",
                    "detail": "Etiket taşan test öğeleri içinde bulunamadı",
                    "original": "",
                    "text": "",
                }
            )

    return records, discrepancies


def _mean_or_none(vals: list[float]) -> float | None:
    finite = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    return round(sum(finite) / len(finite), 4) if finite else None


def _count_rate(rows: list[dict[str, Any]], pred) -> dict[str, int | float | None]:
    n = len(rows)
    if n == 0:
        return {"count": 0, "rate": None}
    cnt = sum(1 for r in rows if pred(r))
    return {"count": cnt, "rate": round(cnt / n, 4)}


def _extract_binary(row: dict[str, Any], key: str) -> bool:
    if key == "ozne_dusurme_tam":
        return row.get("ozne_dusurme") == "tam"
    if key == "ozne_dusurme_kisaltma":
        return row.get("ozne_dusurme") == "kisaltma"
    if key == "ozne_dusurme_herhangi":
        return row.get("ozne_dusurme") in ("kisaltma", "tam")
    if key == "anlam_kaymasi_yok":
        return row.get("anlam_kaymasi") == "yok"
    if key == "anlam_kaymasi_hafif":
        return row.get("anlam_kaymasi") == "hafif_eksik"
    if key == "anlam_kaymasi_agir":
        return row.get("anlam_kaymasi") == "agir_hata"
    return bool(row.get(key))


def _summarize_method_records(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    labeled = [r for r in rows if r.get("label_present")]
    n_labeled = len(labeled)

    sent_cnt = sum(1 for r in rows if r.get("sentence_dropped"))
    zf_add_cnt = sum(1 for r in rows if r.get("zarf_fiil_added"))
    head_cnt = sum(1 for r in rows if r.get("head_token_dropped"))

    strategy_keys = (
        "zarf_fiil",
        "ozne_dusurme_tam",
        "ozne_dusurme_kisaltma",
        "ozne_dusurme_herhangi",
        "sifat_zarf_eksiltme",
        "cumle_olay_atma",
        "ekle_yogunlastirma",
        "sozcuk_degistirme",
        "anlam_kaymasi_yok",
        "anlam_kaymasi_hafif",
        "anlam_kaymasi_agir",
    )
    strategies = {
        k: _count_rate(labeled, lambda r, kk=k: _extract_binary(r, kk)) for k in strategy_keys
    }

    return {
        "n": n,
        "n_labeled": n_labeled,
        "sentence_dropped_count": sent_cnt,
        "sentence_dropped_rate": round(sent_cnt / n, 4) if n else None,
        "zarf_fiil_added_count": zf_add_cnt,
        "zarf_fiil_added_rate": round(zf_add_cnt / n, 4) if n else None,
        "head_token_dropped_count": head_cnt,
        "head_token_dropped_rate": round(head_cnt / n, 4) if n else None,
        "mean_word_drop_ratio": _mean_or_none([r["word_drop_ratio"] for r in rows]),
        "mean_novel_token_ratio": _mean_or_none([r["novel_token_ratio"] for r in rows]),
        "mean_syl_saved": _mean_or_none([r["syl_saved"] for r in rows]),
        "kept_verb_rate": round(sum(bool(r.get("kept_verb")) for r in rows) / n, 4) if n else None,
        "tense_shift_rate": round(sum(bool(r.get("tense_shift")) for r in rows) / n, 4) if n else None,
        "mean_ops_per_item": _mean_or_none(
            [r["ops_count"] for r in labeled if r.get("ops_count") is not None]
        ),
        "strategies": strategies,
    }


def _compute_subset_significance(
    rows: list[dict[str, Any]],
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    by_method: dict[str, dict[tuple[str, int], dict[str, Any]]] = {m: {} for m in COMP_METHODS}
    for r in rows:
        m = str(r["method"])
        if m in by_method:
            by_method[m][(str(r["clip"]), int(r["id"]))] = r

    out: dict[str, Any] = {}
    for a_name, b_name in COMPARISONS:
        comp_key = f"{a_name}_vs_{b_name}"
        common_keys = sorted(set(by_method[a_name]) & set(by_method[b_name]))
        pairs = [(by_method[a_name][k], by_method[b_name][k]) for k in common_keys]
        labeled_pairs = [
            (ra, rb) for ra, rb in pairs if ra.get("label_present") and rb.get("label_present")
        ]

        mc: dict[str, Any] = {}
        for metric in SURFACE_BINARY_FIELDS:
            mc[metric] = mcnemar_exact(
                [bool(ra.get(metric)) for ra, _ in pairs],
                [bool(rb.get(metric)) for _, rb in pairs],
            )
        if labeled_pairs:
            for metric in LABEL_BINARY_SUMMARY_KEYS:
                mc[metric] = mcnemar_exact(
                    [_extract_binary(ra, metric) for ra, _ in labeled_pairs],
                    [_extract_binary(rb, metric) for _, rb in labeled_pairs],
                )

        paired: dict[str, Any] = {}
        for metric in ("novel_token_ratio", "word_drop_ratio", "syl_saved"):
            paired[metric] = paired_bootstrap(
                [ra.get(metric) for ra, _ in pairs],
                [rb.get(metric) for _, rb in pairs],
                n_boot=n_boot,
                seed=seed,
            )
        if labeled_pairs:
            paired["ops_count"] = paired_bootstrap(
                [ra.get("ops_count") for ra, _ in labeled_pairs],
                [rb.get("ops_count") for _, rb in labeled_pairs],
                n_boot=n_boot,
                seed=seed,
            )

        out[comp_key] = {"n_pairs": len(pairs), "n_labeled_pairs": len(labeled_pairs), "mcnemar": mc, "paired": paired}
    return out


def _group_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {
            "n": 0,
            "bertscore_P": None,
            "bertscore_R": None,
            "bertscore_F1": None,
            "mean_nll": None,
            "tts_1x_fit_rate": None,
            "tts_12x_fit_rate": None,
            "syl_fit_rate": None,
            "mean_syl_saved": None,
            "mean_novel_token_ratio": None,
        }
    return {
        "n": n,
        "bertscore_P": _mean_or_none([r["bertscore_P"] for r in rows if r.get("bertscore_P") is not None]),
        "bertscore_R": _mean_or_none([r["bertscore_R"] for r in rows if r.get("bertscore_R") is not None]),
        "bertscore_F1": _mean_or_none([r["bertscore_F1"] for r in rows if r.get("bertscore_F1") is not None]),
        "mean_nll": _mean_or_none([r["nll"] for r in rows if r.get("nll") is not None]),
        "tts_1x_fit_rate": round(sum(bool(r.get("fits_1x")) for r in rows) / n, 4),
        "tts_12x_fit_rate": round(sum(bool(r.get("fits_fast")) for r in rows) / n, 4),
        "syl_fit_rate": round(sum(bool(r.get("syl_fits")) for r in rows) / n, 4),
        "mean_syl_saved": _mean_or_none([r["syl_saved"] for r in rows]),
        "mean_novel_token_ratio": _mean_or_none([r["novel_token_ratio"] for r in rows]),
    }


def _compute_strategy_metric_links(records: list[dict[str, Any]]) -> dict[str, Any]:
    links: dict[str, Any] = {}
    diff_keys = ("bertscore_P", "bertscore_R", "bertscore_F1", "mean_nll", "tts_1x_fit_rate", "tts_12x_fit_rate")

    for key in STRATEGY_LINK_BOOL_KEYS:
        pool = records if key in SURFACE_BINARY_FIELDS else [r for r in records if r.get("label_present")]
        if not pool:
            continue
        t_rows = [r for r in pool if _extract_binary(r, key)]
        f_rows = [r for r in pool if not _extract_binary(r, key)]
        t_stats = _group_metrics(t_rows)
        f_stats = _group_metrics(f_rows)
        diffs = {
            mk: (
                round(t_stats[mk] - f_stats[mk], 4)
                if t_stats[mk] is not None and f_stats[mk] is not None
                else None
            )
            for mk in diff_keys
        }
        links[key] = {"true": t_stats, "false": f_stats, "diff_true_minus_false": diffs}

    labeled = [r for r in records if r.get("label_present")]
    if labeled:
        links["anlam_kaymasi"] = {
            lvl: _group_metrics([r for r in labeled if r.get("anlam_kaymasi") == lvl])
            for lvl in ANLAM_VALUES
        }
        links["ozne_dusurme"] = {
            lvl: _group_metrics([r for r in labeled if r.get("ozne_dusurme") == lvl])
            for lvl in OZNE_VALUES
        }
    return links


def summarize_ops(
    records: list[dict[str, Any]],
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    """Kırılımlar, yöntem karşılaştırmalı anlamlılık testleri ve strateji-AS3 metrik ilişkilerini özetler."""
    subsets = {
        "all_overflow": records,
        "short_lt3s": [r for r in records if float(r.get("duration", 0.0)) < 3.0],
        "long_ge3s": [r for r in records if float(r.get("duration", 0.0)) >= 3.0],
    }
    by_subset = {
        sub_name: {
            m: _summarize_method_records([r for r in sub_rows if r.get("method") == m])
            for m in COMP_METHODS
        }
        for sub_name, sub_rows in subsets.items()
    }
    significance = {
        sub_name: _compute_subset_significance(sub_rows, n_boot=n_boot, seed=seed)
        for sub_name, sub_rows in subsets.items()
    }
    return {
        "n_records": len(records),
        "n_labeled_records": sum(1 for r in records if r.get("label_present")),
        "subsets": by_subset,
        "significance": significance,
        "strategy_metric_links": _compute_strategy_metric_links(records),
    }

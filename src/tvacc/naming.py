"""M1 diyalogdan adlandırma: Türkçe kadro sözlüğü, hitap sınıflandırma, konuşmacı eşleme ve boşluk ipuçları.

Tamamen deterministik (saf Python stdlib); GPU ve LLM çağrısı kullanmaz.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

DEFAULT_CAST_DIR = Path("data/cast")

TR_LETTERS = "A-Za-zÇĞİÖŞÜçğıiöşüâîûÂÎÛ"
_NOT_TR_LEFT = rf"(?<![{TR_LETTERS}])"
_NOT_TR_RIGHT = rf"(?![{TR_LETTERS}])"

# Ayırt edici olmayan kaba/genel hitaplar -> asla speaker_map kanıtı olmaz.
GENERIC_TERMS = frozenset({
    "lan", "la", "ulan", "len", "lo",
    "köpek", "it", "hayvan", "herif", "adam", "kadın", "çocuk", "kız",
    "biri", "birisi", "şey", "millet", "arkadaş", "dostum", "moruk", "reis",
    "kanka", "hacım", "hemşehrim", "canım", "tatlım", "hayatım", "aşkım",
    "güzellik", "şekerim", "beyefendi", "hanımefendi", "kuzum",
})

# Tek başına kullanıldığında akrabalık kategorisine giren terimler.
KINSHIP_TERMS = frozenset({
    "baba", "babam", "babacığım", "babacım", "baban", "babası",
    "anne", "ana", "annem", "anam", "anneciğim", "annecim", "annen", "annesi",
    "oğul", "oğlum", "oğlun", "oğlu",
    "kızım", "kızın", "kızı",
    "abi", "abim", "abiciğim", "abicim", "ağabey", "ağabeyim", "abin", "abisi",
    "abla", "ablam", "ablacığım", "ablacım", "ablan", "ablası",
    "kardeş", "kardeşim", "kardeşin", "kardeşi",
    "amca", "amcam", "amcacığım", "amcacım", "amcan", "amcası",
    "teyze", "teyzem", "teyzeciğim", "teyzecim", "teyzen", "teyzesi",
    "dayı", "dayım", "dayıcığım", "dayıcım", "dayın", "dayısı",
    "hala", "halam", "halacığım", "halacım", "halan", "halası",
    "dede", "dedem", "dedeciğim", "dedecim", "deden", "dedesi",
    "nine", "ninem", "ninen", "ninesi",
    "evlat", "evladım", "evladın", "evladı",
    "anneanne", "anneannem", "anneannen", "anneannesi",
    "babaanne", "babaannem", "babaannen", "babaannesi",
})

# Unvan/meslek/rol belirten kelimeler (tekil veya çok sözcüklü ifadede).
ROLE_WORDS = frozenset({
    "bey", "hanım", "abla", "ablam", "abi", "abim", "ağabey",
    "amca", "teyze", "dayı", "hala", "dede", "nine",
    "hoca", "hocam",
    "öğretmen", "öğretmenim", "örtmen", "örtmenim",
    "muhtar", "muhtarım",
    "komiser", "komiserim",
    "müdür", "müdürüm",
    "doktor", "doktorum",
    "müsteşar", "başkan", "başkanım",
    "şef", "şefim", "usta", "ustam",
    "paşa", "efendi", "ağa",
    "memur", "polis", "hemşire", "hakim", "savcı", "avukat",
    "çavuş", "komutan", "yüzbaşı", "binbaşı", "albay", "general",
})

# Yalnızca tekil unvan/meslek/rol (akrabalıktan ayrı tutulanlar).
PURE_ROLE_TERMS = frozenset({
    "hoca", "hocam",
    "öğretmen", "öğretmenim", "örtmen", "örtmenim",
    "muhtar", "muhtarım",
    "komiser", "komiserim",
    "müdür", "müdürüm",
    "doktor", "doktorum",
    "müsteşar", "başkan", "başkanım",
    "şef", "şefim", "usta", "ustam",
    "paşa", "efendi", "ağa",
    "memur", "polis", "hemşire", "hakim", "savcı", "avukat",
    "çavuş", "komutan", "yüzbaşı", "binbaşı", "albay", "general",
})

# Akrabalık / unvan sevgi ve iyelik varyantları.
# Not: "anne" -> "ana" otomatik genişletilmez (bazı yapımlarda "Ana!" ünlemdir);
# kadroda açıkça varsa eşleşir.
VARIANT_MAP: dict[str, tuple[str, ...]] = {
    "baba": ("baba", "babacığım", "babacım", "babam", "baban", "babası"),
    "anne": ("anne", "anneciğim", "annecim", "annem", "annen", "annesi"),
    "ana": ("ana", "anam"),
    "abi": ("abi", "abim", "abiciğim", "abicim", "abin", "abisi"),
    "ağabey": ("ağabey", "ağabeyim"),
    "abla": ("abla", "ablam", "ablacığım", "ablacım", "ablan", "ablası"),
    "kardeş": ("kardeş", "kardeşim", "kardeşin", "kardeşi"),
    "amca": ("amca", "amcam", "amcacığım", "amcacım", "amcan", "amcası"),
    "teyze": ("teyze", "teyzem", "teyzeciğim", "teyzecim", "teyzen", "teyzesi"),
    "dayı": ("dayı", "dayım", "dayıcığım", "dayıcım", "dayın", "dayısı"),
    "hala": ("hala", "halam", "halacığım", "halacım", "halan", "halası"),
    "dede": ("dede", "dedem", "dedeciğim", "dedecim", "deden", "dedesi"),
    "nine": ("nine", "ninem", "ninen", "ninesi"),
    "evlat": ("evlat", "evladım", "evladın", "evladı"),
    "oğul": ("oğul", "oğlum", "oğlun", "oğlu"),
    "öğretmen": ("öğretmen", "öğretmenim"),
    "öğretmenim": ("öğretmenim", "öğretmen"),
    "örtmenim": ("örtmenim", "örtmen"),
    "hoca": ("hoca", "hocam"),
    "hocam": ("hocam", "hoca"),
    "muhtar": ("muhtar", "muhtarım"),
    "muhtarım": ("muhtarım", "muhtar"),
    "komiser": ("komiser", "komiserim"),
    "komiserim": ("komiserim", "komiser"),
}

# Her zaman 3. şahıs olan 2./3. tekil iyelik biçimleri.
POSSESSIVE_2_3_FORMS = frozenset({
    "baban", "babası", "annen", "annesi", "oğlun", "oğlu", "kızın", "kızı",
    "abin", "abisi", "ablan", "ablası", "kardeşin", "kardeşi",
    "amcan", "amcası", "teyzen", "teyzesi", "dayın", "dayısı", "halan", "halası",
    "deden", "dedesi", "ninen", "ninesi", "evladın", "evladı",
    "anneannen", "anneannesi", "babaannen", "babaannesi",
})

# Türkçede neredeyse her zaman 3. şahıs olarak kullanılan 1. tekil iyelik akrabalık biçimleri.
NON_VOCATIVE_1SG_FORMS = frozenset({
    "babam", "annem", "anam", "dedem", "ninem",
    "amcam", "teyzem", "dayım", "halam", "anneannem", "babaannem",
})

# Hem seslenme hem özne (3. şahıs) olabilen 1. tekil iyelik biçimleri.
AMBIGUOUS_1SG_FORMS = frozenset({
    "ablam", "abim", "ağabeyim", "kardeşim", "oğlum", "kızım", "evladım",
    "hocam", "öğretmenim", "örtmenim", "muhtarım", "komiserim",
    "müdürüm", "doktorum", "başkanım", "şefim", "ustam",
})

# Fiil veya cins isimle çakışan özel adlar: yalın halde büyük harf şartı uygulanır.
HOMOGRAPH_PROPER_NAMES = frozenset({
    "gül", "aslan", "emre", "şahin", "duygu", "kaya", "deniz", "güneş",
    "yağmur", "can", "barış", "savaş", "umut", "eren", "çetin", "demir",
    "toprak", "yıldız", "çiçek", "bahar", "eylül", "haziran", "nisan",
})

# Kesme işaretli nominal çekim/iyelik/ek-fiil ekleri.
_APOS_SUFFIX_RE = (
    r"(?:['’](?P<apos_suf>"
    r"[yn]?[ıiuü]|[y]?[ae]|[n]?[ıiuü]n|[dt][ae]n?|[y]?l[ae]"
    r"|[y]?[ıiuü]m|[y]?[ıiuü]z|s[ıiuü]n|d[ıiuü]r|t[ıiuü]r"
    r"|l[ae]r(?:[ıiuü]|[ae]|[ıiuü]n|[dt][ae]n?)?|c[ae]|s[ıiuü]z|l[ıiuü]"
    r"))"
)
# Kesmesiz yaygın hâl ekleri (yalnız büyük harfli ve len >= 4 özel adlarda; ör. Haluku, Meltemi).
_NO_APOS_CASE_RE = (
    r"(?P<no_apos_suf>"
    r"n[ıiuü]n|y[ıiuü]|y[ae]|yl[ae]|d[ae]n|t[ae]n|d[ae]|t[ae]|l[ae]|[ıiuü]n|[ıiuü]|[ae]"
    r")"
)
_COPULA_1SG_RE = re.compile(r"^y?[ıiuü]m$")

_TYPE_PRIORITY = {
    "unvan_rol": 4,
    "ozel_ad": 3,
    "lakap": 2,
    "akrabalik": 1,
    "jenerik": 0,
}

_THIRD_PERSON_DETERMINERS = frozenset({
    "benim", "senin", "onun", "bizim", "sizin", "onların",
    "bir", "şu", "o", "diğer", "başka", "aynı", "kendi", "bütün", "her", "hiçbir",
})

_THIRD_PERSON_NEXT_WORDS = frozenset({
    "da", "de", "bile", "ile", "için", "gibi", "kadar", "hakkında",
    "yüzünden", "sayesinde", "tarafından", "yanında", "evinde",
    "diyor", "dedi", "söyledi", "söylüyor", "söylüyordu",
    "gitti", "gidiyor", "geldi", "geliyor", "oldu", "olur", "olacak", "olmak",
    "yaptı", "yapıyor", "biliyor", "bilmiyor", "bilemezdi",
    "verdi", "veriyor", "vermiyor", "aldı", "alıyor", "gördü", "görüyor",
    "sevdi", "seviyor", "izin", "var", "yok", "değil", "değildi",
    "senin", "benim", "onun", "bizim", "sizin", "onların",
})

_SELF_INTRO_BLOCK_NEXT = frozenset({
    "olmak", "olurum", "olacağım", "olarak", "gibi", "kadar", "değil", "değilim",
    "diye", "ile", "için", "sanıyor", "sandım", "zannet", "yerine", "hariç",
    "dışında", "kardeşi", "oğlu", "kızı", "babası", "annesi", "eşi", "arkadaşı",
    "miyim", "mıyım", "muyum", "müyüm", "var", "yok",
})

_VOCATIVE_LEAD_RE = re.compile(
    r"^(?:(?:evet|hayır|tamam|peki|hadi|hey|ey|merhaba|selam|alo|pardon|lütfen|"
    r"bak|dinle|gel|git|dur|konuş|söyle|bırak|sus|affedersin|afedersin|of|ah|oh|"
    r"ya|e|ee|ama|fakat|neyse|şimdi|sonra|tabii|sağ\s+ol|teşekkürler|hoş\s+geldin|"
    r"iyi\s+akşamlar|iyi\s+günler|günaydın|hoşça\s+kal|güle\s+güle|o\s+zaman)\s*,?\s*)+$",
)

_VOCATIVE_ADDR_CUES = frozenset({
    "sen", "seni", "sana", "senin", "sende", "senden", "senle",
    "siz", "sizi", "size", "sizin", "sizde", "sizden", "sizle",
    "ben", "beni", "bana", "benim", "biz", "bizi", "bize", "bizim",
    "ne", "nasıl", "neden", "niye", "nerede", "nereye", "kim", "hangi", "kaç",
    "mi", "mı", "mu", "mü", "bakar", "gel", "git", "dur", "bak", "ver", "al",
    "konuş", "söyle", "dinle", "bırak", "sus", "otur", "kalk", "koş", "karışma",
})

_SECOND_PERSON_WORD_RE = re.compile(
    r"^(?:sen|seni|sana|senin|sende|senden|senle|siz|sizi|size|sizin|sizde|sizden|sizle)$"
    r"|(?:s[ıiuü]n|s[ıiuü]n[ıiuü]z|m[ıiuü]s[ıiuü]n|m[ıiuü]s[ıiuü]n[ıiuü]z"
    r"|yordun|yordunuz|eceksin|acaksın|d[ıiuü]n|t[ıiuü]n)$"
)

_THIRD_PERSON_VERB_RE = re.compile(
    r"(?:yor|yordu|yormuş|yorlar|dı|di|du|dü|tı|ti|tu|tü|mış|miş|muş|müş"
    r"|acak|ecek|acaktır|ecektir|dır|dir|dur|dür|tır|tir|tur|tür"
    r"|dılar|diler|dular|düler|tılar|tiler|tular|tüler"
    r"|mışlar|mişler|muşlar|müşler|ecekler|acaklar"
    r"|mezdi|mazdı|bilir|bilmez|eder|etmez|gelir|gelmez|gider|gitmez"
    r"|söyler|söylemez|ister|istemez|sever|sevmez|yoktur|vardır|değil|değildi|yok|var)$"
)

_AD_INTRO_RE = re.compile(r"(?:^|[,;.!?…]\s*)(?:benim\s+)?(?:adım|ismim)\s+$")
_BEN_INTRO_RE = re.compile(
    r"(?:^|[,;.!?…]\s*)(?:(?:merhaba|selam|iyi\s+(?:günler|akşamlar|sabahlar)|günaydın)\s*,?\s*)?ben\s+$"
)

_WORD_RE = re.compile(rf"[{TR_LETTERS}]+")

# Varsayılan zaman pencereleri ve ağırlıklar
NEXT_TURN_WINDOW = 4.0
PREV_TURN_WINDOW = 3.0
TURN_OVERLAP_SLACK = 1.0
SCENE_COOCCUR_WINDOW = 10.0

_BASE_NEG_WEIGHT = {
    "ozel_ad": 1.0,
    "unvan_rol": 1.0,
    "lakap": 0.8,
    "akrabalik": 0.6,
}
_BASE_NEXT_WEIGHT = {
    "ozel_ad": 1.2,
    "unvan_rol": 1.2,
    "lakap": 1.0,
    "akrabalik": 0.9,
}
_BASE_PREV_WEIGHT = {
    "ozel_ad": 1.0,
    "unvan_rol": 1.0,
    "lakap": 0.8,
    "akrabalik": 0.7,
}
_SELF_INTRO_WEIGHT = 3.0
_TWO_PERSON_ELIM_WEIGHT = 1.0


def tr_lower(s: str) -> str:
    """Türkçe küçük harfe çevirme (I->ı, İ->i)."""
    s = s.replace("I\u0307", "i")
    s = unicodedata.normalize("NFC", s)
    return s.replace("I", "ı").replace("İ", "i").lower()


def _is_tr_upper(ch: str) -> bool:
    return bool(ch) and ch.isupper()


def load_cast(path: Path | str) -> dict[str, Any]:
    """Kadro JSON dosyasını UTF-8 olarak yükler."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def find_cast_path(clip: str, cast_root: Path | str = DEFAULT_CAST_DIR) -> Path | None:
    """Klip adına göre ilgili yapımın cast.json yolunu bulur (klipler.dev/test, sonra önek)."""
    root = Path(cast_root)
    if not root.exists():
        return None
    cast_files = sorted(root.glob("*/cast.json"))
    clip_norm = tr_lower(clip)
    prefix_norm = tr_lower(clip.split("_", 1)[0])
    prefix_match: Path | None = None
    for path in cast_files:
        data = load_cast(path)
        klipler = data.get("klipler") or {}
        all_clips: list[str] = []
        if isinstance(klipler, dict):
            for vals in klipler.values():
                if isinstance(vals, list):
                    all_clips.extend(str(v) for v in vals)
        if any(tr_lower(c) == clip_norm for c in all_clips):
            return path
        if prefix_match is None and tr_lower(str(data.get("yapim") or path.parent.name)) == prefix_norm:
            prefix_match = path
    return prefix_match


def find_cast_for_clip(clip: str, cast_root: Path | str = DEFAULT_CAST_DIR) -> dict[str, Any] | None:
    """Klip adına göre ilgili yapımın cast.json içeriğini döndürür."""
    path = find_cast_path(clip, cast_root)
    return load_cast(path) if path is not None else None


def classify_term(term: str, char_name: str) -> str:
    """Bir hitap ifadesini jenerik / unvan_rol / akrabalik / lakap / ozel_ad olarak sınıflandırır."""
    norm = tr_lower(term).strip()
    name_norm = tr_lower(char_name).strip()
    tokens = norm.split()

    if norm in GENERIC_TERMS:
        return "jenerik"
    if len(tokens) == 1:
        if norm in PURE_ROLE_TERMS:
            return "unvan_rol"
        if norm in KINSHIP_TERMS:
            return "akrabalik"
        if norm == name_norm:
            return "ozel_ad"
        return "lakap"
    # Çok sözcüklü ifade: unvan/rol kelimesi veya tamlayan+akrabalık (ör. "muhtarın oğlu") içeriyorsa unvan_rol
    if any(t in ROLE_WORDS for t in tokens) or any(t.endswith(("ın", "in", "un", "ün")) for t in tokens[:-1]):
        return "unvan_rol"
    if norm == name_norm:
        return "ozel_ad"
    return "lakap"


def _expand_variants(term: str, hitap_turu: str) -> list[str]:
    norm = tr_lower(term).strip()
    if hitap_turu in ("jenerik", "ozel_ad"):
        return [norm]
    if " " in norm:
        return [norm]
    variants = VARIANT_MAP.get(norm)
    if variants:
        return list(variants)
    return [norm]


def _compile_entry_pattern(norm: str, hitap_turu: str) -> re.Pattern[str]:
    words = norm.split()
    escaped_phrase = r"\s+".join(re.escape(w) for w in words)
    if hitap_turu == "ozel_ad" and len(words) == 1 and len(norm) >= 4:
        # Kesme+ek veya büyük harfli kesmesiz hâl eki kabul edilir; Python regex'te büyük/küçük kontrolü match sonrası yapılır.
        raw_pat = rf"{_NOT_TR_LEFT}(?P<base>{escaped_phrase})(?:{_APOS_SUFFIX_RE}|{_NO_APOS_CASE_RE})?{_NOT_TR_RIGHT}"
    elif hitap_turu in ("ozel_ad", "lakap", "unvan_rol"):
        raw_pat = rf"{_NOT_TR_LEFT}(?P<base>{escaped_phrase})(?:{_APOS_SUFFIX_RE})?{_NOT_TR_RIGHT}"
    else:
        raw_pat = rf"{_NOT_TR_LEFT}(?P<base>{escaped_phrase})(?:{_APOS_SUFFIX_RE})?{_NOT_TR_RIGHT}"
    return re.compile(raw_pat, re.IGNORECASE)


def build_lexicon(cast: dict[str, Any]) -> list[dict[str, Any]]:
    """Kadro sözlüğünden tekil/çoklu adaylı, ek duyarlı Türkçe hitap sözlüğü üretir."""
    by_norm: dict[str, dict[str, Any]] = {}

    def _add(surface: str, hitap_turu: str, char_name: str, canonical: str) -> None:
        norm = tr_lower(surface).strip()
        if not norm:
            return
        entry = by_norm.get(norm)
        if entry is None:
            entry = {
                "hitap": canonical,
                "norm": norm,
                "hitap_turu": hitap_turu,
                "karakterler": [char_name],
                "pattern": _compile_entry_pattern(norm, hitap_turu),
            }
            by_norm[norm] = entry
            return
        if char_name not in entry["karakterler"]:
            entry["karakterler"].append(char_name)
        if _TYPE_PRIORITY[hitap_turu] > _TYPE_PRIORITY[entry["hitap_turu"]]:
            entry["hitap_turu"] = hitap_turu
            entry["hitap"] = canonical
            entry["pattern"] = _compile_entry_pattern(norm, hitap_turu)

    for char in cast.get("karakterler", []):
        char_name = str(char["ad"]).strip()
        terms: list[str] = [char_name]
        for h in char.get("hitaplar") or []:
            hs = str(h).strip()
            if hs and tr_lower(hs) not in {tr_lower(t) for t in terms}:
                terms.append(hs)
        for term in terms:
            hitap_turu = classify_term(term, char_name)
            for variant in _expand_variants(term, hitap_turu):
                # Örn. "baba" genişlemesinden çıkan "babam" yine akrabalik olarak kalır
                _add(variant, hitap_turu, char_name, term if variant == tr_lower(term) else variant)

    # En uzun ifade önce (deterministik sıra)
    entries = list(by_norm.values())
    entries.sort(key=lambda e: (-len(e["norm"]), -_TYPE_PRIORITY[e["hitap_turu"]], e["norm"]))
    return entries


def _is_valid_surface_match(raw_text: str, base_text: str, entry: dict[str, Any], apos_suf: str | None, no_apos_suf: str | None) -> bool:
    norm = entry["norm"]
    hitap_turu = entry["hitap_turu"]
    # Gerçek Türkçe küçük harfe çevrilmiş gövde kontrolü (Unicode İ/I sorunlarına karşı)
    if tr_lower(base_text) != norm:
        return False
    if no_apos_suf is not None:
        # Kesmesiz ek yalnızca büyük harfle başlayan tekil özel adlarda (ör. Haluku, Meltemi, Aslanı).
        if hitap_turu != "ozel_ad" or " " in norm or len(norm) < 4:
            return False
        if not _is_tr_upper(raw_text[:1]):
            return False
        # İkinci harfin büyük olduğu bağırış yazımlarını hariç tutmaya gerek yok; ek küçük olmalı.
        return True
    if hitap_turu == "ozel_ad" and " " not in norm and apos_suf is None:
        if norm in HOMOGRAPH_PROPER_NAMES or len(norm) <= 3:
            if not _is_tr_upper(base_text[:1]):
                return False
    return True


def _clause_bounds(text: str, start: int, end: int) -> tuple[str, str]:
    left_sep = max((text.rfind(p, 0, start) for p in ".!?…\n"), default=-1)
    right_candidates = [i for i in (text.find(p, end) for p in ".!?…\n") if i != -1]
    right_sep = min(right_candidates) if right_candidates else len(text)
    return text[left_sep + 1:start], text[end:right_sep]


def _clause_has_third_person_predicate(right_clause: str) -> bool:
    words = [tr_lower(w) for w in _WORD_RE.findall(right_clause)]
    if not words:
        return False
    if any(_SECOND_PERSON_WORD_RE.search(w) for w in words):
        return False
    if words[0] in ("ben", "beni", "bana", "benim", "biz", "bizi", "bize", "bizim",
                    "ne", "nasıl", "neden", "niye", "nerede", "nereye", "kim", "hangi", "kaç"):
        return False
    return any(_THIRD_PERSON_VERB_RE.search(w) for w in words)


def _is_standalone_repeated(text: str, norm: str) -> bool:
    cleaned = re.sub(r"[.,!?;:…\"'()\[\]-]+", " ", text)
    words = [tr_lower(w) for w in cleaned.split() if w]
    norm_words = norm.split()
    if not words or len(words) % len(norm_words) != 0:
        return False
    k = len(norm_words)
    return all(words[i:i + k] == norm_words for i in range(0, len(words), k))


def classify_usage(
    text: str,
    start: int,
    end: int,
    entry: dict[str, Any],
    apos_suf: str | None = None,
    no_apos_suf: str | None = None,
) -> tuple[str, float, str]:
    """Hitabın söylem yönünü sınıflandırır: (kullanim, guven, gerekce)."""
    norm = entry["norm"]
    hitap_turu = entry["hitap_turu"]
    if hitap_turu == "jenerik":
        return "seslenme", 0.0, "jenerik_atlandi"

    left_full = text[:start]
    right_full = text[end:]
    left_norm = tr_lower(left_full)
    left_clause, right_clause = _clause_bounds(text, start, end)
    left_clause_norm = tr_lower(left_clause).strip()
    right_stripped = right_full.lstrip()
    right_clause_stripped = right_clause.lstrip()
    right_words = [tr_lower(w) for w in _WORD_RE.findall(right_clause)]
    left_words = [tr_lower(w) for w in _WORD_RE.findall(left_clause)]
    prev_word = left_words[-1] if left_words else ""
    next_word = right_words[0] if right_words else ""

    # 1. Kendini tanıtma kontrolü (ek kontrolünden önce "Ben Meltem'im" yakalansın)
    has_non_copula_suffix = False
    if no_apos_suf is not None:
        has_non_copula_suffix = True
    elif apos_suf is not None:
        has_non_copula_suffix = not bool(_COPULA_1SG_RE.match(tr_lower(apos_suf)))

    if not has_non_copula_suffix:
        is_ad_intro = bool(_AD_INTRO_RE.search(left_norm)) and hitap_turu in ("ozel_ad", "lakap")
        is_ben_intro = bool(_BEN_INTRO_RE.search(left_norm)) and hitap_turu == "ozel_ad"
        if is_ad_intro or is_ben_intro:
            blocked = next_word in _SELF_INTRO_BLOCK_NEXT
            good_right = (
                not right_stripped
                or right_stripped[0] in ".,!?;:…"
                or (apos_suf is not None and _COPULA_1SG_RE.match(tr_lower(apos_suf)))
                or next_word in ("de", "da", "konuşuyorum", "arıyorum", "geldim", "buradayım")
            )
            if not blocked and good_right:
                return "kendini_tanitma", 0.95, "kendini_tanitma_kalibi"

    # 2. Hâl / iyelik eki kontrolü -> 3. şahıs
    if apos_suf is not None or no_apos_suf is not None:
        return "ucuncu_sahis", 0.95, "hal_veya_iyelik_eki"
    if norm in POSSESSIVE_2_3_FORMS or (" " in norm and any(w.endswith(("ın", "in", "un", "ün")) for w in norm.split()[:-1])):
        return "ucuncu_sahis", 0.95, "iyelik_2_3_sahis"
    if norm in NON_VOCATIVE_1SG_FORMS:
        return "ucuncu_sahis", 0.90, "iyelik_1_sahis_ucuncu_kisi"

    # 3. Bağlamsal 3. şahıs belirleyicileri
    if prev_word in _THIRD_PERSON_DETERMINERS:
        return "ucuncu_sahis", 0.85, "ucuncu_sahis_belirleyici"

    # Sağda virgül yoksa doğrudan 3. şahıs fiili/edatı gelmesi (ör. "Osman da bilemezdi", "Osman senin arkadaşın")
    has_comma_after = right_stripped.startswith(",")
    if not has_comma_after and next_word in _THIRD_PERSON_NEXT_WORDS:
        # İstisna: cümle başında "Kızım senin..." / "Oğlum senin..." gibi açık seslenmeler
        if not (not left_words and norm in ("kızım", "oğlum", "evladım", "kardeşim", "hocam", "öğretmenim", "örtmenim", "muhtarım", "komiserim") and next_word in ("senin", "benim")):
            return "ucuncu_sahis", 0.85, "sag_baglam_ucuncu_sahis"

    # Cümle başında virgülsüz özne + 3. şahıs fiil (ör. "Ablam bir şey söylüyordu.", "Kızım okula gitti.")
    if not left_words and not has_comma_after and _clause_has_third_person_predicate(right_clause):
        if norm in AMBIGUOUS_1SG_FORMS or hitap_turu in ("ozel_ad", "lakap"):
            return "ucuncu_sahis", 0.80, "ozne_ucuncu_sahis_fiil"

    # 4. Pozitif seslenme (vocative) kalıpları
    if _is_standalone_repeated(text, norm):
        return "seslenme", 0.95, "tek_basina_seslenme"

    if not right_clause_stripped or re.match(r"^[.,!?;:…\"')\]\s]*$", right_clause):
        return "seslenme", 0.90, "cumle_sonu_yalin"

    lead_ok = not left_clause_norm or bool(_VOCATIVE_LEAD_RE.match(left_clause_norm))
    if lead_ok and (
        right_stripped[0] in ",!?"
        or next_word in _VOCATIVE_ADDR_CUES
        or any(_SECOND_PERSON_WORD_RE.search(w) for w in right_words)
    ):
        return "seslenme", 0.90 if right_stripped[0] in ",!?" else 0.85, "cumle_basi_seslenme"

    if left_full.rstrip().endswith(",") and right_stripped[:1] in (",", "!", "?", "."):
        return "seslenme", 0.90, "virgul_arasi_seslenme"

    # 5. Muhafazakâr geri dönüş
    return "ucuncu_sahis", 0.50, "belirsiz_muhafazakar"


def extract_mentions(text: str, lexicon: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Metinde çakışmasız, en uzun ifade öncelikli hitap eşleşmelerini çıkarır."""
    candidates: list[tuple[int, int, int, dict[str, Any], str, str | None, str | None]] = []
    for entry in lexicon:
        for m in entry["pattern"].finditer(text):
            raw = m.group(0)
            base = m.group("base")
            apos_suf = m.groupdict().get("apos_suf")
            no_apos_suf = m.groupdict().get("no_apos_suf")
            if not _is_valid_surface_match(raw, base, entry, apos_suf, no_apos_suf):
                continue
            start, end = m.span()
            candidates.append((end - start, start, _TYPE_PRIORITY[entry["hitap_turu"]], entry, raw, apos_suf, no_apos_suf))

    # En uzun eşleşme önce; eşitlikte daha erken konum ve daha özgül tür
    candidates.sort(key=lambda c: (-c[0], c[1], -c[2]))
    selected: list[tuple[int, int, dict[str, Any], str, str | None, str | None]] = []
    occupied: list[tuple[int, int]] = []
    for span_len, start, _prio, entry, raw, apos_suf, no_apos_suf in candidates:
        end = start + span_len
        if any(not (end <= s or start >= e) for s, e in occupied):
            continue
        occupied.append((start, end))
        selected.append((start, end, entry, raw, apos_suf, no_apos_suf))

    selected.sort(key=lambda c: c[0])
    out: list[dict[str, Any]] = []
    for start, end, entry, raw, apos_suf, no_apos_suf in selected:
        kullanim, guven, gerekce = classify_usage(text, start, end, entry, apos_suf, no_apos_suf)
        kanit = entry["hitap_turu"] != "jenerik" and len(entry["karakterler"]) == 1
        out.append({
            "hitap": raw,
            "norm": entry["norm"],
            "hitap_turu": entry["hitap_turu"],
            "karakterler": list(entry["karakterler"]),
            "span": [start, end],
            "kullanim": kullanim,
            "kanit": kanit,
            "guven": round(guven, 3),
            "gerekce": gerekce,
        })
    return out


def _turn_neighbor(
    segments: list[dict[str, Any]],
    idx: int,
    speaker: str,
    direction: int,
) -> tuple[str, float, int] | None:
    """Farklı konuşmacılı en yakın önceki (-1) veya sonraki (+1) segmenti zaman penceresi içinde döndürür."""
    cur = segments[idx]
    j = idx + direction
    while 0 <= j < len(segments):
        other = segments[j]
        other_sp = other.get("speaker")
        if other_sp is None or other_sp == speaker:
            j += direction
            continue
        if direction > 0:
            gap = float(other["start"]) - float(cur["end"])
            if -TURN_OVERLAP_SLACK <= gap <= NEXT_TURN_WINDOW:
                return other_sp, round(gap, 3), j
            return None
        gap = float(cur["start"]) - float(other["end"])
        if -TURN_OVERLAP_SLACK <= gap <= PREV_TURN_WINDOW:
            return other_sp, round(gap, 3), j
        return None
    return None


def _speakers_cooccur(segments: list[dict[str, Any]], sp_a: str, sp_b: str, window: float = SCENE_COOCCUR_WINDOW) -> bool:
    times_a = [(float(s["start"]), float(s["end"])) for s in segments if s.get("speaker") == sp_a]
    times_b = [(float(s["start"]), float(s["end"])) for s in segments if s.get("speaker") == sp_b]
    for a0, a1 in times_a:
        for b0, b1 in times_b:
            if a1 >= b0 - window and b1 >= a0 - window:
                return True
    return False


def infer_speakers(
    segments: list[dict[str, Any]],
    mentions: list[dict[str, Any]],
    cast: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Konuşma sırası, kendini tanıtma ve negatif kanıttan muhafazakâr speaker_map üretir."""
    all_speakers = sorted({s["speaker"] for s in segments if s.get("speaker") is not None})
    char_names = [str(c["ad"]).strip() for c in cast.get("karakterler", [])]
    two_person_cast = len(char_names) == 2

    # Segment-karakter düzeyinde tekilleştirme: "Baba baba baba!" tek tur kanıtıdır.
    pos_events: dict[tuple[str, str, int], dict[str, Any]] = {}
    neg_events: dict[tuple[str, str, int], dict[str, Any]] = {}

    def _record_pos(sp: str, char: str, seg_idx: int, weight: float, tur: str, detay: dict[str, Any]) -> None:
        key = (sp, char, seg_idx)
        prev = pos_events.get(key)
        if prev is None or weight > prev["agirlik"]:
            pos_events[key] = {"agirlik": round(weight, 3), "tur": tur, "segment_idx": seg_idx, **detay}

    def _record_neg(sp: str, char: str, seg_idx: int, weight: float, detay: dict[str, Any]) -> None:
        key = (sp, char, seg_idx)
        prev = neg_events.get(key)
        if prev is None or weight > prev["agirlik"]:
            neg_events[key] = {"agirlik": round(weight, 3), "segment_idx": seg_idx, **detay}

    for m in mentions:
        if not m.get("kanit") or len(m.get("karakterler", [])) != 1:
            continue
        seg_idx = int(m["segment_idx"])
        speaker = m.get("speaker")
        if speaker is None:
            continue
        char = m["karakterler"][0]
        hitap_turu = m["hitap_turu"]
        if hitap_turu == "jenerik":
            continue
        kullanim = m["kullanim"]
        conf = float(m["guven"])

        if kullanim == "kendini_tanitma":
            _record_pos(speaker, char, seg_idx, _SELF_INTRO_WEIGHT * conf, "kendini_tanitma", {"hitap": m["hitap"]})
            continue

        if kullanim != "seslenme":
            continue

        # Konuşmacı seslendiği kişi olamaz (negatif kanıt)
        _record_neg(
            speaker,
            char,
            seg_idx,
            _BASE_NEG_WEIGHT[hitap_turu] * conf,
            {"hitap": m["hitap"], "hitap_turu": hitap_turu},
        )

        # Sonraki ve önceki farklı konuşmacıya pozitif sıra kanıtı
        nxt = _turn_neighbor(segments, seg_idx, speaker, +1)
        if nxt is not None:
            nxt_sp, gap, nxt_idx = nxt
            _record_pos(
                nxt_sp,
                char,
                seg_idx,
                _BASE_NEXT_WEIGHT[hitap_turu] * conf,
                "sonraki_konusmaci",
                {"hitap": m["hitap"], "hitap_turu": hitap_turu, "kaynak_speaker": speaker, "hedef_segment_idx": nxt_idx, "bosluk_sn": gap},
            )

        prv = _turn_neighbor(segments, seg_idx, speaker, -1)
        if prv is not None:
            prv_sp, gap, prv_idx = prv
            _record_pos(
                prv_sp,
                char,
                seg_idx,
                _BASE_PREV_WEIGHT[hitap_turu] * conf,
                "onceki_konusmaci",
                {"hitap": m["hitap"], "hitap_turu": hitap_turu, "kaynak_speaker": speaker, "hedef_segment_idx": prv_idx, "bosluk_sn": gap},
            )

        # Yalnızca tam 2 kişilik kadroda kalan karakter için orta güvenli eleme kanıtı
        if two_person_cast and char in char_names:
            other_char = next(c for c in char_names if c != char)
            _record_pos(
                speaker,
                other_char,
                seg_idx,
                _TWO_PERSON_ELIM_WEIGHT * conf,
                "iki_kisilik_eleme",
                {"hitap": m["hitap"], "elenen": char},
            )

    pos_by_sp: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    neg_by_sp: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for (sp, char, _seg), ev in pos_events.items():
        pos_by_sp[sp][char].append(ev)
    for (sp, char, _seg), ev in neg_events.items():
        neg_by_sp[sp][char].append(ev)

    speaker_map: dict[str, dict[str, Any]] = {}
    for sp in all_speakers:
        pos_map = pos_by_sp.get(sp, {})
        neg_map = neg_by_sp.get(sp, {})
        pos_scores = {c: round(sum(e["agirlik"] for e in evs), 3) for c, evs in pos_map.items()}
        neg_scores = {c: round(sum(e["agirlik"] for e in evs), 3) for c, evs in neg_map.items()}
        ranked = sorted(pos_scores.items(), key=lambda kv: (-kv[1], kv[0]))

        pozitif_kanit = [e for evs in pos_map.values() for e in sorted(evs, key=lambda x: x["segment_idx"])]
        negatif_kanit = [{"karakter": c, **e} for c, evs in sorted(neg_map.items()) for e in sorted(evs, key=lambda x: x["segment_idx"])]
        adaylar = [
            {
                "karakter": c,
                "skor": sc,
                "tur_sayisi": len(pos_map[c]),
                "negatif_skor": neg_scores.get(c, 0.0),
                "negatif_tur": len(neg_map.get(c, [])),
            }
            for c, sc in ranked
        ]
        uyarilar: list[str] = []

        if not ranked:
            speaker_map[sp] = {
                "ad": None,
                "durum": "belirsiz",
                "guven": 0.0,
                "degil": sorted(neg_scores.keys()),
                "adaylar": [],
                "pozitif_kanit": [],
                "negatif_kanit": negatif_kanit,
                "uyarilar": uyarilar,
            }
            continue

        top_char, top_score = ranked[0]
        top_evs = pos_map[top_char]
        top_neg = neg_scores.get(top_char, 0.0)
        second_score = ranked[1][1] if len(ranked) >= 2 else 0.0

        # Çelişki kontrolü 1: Birden çok karakter yakın skorlu pozitif kanıt alıyor
        multi_conflict = len(ranked) >= 2 and (
            second_score >= 0.45 * top_score
            or (second_score >= 0.50 and (top_score - second_score) < 0.75)
        )
        # Çelişki kontrolü 2: En güçlü aday aynı zamanda bu konuşmacının seslendiği kişi (diarizasyon birleşmiş)
        self_conflict = top_neg > 0.0 and (
            top_neg >= 0.40 * top_score
            or (len(top_evs) <= 2 and top_neg >= 0.50)
        )

        if multi_conflict or self_conflict:
            if multi_conflict:
                uyarilar.append("birden_fazla_aday_celiskisi")
            if self_conflict:
                uyarilar.append("kendi_seslenmesiyle_celiski")
            speaker_map[sp] = {
                "ad": None,
                "durum": "celiskili",
                "guven": 0.0,
                "degil": sorted(neg_scores.keys()),
                "adaylar": adaylar,
                "pozitif_kanit": pozitif_kanit,
                "negatif_kanit": negatif_kanit,
                "uyarilar": uyarilar,
            }
            continue

        if top_score < 0.55:
            speaker_map[sp] = {
                "ad": None,
                "durum": "belirsiz",
                "guven": 0.0,
                "degil": sorted(neg_scores.keys()),
                "adaylar": adaylar,
                "pozitif_kanit": pozitif_kanit,
                "negatif_kanit": negatif_kanit,
                "uyarilar": ["yetersiz_skor"],
            }
            continue

        if top_neg > 0.0:
            uyarilar.append("zayif_negatif_kanit_mevcut")
        if second_score > 0.0:
            uyarilar.append("zayif_ikincil_aday_mevcut")

        ev_types = {e["tur"] for e in top_evs}
        has_proper_or_role = any(e.get("hitap_turu") in ("ozel_ad", "unvan_rol") for e in top_evs)
        if "kendini_tanitma" in ev_types:
            conf = 0.92
            yontem = "kendini_tanitma"
        elif ev_types == {"iki_kisilik_eleme"}:
            conf = 0.70
            yontem = "iki_kisilik_eleme"
        else:
            net_score = max(0.0, top_score - 0.5 * second_score - 0.5 * top_neg)
            base_conf = 0.50 + 0.10 * min(3, len(top_evs)) + (0.08 if has_proper_or_role else 0.0)
            if net_score < top_score:
                base_conf -= 0.25 * ((top_score - net_score) / max(top_score, 1e-6))
            conf = max(0.50, min(0.90, base_conf))
            yontem = "konusma_sirasi"

        speaker_map[sp] = {
            "ad": top_char,
            "durum": "atandi",
            "guven": round(conf, 3),
            "yontem": yontem,
            "degil": sorted(neg_scores.keys()),
            "adaylar": adaylar,
            "pozitif_kanit": pozitif_kanit,
            "negatif_kanit": negatif_kanit,
            "uyarilar": uyarilar,
        }

    # Çapraz konuşmacı kontrolü: aynı sahnede geçen iki farklı SPEAKER aynı karakteri aldıysa ikisini de çelişkili işaretle.
    by_assigned: dict[str, list[str]] = defaultdict(list)
    for sp, info in speaker_map.items():
        if info["ad"] is not None:
            by_assigned[info["ad"]].append(sp)
    for char, sps in by_assigned.items():
        if len(sps) < 2:
            continue
        for i in range(len(sps)):
            for j in range(i + 1, len(sps)):
                sp_a, sp_b = sps[i], sps[j]
                if _speakers_cooccur(segments, sp_a, sp_b):
                    for sp in (sp_a, sp_b):
                        speaker_map[sp]["ad"] = None
                        speaker_map[sp]["durum"] = "celiskili"
                        speaker_map[sp]["guven"] = 0.0
                        speaker_map[sp]["uyarilar"].append(f"ayni_sahnede_ayni_karakter:{char}")
                else:
                    for sp in (sp_a, sp_b):
                        tag = f"farkli_sahnede_ayni_karakter:{char}"
                        if tag not in speaker_map[sp]["uyarilar"]:
                            speaker_map[sp]["uyarilar"].append(tag)

    return speaker_map


def analyze_clip(
    clip: str,
    transcript: dict[str, Any],
    cast: dict[str, Any],
    cast_path: Path | str | None = None,
    gaps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Bir klibin transkripti ve kadrosu üzerinde tam M1 diyalogdan adlandırma çalıştırır."""
    segments = transcript.get("segments", [])
    lexicon = build_lexicon(cast)
    mentions: list[dict[str, Any]] = []
    counts = {"seslenme": 0, "ucuncu_sahis": 0, "kendini_tanitma": 0, "jenerik_atlanan": 0}

    for idx, seg in enumerate(segments):
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        for m in extract_mentions(text, lexicon):
            item = {
                "segment_idx": idx,
                "start": round(float(seg["start"]), 3),
                "end": round(float(seg["end"]), 3),
                "speaker": seg.get("speaker"),
                **m,
                "metin": text,
            }
            mentions.append(item)
            if item["hitap_turu"] == "jenerik":
                counts["jenerik_atlanan"] += 1
            else:
                counts[item["kullanim"]] += 1

    speaker_map = infer_speakers(segments, mentions, cast)
    result: dict[str, Any] = {
        "klip": clip,
        "yapim": cast.get("yapim"),
        "cast_yolu": str(cast_path).replace("\\", "/") if cast_path is not None else None,
        "karakterler": [str(c["ad"]) for c in cast.get("karakterler", [])],
        "toplam_segment": len(segments),
        "mention_dagilimi": counts,
        "mentions": mentions,
        "speaker_map": speaker_map,
    }
    if gaps is not None:
        result["gap_hints"] = build_gap_hints(result, gaps)
    return result


def dialogue_hints(result: dict[str, Any], t0: float, t1: float) -> dict[str, Any]:
    """[t0, t1] zaman penceresi için konuşmacı adları ve yönlü hitap ipuçlarını üretir."""
    speaker_map = result.get("speaker_map", {})
    mentions = [
        m for m in result.get("mentions", [])
        if m.get("hitap_turu") != "jenerik" and float(m["end"]) > t0 and float(m["start"]) < t1
    ]
    mentions.sort(key=lambda m: (float(m["start"]), m["span"][0]))

    active_speakers: dict[str, dict[str, Any]] = {}
    for m in mentions:
        sp = m.get("speaker")
        if sp and sp in speaker_map and sp not in active_speakers:
            info = speaker_map[sp]
            active_speakers[sp] = {"ad": info.get("ad"), "durum": info.get("durum"), "guven": info.get("guven", 0.0)}

    lines: list[str] = []
    for m in mentions:
        sp = m.get("speaker") or "?"
        sp_info = speaker_map.get(sp, {})
        sp_label = f"{sp} ({sp_info['ad']})" if sp_info.get("ad") else sp
        cands = "/".join(m.get("karakterler", []))
        if m["kullanim"] == "kendini_tanitma":
            lines.append(f'{m["start"]:.1f} sn: {sp_label} kendisini {cands} olarak tanıtıyor ("{m["hitap"]}")')
        elif m["kullanim"] == "seslenme":
            lines.append(f'{m["start"]:.1f} sn: {sp_label}, {cands} karakterine sesleniyor ("{m["hitap"]}")')
        else:
            lines.append(f'{m["start"]:.1f} sn: {sp_label}, {cands} karakterinden söz ediyor ("{m["hitap"]}")')

    return {
        "t0": round(float(t0), 3),
        "t1": round(float(t1), 3),
        "konusmacilar": active_speakers,
        "ipuculari": [
            {
                "start": m["start"],
                "end": m["end"],
                "speaker": m["speaker"],
                "speaker_ad": speaker_map.get(m.get("speaker") or "", {}).get("ad"),
                "hitap": m["hitap"],
                "hitap_turu": m["hitap_turu"],
                "kullanim": m["kullanim"],
                "karakterler": m["karakterler"],
                "guven": m["guven"],
            }
            for m in mentions
        ],
        "ozet_satirlari": lines,
        "metin": "\n".join(lines),
    }


def build_gap_hints(
    result: dict[str, Any],
    gaps: list[dict[str, Any]],
    before: float = 20.0,
    after: float = 10.0,
) -> list[dict[str, Any]]:
    """Boşluk listesi için two_stage.py uyumlu zaman pencereli diyalog ipuçları üretir."""
    out: list[dict[str, Any]] = []
    for g in gaps:
        t0 = max(0.0, float(g["start"]) - before)
        t1 = float(g["end"]) + after
        hint = dialogue_hints(result, t0, t1)
        out.append({
            "id": g.get("id"),
            "start": g["start"],
            "end": g["end"],
            "duration": g.get("duration"),
            "pencere": [hint["t0"], hint["t1"]],
            "konusmacilar": hint["konusmacilar"],
            "ipuculari": hint["ipuculari"],
            "ozet_satirlari": hint["ozet_satirlari"],
            "metin": hint["metin"],
        })
    return out

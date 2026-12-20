"""M1 diyalogdan adlandırma (tvacc.naming ve scripts/name_dialogue.py) birim testleri."""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from name_dialogue import main as cli_main  # noqa: E402
from tvacc.naming import (  # noqa: E402
    analyze_clip,
    build_gap_hints,
    build_lexicon,
    dialogue_hints,
    extract_mentions,
    find_cast_for_clip,
    infer_speakers,
    tr_lower,
)


def _sample_cast() -> dict:
    return {
        "yapim": "ornek",
        "klipler": {"dev": ["ornek_1"], "test": ["ornek_test"]},
        "karakterler": [
            {"ad": "Haluk", "hitaplar": ["Haluk", "Haluk Bey", "baba", "babam"]},
            {"ad": "Meltem", "hitaplar": ["Meltem", "Meltem Hanım", "anne"]},
            {"ad": "Duygu", "hitaplar": ["Duygu", "kızım", "ablam"]},
            {"ad": "Emre", "hitaplar": ["Emre", "Havuç", "kardeşin", "oğlum"]},
            {"ad": "Gül", "hitaplar": ["Gül", "Gül abla"]},
            {"ad": "Sivas", "hitaplar": ["Sivas", "Bozu", "köpek", "it"]},
            {"ad": "Aslan", "hitaplar": ["Aslan", "oğlum", "lan"]},
            {"ad": "Anne", "hitaplar": ["anne", "ana"]},
            {"ad": "Osman", "hitaplar": ["Osman", "prens", "muhtarın oğlu"]},
            {"ad": "Öğretmen", "hitaplar": ["öğretmen", "öğretmenim", "örtmenim", "hocam"]},
        ],
    }


def _two_person_cast() -> dict:
    return {
        "yapim": "ikili",
        "klipler": {"dev": ["ikili_1"], "test": []},
        "karakterler": [
            {"ad": "Baba", "hitaplar": ["baba"]},
            {"ad": "Oğlu", "hitaplar": ["oğlum"]},
        ],
    }


def test_tr_lower_handles_turkish_i():
    assert tr_lower("IŞIK İSTANBUL") == "ışık istanbul"
    assert tr_lower("I\u0307STANBUL") == "istanbul"
    assert tr_lower("GÜL ABLA") == "gül abla"


def test_lexicon_types_and_multi_candidate():
    lex = build_lexicon(_sample_cast())
    by_norm = {e["norm"]: e for e in lex}
    assert by_norm["lan"]["hitap_turu"] == "jenerik"
    assert by_norm["köpek"]["hitap_turu"] == "jenerik"
    assert by_norm["it"]["hitap_turu"] == "jenerik"
    assert by_norm["gül abla"]["hitap_turu"] == "unvan_rol"
    assert by_norm["meltem hanım"]["hitap_turu"] == "unvan_rol"
    assert by_norm["öğretmenim"]["hitap_turu"] == "unvan_rol"
    assert by_norm["örtmenim"]["hitap_turu"] == "unvan_rol"
    assert by_norm["baba"]["hitap_turu"] == "akrabalik"
    assert by_norm["havuç"]["hitap_turu"] == "lakap"
    assert by_norm["haluk"]["hitap_turu"] == "ozel_ad"
    # Aynı hitap birden fazla karaktere işaret ediyorsa tüm adaylar korunur
    assert by_norm["oğlum"]["karakterler"] == ["Emre", "Aslan"]
    assert by_norm["anne"]["karakterler"] == ["Meltem", "Anne"]


def test_longest_match_no_double_count():
    lex = build_lexicon(_sample_cast())
    ms = extract_mentions("Ben zaten bitmişim Gül abla.", lex)
    assert len(ms) == 1
    assert ms[0]["hitap"] == "Gül abla"
    assert ms[0]["hitap_turu"] == "unvan_rol"
    assert ms[0]["kullanim"] == "seslenme"
    assert ms[0]["karakterler"] == ["Gül"]

    ms2 = extract_mentions("Yani Meltem Hanım'ın saçını fark etmediniz ya Haluk Bey.", lex)
    assert [(m["hitap"], m["kullanim"]) for m in ms2] == [
        ("Meltem Hanım'ın", "ucuncu_sahis"),
        ("Haluk Bey", "seslenme"),
    ]


def test_substring_and_verb_homograph_guards():
    lex = build_lexicon(_sample_cast())
    # "ana" kelimesi "bana", "sana", "yana", "anahtar" içinde eşleşmemeli
    assert extract_mentions("Bana mı bakıyorsun? Sana anahtar verdim, yana geç.", lex) == []
    # "gül" fiil ve küçük harf cins isimde eşleşmemeli
    assert extract_mentions("Gülüyor musun? Gülmekten öldüm, gülümse biraz. Kırmızı gül.", lex) == []
    # Büyük harfli yalın ve kesmeli özel ad eşleşmeli
    ms = extract_mentions("İyi akşamlar Gül. Gül'e sordum.", lex)
    assert [(m["hitap"], m["kullanim"]) for m in ms] == [
        ("Gül", "seslenme"),
        ("Gül'e", "ucuncu_sahis"),
    ]


def test_turkish_case_suffixes_with_and_without_apostrophe():
    lex = build_lexicon(_sample_cast())
    ms = extract_mentions("Haluk'a söyle, Aslan'ı gördüm, Osman'ın evi.", lex)
    assert [(m["hitap"], m["kullanim"]) for m in ms] == [
        ("Haluk'a", "ucuncu_sahis"),
        ("Aslan'ı", "ucuncu_sahis"),
        ("Osman'ın", "ucuncu_sahis"),
    ]
    ms_no_apos = extract_mentions("Haluku çağırdım, Meltemi aradım.", lex)
    assert [(m["hitap"], m["kullanim"]) for m in ms_no_apos] == [
        ("Haluku", "ucuncu_sahis"),
        ("Meltemi", "ucuncu_sahis"),
    ]


def test_kinship_variants_and_possessive_direction():
    lex = build_lexicon(_sample_cast())
    assert [(m["norm"], m["kullanim"]) for m in extract_mentions("Babacığım gel!", lex)] == [("babacığım", "seslenme")]
    assert [(m["norm"], m["kullanim"]) for m in extract_mentions("Annecim, bakar mısın?", lex)] == [("annecim", "seslenme")]
    assert [(m["norm"], m["kullanim"]) for m in extract_mentions("Babam izin vermiyor.", lex)] == [("babam", "ucuncu_sahis")]
    assert [(m["norm"], m["kullanim"]) for m in extract_mentions("Kardeşin doğru mu söylüyor kızım?", lex)] == [
        ("kardeşin", "ucuncu_sahis"),
        ("kızım", "seslenme"),
    ]
    assert [(m["norm"], m["kullanim"]) for m in extract_mentions("Ablam bir şey söylüyordu.", lex)] == [("ablam", "ucuncu_sahis")]
    assert [(m["norm"], m["kullanim"]) for m in extract_mentions("Benim kızım elin adamının evine mi gidecek?", lex)] == [
        ("kızım", "ucuncu_sahis")
    ]
    assert [(m["norm"], m["kullanim"]) for m in extract_mentions("Muhtarın oğlu geldi.", lex)] == [
        ("muhtarın oğlu", "ucuncu_sahis")
    ]


def test_self_introduction_vs_role_wish():
    lex = build_lexicon(_sample_cast())
    assert [(m["karakterler"], m["kullanim"]) for m in extract_mentions("Ben Aslan.", lex)] == [(["Aslan"], "kendini_tanitma")]
    assert [(m["karakterler"], m["kullanim"]) for m in extract_mentions("Adım Meltem.", lex)] == [(["Meltem"], "kendini_tanitma")]
    assert [(m["karakterler"], m["kullanim"]) for m in extract_mentions("Benim adım Havuç.", lex)] == [(["Emre"], "kendini_tanitma")]
    assert [(m["karakterler"], m["kullanim"]) for m in extract_mentions("Ben Meltem'im.", lex)] == [(["Meltem"], "kendini_tanitma")]
    # "Ben prens olmak istiyorum." kendini tanıtma DEĞİL!
    ms = extract_mentions("Ben prens olmak istiyorum.", lex)
    assert ms == [] or all(m["kullanim"] == "ucuncu_sahis" for m in ms)
    # "Ben Aslan'ı gördüm." kendini tanıtma DEĞİL!
    ms2 = extract_mentions("Ben Aslan'ı gördüm.", lex)
    assert [(m["karakterler"], m["kullanim"]) for m in ms2] == [(["Aslan"], "ucuncu_sahis")]


def test_vocative_and_third_person_in_same_sentence():
    cast = {
        "yapim": "t",
        "karakterler": [
            {"ad": "Aslan", "hitaplar": ["Aslan", "oğlum"]},
            {"ad": "Osman", "hitaplar": ["Osman"]},
        ],
    }
    lex = build_lexicon(cast)
    ms = extract_mentions("Oğlum Osman senin arkadaşın ya.", lex)
    assert [(m["hitap"], m["kullanim"]) for m in ms] == [
        ("Oğlum", "seslenme"),
        ("Osman", "ucuncu_sahis"),
    ]
    assert extract_mentions("Onu Osman da bilemezdi.", lex)[0]["kullanim"] == "ucuncu_sahis"


def test_generic_and_ambiguous_never_become_speaker_evidence():
    cast = _sample_cast()
    segs = [
        {"start": 0.0, "end": 1.0, "speaker": "SPEAKER_00", "text": "Ne oldu lan?"},
        {"start": 1.5, "end": 2.5, "speaker": "SPEAKER_01", "text": "Köpek kaçtı."},
        {"start": 3.0, "end": 4.0, "speaker": "SPEAKER_00", "text": "Oğlum gel."},
        {"start": 4.2, "end": 5.0, "speaker": "SPEAKER_01", "text": "Geldim."},
    ]
    res = analyze_clip("ornek_1", {"segments": segs}, cast)
    # lan/köpek jenerik; oğlum iki karaktere (Emre, Aslan) işaret ediyor -> hiçbiri kanıt değil!
    assert all(info["ad"] is None for info in res["speaker_map"].values())
    assert res["mention_dagilimi"]["jenerik_atlanan"] == 2


def test_self_intro_and_turn_taking_assign_speakers():
    cast = {
        "yapim": "dizi",
        "karakterler": [
            {"ad": "Haluk", "hitaplar": ["Haluk", "Haluk Bey"]},
            {"ad": "Gül", "hitaplar": ["Gül", "Gül abla"]},
            {"ad": "Emre", "hitaplar": ["Emre"]},
        ],
    }
    segs = [
        {"start": 1.0, "end": 2.0, "speaker": "SPEAKER_02", "text": "Ben Gül."},
        {"start": 3.0, "end": 4.5, "speaker": "SPEAKER_02", "text": "Çay ister misiniz Haluk Bey?"},
        {"start": 5.0, "end": 6.0, "speaker": "SPEAKER_00", "text": "İsterim."},
    ]
    res = analyze_clip("dizi_1", {"segments": segs}, cast)
    assert res["speaker_map"]["SPEAKER_02"]["ad"] == "Gül"
    assert res["speaker_map"]["SPEAKER_02"]["yontem"] == "kendini_tanitma"
    assert res["speaker_map"]["SPEAKER_00"]["ad"] == "Haluk"
    assert res["speaker_map"]["SPEAKER_00"]["durum"] == "atandi"


def test_conflicting_merged_speaker_returns_null():
    cast = {
        "yapim": "dizi",
        "karakterler": [
            {"ad": "Haluk", "hitaplar": ["Haluk", "Haluk Bey"]},
            {"ad": "Gül", "hitaplar": ["Gül", "Gül abla"]},
            {"ad": "Emre", "hitaplar": ["Emre"]},
        ],
    }
    segs = [
        {"start": 1.0, "end": 2.0, "speaker": "SPEAKER_00", "text": "İyi akşamlar Gül."},
        {"start": 2.2, "end": 3.5, "speaker": "SPEAKER_02", "text": "Ben zaten bitmişim Gül abla."},
    ]
    res = analyze_clip("dizi_1", {"segments": segs}, cast)
    # SPEAKER_02 hem Gül olarak seslenildi hem de başkasına Gül abla diye seslendi -> çelişkili!
    assert res["speaker_map"]["SPEAKER_02"]["ad"] is None
    assert res["speaker_map"]["SPEAKER_02"]["durum"] == "celiskili"


def test_two_person_cast_elimination_only_for_two_chars():
    segs = [
        {"start": 21.3, "end": 25.4, "speaker": "SPEAKER_01", "text": "Baba!"},
        {"start": 88.9, "end": 90.1, "speaker": "SPEAKER_00", "text": "Eee?"},
    ]
    res2 = analyze_clip("ikili_1", {"segments": segs}, _two_person_cast())
    assert res2["speaker_map"]["SPEAKER_01"]["ad"] == "Oğlu"
    assert res2["speaker_map"]["SPEAKER_01"]["yontem"] == "iki_kisilik_eleme"
    # 63 sn sonraki SPEAKER_00'a zorla ad atanmaz
    assert res2["speaker_map"]["SPEAKER_00"]["ad"] is None

    # 3+ karakterli kadroda eleme yapılmaz
    cast3 = _two_person_cast()
    cast3["karakterler"].append({"ad": "Anne", "hitaplar": ["anne"]})
    res3 = analyze_clip("uclu_1", {"segments": segs}, cast3)
    assert res3["speaker_map"]["SPEAKER_01"]["ad"] is None
    assert "Baba" in res3["speaker_map"]["SPEAKER_01"]["degil"]


def test_dialogue_hints_and_build_gap_hints():
    cast = {
        "yapim": "dizi",
        "karakterler": [
            {"ad": "Haluk", "hitaplar": ["Haluk", "Haluk Bey"]},
            {"ad": "Gül", "hitaplar": ["Gül", "Gül abla"]},
            {"ad": "Emre", "hitaplar": ["Emre"]},
        ],
    }
    segs = [
        {"start": 10.0, "end": 11.0, "speaker": "SPEAKER_00", "text": "İyi akşamlar Gül."},
        {"start": 11.2, "end": 12.0, "speaker": "SPEAKER_01", "text": "İyi akşamlar."},
        {"start": 40.0, "end": 41.0, "speaker": "SPEAKER_00", "text": "Emre'ye söyledim."},
    ]
    res = analyze_clip("dizi_1", {"segments": segs}, cast)
    h = dialogue_hints(res, 0.0, 20.0)
    assert "Gül" in h["metin"] and "sesleniyor" in h["metin"]
    assert "Emre" not in h["metin"]
    gh = build_gap_hints(res, [{"id": 0, "start": 12.0, "end": 15.0, "duration": 3.0}], before=5.0, after=5.0)
    assert len(gh) == 1 and gh[0]["id"] == 0 and gh[0]["pencere"] == [7.0, 20.0]


def test_cli_blocks_test_split_without_flag(tmp_path: Path):
    splits = tmp_path / "splits.json"
    splits.write_text(json.dumps({"dev": ["dev_1"], "test": ["test_1"]}), encoding="utf-8")
    assert cli_main(["--split", "test", "--splits-file", str(splits)]) == 2
    assert cli_main(["--clip", "test_1", "--splits-file", str(splits)]) == 2


def test_dev_clips_smoke():
    splits = json.loads(Path("data/annotations/splits.json").read_text(encoding="utf-8"))
    for clip in splits["dev"]:
        cast = find_cast_for_clip(clip)
        assert cast is not None, f"Kadro bulunamadı: {clip}"
        tr = json.loads(Path(f"data/interim/{clip}.json").read_text(encoding="utf-8"))
        res = analyze_clip(clip, tr, cast)
        assert res["klip"] == clip
        assert res["toplam_segment"] == len(tr["segments"])
        # Her mention geçerli tür ve kullanım değerine sahip
        for m in res["mentions"]:
            assert m["hitap_turu"] in {"jenerik", "unvan_rol", "akrabalik", "lakap", "ozel_ad"}
            assert m["kullanim"] in {"seslenme", "kendini_tanitma", "ucuncu_sahis"}
            if m["hitap_turu"] == "jenerik" or len(m["karakterler"]) > 1:
                assert m["kanit"] is False
    # yerdekiler: 2 kişilik kadroda SPEAKER_01 "Baba!" dediğinden Oğlu adayı olmalı
    yc = find_cast_for_clip("yerdekiler_huqBz7K8REQ_180")
    ytr = json.loads(Path("data/interim/yerdekiler_huqBz7K8REQ_180.json").read_text(encoding="utf-8"))
    yres = analyze_clip("yerdekiler_huqBz7K8REQ_180", ytr, yc)
    assert yres["speaker_map"]["SPEAKER_01"]["ad"] == "Oğlu"
    # cd: birleşmiş diarizasyonlu SPEAKER_01 ve SPEAKER_02 kesinlikle çelişkili/null kalmalı
    cc = find_cast_for_clip("cd_8qpR3Xbqq6A_1416")
    ctr = json.loads(Path("data/interim/cd_8qpR3Xbqq6A_1416.json").read_text(encoding="utf-8"))
    cres = analyze_clip("cd_8qpR3Xbqq6A_1416", ctr, cc)
    assert cres["speaker_map"]["SPEAKER_01"]["ad"] is None
    assert cres["speaker_map"]["SPEAKER_02"]["ad"] is None

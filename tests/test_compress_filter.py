import pytest

from tvacc.compress_data import (
    filter_compress_rows,
    format_turna_input,
    has_format_or_content_defect,
    has_tense_shift,
    split_grouped,
)
from tvacc.gaps import count_syllables


def _row(kaynak: str, cikti: str, klip: str = "dev_clip", **extra) -> dict:
    src_n = count_syllables(kaynak)
    out_n = count_syllables(cikti)
    base = {
        "kaynak": kaynak,
        "kaynak_hece": src_n,
        "hedef_hece": out_n,
        "klip": klip,
        "cikti": cikti,
        "cikti_hece": out_n,
        "etiket_hece": out_n,
        "tuttu": True,
        "gecerli": True,
        "deneme": 1,
    }
    base.update(extra)
    return base


ALLOWED = {"dev_clip", "res_clip"}
TEST = {"test_clip"}


def test_under_compressed_filtered():
    rows = [
        _row("Genç adam çuvalı bırakıp ilerliyor.", "Adam çuvalı bırakıp ilerliyor."),  # 13->12 (diff=1, 0.92)
        _row("Polis, bıçağa uzanan adamı kollarından kilitliyor.", "Polis, bıçağa uzanan adamı kollarından tutuyor."),  # 19->18 (diff=1, 0.95)
        _row("Küçük çocuk beton duvarın ardından bakıyor.", "Çocuk duvardan bakıyor."),  # 15->8 (ok)
    ]
    kept, info = filter_compress_rows(rows, allowed_clips=ALLOWED, test_clips=TEST)
    assert len(kept) == 1
    assert kept[0]["cikti"] == "Çocuk duvardan bakıyor."
    assert info["sayac"]["az_kisalmis"] == 2


def test_tense_shift_yor_to_aorist_and_no_false_positives():
    assert has_tense_shift("Siyah ceketli bıçak çekiyor.", "Siyah ceketli bıçak çeker.")
    assert has_tense_shift("Bıyıklı adam çocuğa bakıyor.", "Adam çocuğa bakar.")
    assert has_tense_shift("Adam koşuyor.", "Adam koştu.")
    assert has_tense_shift("Adam koşuyor.", "Adam koşmuş.")
    # İç cümlede aynı kök kip kayması (-yor -> -ar/-ir)
    assert has_tense_shift("Çocuk duvardan bakıyor; adam tel çitin ardında.", "Çocuk duvardan bakar.")
    assert has_tense_shift("El çekiliyor, lavabo aynı.", "El çekilir, lavabo aynı.")
    # Yanlış pozitif olmamalı: kaynakta zaten geçen kelime veya varoluş/isim cümlesi
    assert not has_tense_shift("Tezgâhta simitler duruyor.", "Tezgâhta simitler var.")
    assert not has_tense_shift(
        "Adam konteyner ardından bakar. Eğilip çöp topluyor. Çöpü beyaz torbaya koyuyor.",
        "Adam konteyner ardından bakar.",
    )
    assert not has_tense_shift("Çocuk duvara bakıyor.", "Çocuk duvarda.")
    assert not has_tense_shift("Adam ağır çuvalı taşıyor.", "Çuval ağır.")
    assert not has_tense_shift("Küçük çocuk duvardan bakıyor.", "Çocuk duvardan bakıyor.")

    rows = [
        _row("Bıyıklı adam binanın kapısını açıyor.", "Adam kapıyı açar."),
        _row("Bıyıklı adam binanın kapısını açıyor.", "Adam kapıyı açıyor."),
    ]
    kept, info = filter_compress_rows(rows, allowed_clips=ALLOWED, test_clips=TEST)
    assert len(kept) == 1
    assert kept[0]["cikti"] == "Adam kapıyı açıyor."
    assert info["sayac"]["kip_kaymasi"] == 1


def test_format_and_hallucination_defects():
    assert has_format_or_content_defect("Adam yürüyor.", "Adam yürüyor") == "kesik_son"
    assert has_format_or_content_defect("Adam yürüyor.", "(Adam yürüyor.") == "dengesiz_ayrac"
    assert has_format_or_content_defect(
        "Okulun girişindeki tabelada: Afyonkarahisar Merkez Me... İmam Hatip O.",
        "Tabelada: Afyon İmam Hatip O.",
    ) == "bozuk_noktalama"
    assert has_format_or_content_defect("Adam hızlıca yürüyor.", "Yürüyor.") == "cok_kisa"
    assert has_format_or_content_defect("Adam sokakta yürüyor.", "Kedi evde uyuyor.") == "halusinasyon"
    assert has_format_or_content_defect("Adam ellerini yıkamaya devam ediyor.", "Adam el yıkıyor.") is None
    assert has_format_or_content_defect("Adam sokakta yürüyor.", "Adam yürüyor.") is None


def test_deduplication_prefers_kept_verb_and_tuttu():
    src = "Mavi ceketli küçük çocuk büyük kapının önünde bekliyor."
    c_no_kv = _row(src, "Çocuk büyük kapıda.", tuttu=True, deneme=1)          # 7 hece, kept_verb=False
    c_kv_false_t = _row(src, "Küçük çocuk bekliyor.", tuttu=False, deneme=2) # 7 hece, kept_verb=True, tuttu=False
    c_kv_true_t = _row(src, "Mavi çocuk bekliyor.", tuttu=True, deneme=3)    # 7 hece, kept_verb=True, tuttu=True
    assert c_no_kv["etiket_hece"] == c_kv_false_t["etiket_hece"] == c_kv_true_t["etiket_hece"] == 7

    kept, info = filter_compress_rows([c_no_kv, c_kv_false_t, c_kv_true_t], allowed_clips=ALLOWED, test_clips=TEST)
    assert len(kept) == 1
    assert kept[0]["cikti"] == "Mavi çocuk bekliyor."
    assert info["sayac"]["tekillestirme"] == 2

    # kept_verb > tuttu önceliği
    kept2, _ = filter_compress_rows([c_no_kv, c_kv_false_t], allowed_clips=ALLOWED, test_clips=TEST)
    assert len(kept2) == 1
    assert kept2[0]["cikti"] == "Küçük çocuk bekliyor."


def test_split_grouped_no_source_overlap():
    rows = [
        {"kaynak": f"Soru cümlesi numara {i} buradadır.", "etiket_hece": h}
        for i in range(20)
        for h in (7, 9)
    ]
    train, val = split_grouped(rows, val_ratio=0.20, seed=42)
    train_s = {r["kaynak"] for r in train}
    val_s = {r["kaynak"] for r in val}
    assert train and val
    assert train_s.isdisjoint(val_s)
    assert len(train) + len(val) == len(rows)
    assert len(val_s) == 4
    # Deterministik olmalı
    train2, val2 = split_grouped(rows, val_ratio=0.20, seed=42)
    assert train == train2 and val == val2


def test_rejects_test_and_unknown_clips():
    row_test = _row("Küçük çocuk beton duvarın ardından bakıyor.", "Çocuk duvardan bakıyor.", klip="test_clip")
    with pytest.raises(ValueError, match="Test klibi"):
        filter_compress_rows([row_test], allowed_clips=ALLOWED, test_clips=TEST)

    row_unknown = _row("Küçük çocuk beton duvarın ardından bakıyor.", "Çocuk duvardan bakıyor.", klip="bilinmeyen")
    with pytest.raises(ValueError, match="İzin verilmeyen"):
        filter_compress_rows([row_unknown], allowed_clips=ALLOWED, test_clips=TEST)


def test_format_turna_input():
    assert format_turna_input("  Adam koşuyor. ", 8) == "kisalt <hece:8>: Adam koşuyor."

from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import gold_workbook  # noqa: E402
from tvacc import gold_io  # noqa: E402
from tvacc.audio_events import MAX_GAP_S, MIN_EVENT_S, WHITELIST  # noqa: E402
from tvacc.gaps import capacity  # noqa: E402
from tvacc.gold_io import (  # noqa: E402
    EMPTY_MARK,
    HALLUCINATION_NOTE,
    PREFILL_FILL_COLOR,
    SHEET_AD,
    SHEET_GUIDE,
    SHEET_SOUNDS,
    SHEET_TRANSCRIPT,
    SOUND_BLANK_ROWS,
    excel_syllable_formula,
    export_workbook,
    format_film_time,
    import_workbook,
    load_cast_names,
    load_s3_references,
    parse_clip,
    parse_film_time,
    read_workbook,
    validate_gold,
    youtube_url,
)


def _sample_fixture(tmp_path: Path):
    """Test için izole interim, cast ve splits dizinleri oluşturur."""
    clip = "deneme_abc123XYZ_900"
    interim = tmp_path / "interim"
    cast_root = tmp_path / "cast"
    splits_path = tmp_path / "splits.json"
    interim.mkdir()
    (cast_root / "deneme").mkdir(parents=True)

    segments = [
        {"start": 10.038, "end": 12.418, "text": " Ne oldu lan?", "speaker": "SPEAKER_00"},
        {"start": 14.0, "end": 15.5, "text": "Altyazı M.K.", "speaker": "SPEAKER_01"},
        {"start": 18.0, "end": 20.0, "text": "İyiyim.", "speaker": "SPEAKER_01"},
    ]
    gaps = [
        {"id": 0, "start": 0.0, "end": 5.0, "duration": 5.0, "scene_cuts": []},
        {"id": 1, "start": 5.0, "end": 8.0, "duration": 3.0, "scene_cuts": []},
    ]
    (interim / f"{clip}.json").write_text(
        json.dumps({"segments": segments}, ensure_ascii=False), encoding="utf-8"
    )
    (interim / f"{clip}.gaps.json").write_text(
        json.dumps(gaps, ensure_ascii=False), encoding="utf-8"
    )
    (cast_root / "deneme" / "cast.json").write_text(
        json.dumps(
            {
                "yapim": "deneme",
                "karakterler": [
                    {"ad": "Aslan", "oyuncu": "Oyuncu 1", "hitaplar": ["Aslan"], "gorunum": "Çocuk"},
                    {"ad": "Şahin", "oyuncu": "Oyuncu 2", "hitaplar": ["abi"], "gorunum": "Genç"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    splits_path.write_text(json.dumps({"dev": [clip], "test": []}), encoding="utf-8")
    return clip, interim, cast_root, splits_path, segments, gaps


def _valid_data(segments, gaps):
    """validate_gold için hatasız/uyarısız temel veri sözlüğü."""
    return {
        "klip": "deneme_abc123XYZ_900",
        "show": "deneme",
        "video_id": "abc123XYZ",
        "offset": 900,
        "kadro_disi_notlari": {"KadroDisi_1": "kırmızı montlu köylü"},
        "konusmacilar": [
            {
                "row": 2,
                "segment_id": 0,
                "start": 10.0,
                "end": 12.4,
                "gold_text": "Ne oldu lan?",
                "halusinasyon": "hayir",
                "konusmaci": "Aslan",
                "muhatap": "Şahin",
                "gorunuyor": "evet",
                "not": None,
            },
            {
                "row": 3,
                "segment_id": 1,
                "start": 14.0,
                "end": 15.5,
                "gold_text": "Altyazı M.K.",
                "halusinasyon": "evet",
                "konusmaci": "",
                "muhatap": "",
                "gorunuyor": "",
                "not": None,
            },
            {
                "row": 4,
                "segment_id": 2,
                "start": 18.0,
                "end": 20.0,
                "gold_text": "İyiyim.",
                "halusinasyon": "hayir",
                "konusmaci": "KadroDisi_1",
                "muhatap": "",
                "gorunuyor": "kismi",
                "not": None,
            },
        ],
        "bosluklar": [
            {
                "row": 2,
                "gap_id": 0,
                "start": 0.0,
                "end": 5.0,
                "max_syl": capacity(5.0, "eleven", fast=True),
                "text": "Aslan avluda yürüyor.",
                "gorunen_karakterler": ["Aslan", "Şahin"],
                "odak_karakterler": ["Aslan"],
                "not": None,
            },
            {
                "row": 3,
                "gap_id": 1,
                "start": 5.0,
                "end": 8.0,
                "max_syl": capacity(3.0, "eleven", fast=True),
                "text": EMPTY_MARK,
                "gorunen_karakterler": [],
                "odak_karakterler": [],
                "not": None,
            },
        ],
        "ses_olaylari": [
            {
                "row": 5,
                "start": 1.0,
                "end": 1.5,
                "label": "kapı",
                "konusma_ile_cakisiyor": "hayir",
                "onem": "yuksek",
                "not": None,
            },
            {
                "row": 6,
                "start": 10.5,
                "end": 11.5,
                "label": "diger:köpek hırıltısı",
                "konusma_ile_cakisiyor": "evet",
                "onem": "orta",
                "not": "konuşma altında",
            },
        ],
    }


# ---------------------------------------------------------------------------
# Saf yardımcılar (openpyxl gerektirmez)
# ---------------------------------------------------------------------------


def test_parse_clip_and_youtube_url():
    assert parse_clip("sivas_bzOjtoGhtqM_900") == ("sivas", "bzOjtoGhtqM", 900)
    assert parse_clip("teamul_3HFwnZfNlSs_300") == ("teamul", "3HFwnZfNlSs", 300)
    assert youtube_url("bzOjtoGhtqM", 900.0) == "https://www.youtube.com/watch?v=bzOjtoGhtqM&t=897s"
    assert youtube_url("abc", 1.2) == "https://www.youtube.com/watch?v=abc&t=0s"
    with pytest.raises(ValueError):
        parse_clip("hatali_klip")
    with pytest.raises(ValueError):
        parse_clip("sivas_bzOjtoGhtqM_-5")


def test_format_and_parse_film_time():
    assert format_film_time(0) == "00:00.0"
    assert format_film_time(59.96) == "01:00.0"
    assert format_film_time(905.4) == "15:05.4"
    assert format_film_time(3599.96) == "01:00:00.0"
    assert format_film_time(3661.2) == "01:01:01.2"
    with pytest.raises(ValueError):
        format_film_time(-0.1)

    assert parse_film_time("15:05") == pytest.approx(905.0)
    assert parse_film_time("15:05.4") == pytest.approx(905.4)
    assert parse_film_time("15:05,4") == pytest.approx(905.4)
    assert parse_film_time("01:01:01") == pytest.approx(3661.0)
    assert parse_film_time("01:01:01.2") == pytest.approx(3661.2)
    assert parse_film_time(datetime.time(0, 15, 5, 400000)) == pytest.approx(905.4)
    assert parse_film_time(datetime.datetime(2026, 1, 1, 1, 2, 3)) == pytest.approx(3723.0)
    assert parse_film_time(format_film_time(3723.8)) == pytest.approx(3723.8)

    for bad in (45.0, 45, True, "", "   ", "15:75", "abc"):
        with pytest.raises(ValueError):
            parse_film_time(bad)


def test_load_cast_names_real_repo():
    names = load_cast_names("sivas", ROOT / "data/cast")
    assert "Aslan" in names and "Şahin" in names and "Sivas" in names


def test_excel_syllable_formula_contains_all_turkish_vowels():
    formula = excel_syllable_formula("H2")
    assert formula.startswith("=IF(")
    assert f'"{EMPTY_MARK}"' in formula
    for v in "aeıioöuüâîûAEIİOÖUÜÂÎÛ":
        assert f'"{v}"' in formula


def test_s3_missing_files_return_empty_dict(tmp_path: Path):
    assert load_s3_references([tmp_path / "yok1.xlsx", tmp_path / "yok2.xlsx"]) == {}


# ---------------------------------------------------------------------------
# 6 doğrulama kuralı (openpyxl gerektirmez)
# ---------------------------------------------------------------------------


def test_validate_clean_baseline(tmp_path: Path):
    _, _, _, _, segments, gaps = _sample_fixture(tmp_path)
    report = validate_gold(_valid_data(segments, gaps), ["Aslan", "Şahin"], segments, gaps, 25.0)
    assert report.ok, [e.format() for e in report.errors]
    assert report.warnings == [], [w.format() for w in report.warnings]


def test_rule1_syllable_limit_and_empty_ad(tmp_path: Path):
    _, _, _, _, segments, gaps = _sample_fixture(tmp_path)
    data = _valid_data(segments, gaps)
    # gap 0 duration=5.0 -> capacity(5.0, "eleven", fast=True) = 26 hece
    assert capacity(5.0, "eleven", fast=True) == 26
    data["bosluklar"][0]["text"] = "Aslan uzun uzun avlunun taş duvarları boyunca koşarak ilerliyor ve bağırıyor."
    data["bosluklar"][1]["text"] = ""

    strict = validate_gold(data, ["Aslan", "Şahin"], segments, gaps, 25.0, allow_partial=False)
    assert any("Hece sınırı aşıldı" in e.message for e in strict.errors)
    assert any("boş bırakılmış" in e.message for e in strict.errors)

    partial = validate_gold(data, ["Aslan", "Şahin"], segments, gaps, 25.0, allow_partial=True)
    assert any("Hece sınırı aşıldı" in e.message for e in partial.errors)
    assert any("boş bırakılmış" in w.message for w in partial.warnings)


def test_rule2_canonical_names_subset_duplicates_and_hallucination(tmp_path: Path):
    _, _, _, _, segments, gaps = _sample_fixture(tmp_path)
    data = _valid_data(segments, gaps)
    data["konusmacilar"][0]["konusmaci"] = "aslan"  # yanlış büyük/küçük
    data["konusmacilar"][1]["konusmaci"] = "KadroDisi_0"  # geçersiz numara (halüsinasyonda bile hata)
    data["bosluklar"][0]["gorunen_karakterler"] = ["Aslan", "Aslan", "DisSes"]  # mükerrer
    data["bosluklar"][0]["odak_karakterler"] = ["Şahin"]  # gorunen'de yok

    report = validate_gold(data, ["Aslan", "Şahin"], segments, gaps, 25.0)
    msgs = [e.message for e in report.errors]
    assert any("aslan" in m for m in msgs)
    assert any("KadroDisi_0" in m for m in msgs)
    assert any("Odak karakter" in m for m in msgs)
    assert any("Mükerrer" in w.message for w in report.warnings)


def test_rule3_sound_timing_duration_and_merge_warning(tmp_path: Path):
    _, _, _, _, segments, gaps = _sample_fixture(tmp_path)
    data = _valid_data(segments, gaps)
    # 0.5 sn sınırı float hassasiyetiyle geçerli olmalı (901.3 - 900.8)
    s_edge = parse_film_time("15:00.8") - 900
    e_edge = parse_film_time("15:01.3") - 900
    data["ses_olaylari"] = [
        {"row": 5, "start": s_edge, "end": e_edge, "label": "kapı",
         "konusma_ile_cakisiyor": "hayir", "onem": "yuksek", "not": None},
        {"row": 6, "start": e_edge + MAX_GAP_S, "end": e_edge + MAX_GAP_S + 0.6, "label": "kapı",
         "konusma_ile_cakisiyor": "hayir", "onem": "orta", "not": None},
        {"row": 7, "start": 3.0, "end": 3.0 + MIN_EVENT_S - 0.1, "label": "zil",
         "konusma_ile_cakisiyor": "hayir", "onem": "orta", "not": None},
        {"row": 8, "start": 6.0, "end": 5.5, "label": "zil",
         "konusma_ile_cakisiyor": "hayir", "onem": "orta", "not": None},
        {"row": 9, "start": 24.5, "end": 27.0, "label": "rüzgâr",
         "konusma_ile_cakisiyor": "hayir", "onem": "dusuk", "not": None},
    ]
    report = validate_gold(data, ["Aslan", "Şahin"], segments, gaps, 25.0)
    err_msgs = [e.message for e in report.errors]
    assert any("en az 0.5 sn" in m for m in err_msgs)
    assert any("Başlangıç < Bitiş" in m for m in err_msgs)
    assert any("Klip aralığı dışında" in m for m in err_msgs)
    assert any("birleştirilmesi önerilir" in w.message for w in report.warnings)


def test_rule4_empty_marker_must_be_exact(tmp_path: Path):
    _, _, _, _, segments, gaps = _sample_fixture(tmp_path)
    data = _valid_data(segments, gaps)
    data["bosluklar"][1]["text"] = "(bos)"
    report = validate_gold(data, ["Aslan", "Şahin"], segments, gaps, 25.0)
    assert any("(boş)" in e.message for e in report.errors)


def test_rule5_sound_labels_importance_and_speech_overlap(tmp_path: Path):
    _, _, _, _, segments, gaps = _sample_fixture(tmp_path)
    data = _valid_data(segments, gaps)
    data["ses_olaylari"] = [
        # Halüsinasyon segmentiyle (14.0-15.5) çakışma uyarı üretmemeli
        {"row": 5, "start": 14.2, "end": 15.0, "label": "müzik",
         "konusma_ile_cakisiyor": "hayir", "onem": "orta", "not": None},
        # Gerçek konuşmayla (18.0-20.0) çakışma ama hayir -> warning
        {"row": 6, "start": 18.5, "end": 19.5, "label": "gülme",
         "konusma_ile_cakisiyor": "hayir", "onem": "orta", "not": None},
        # Geçersiz etiket ve önem
        {"row": 7, "start": 2.0, "end": 3.0, "label": "diger: Büyük",
         "konusma_ile_cakisiyor": "hayir", "onem": "kritik", "not": None},
        {"row": 8, "start": 4.0, "end": 5.0, "label": "diger:Buyuk",
         "konusma_ile_cakisiyor": "evet", "onem": "dusuk", "not": None},
        {"row": 9, "start": 6.0, "end": 7.0, "label": "bilinmeyen_ses",
         "konusma_ile_cakisiyor": "evet", "onem": "dusuk", "not": None},
    ]
    report = validate_gold(data, ["Aslan", "Şahin"], segments, gaps, 25.0)
    assert len([e for e in report.errors if e.field == "Etiket"]) == 3
    assert any(e.field == "Önem" for e in report.errors)
    ovl_warns = [w for w in report.warnings if w.field == "Konuşma ile çakışıyor"]
    assert len(ovl_warns) == 1 and ovl_warns[0].row == 6


def test_rule6_notes_for_belirsiz_and_kadro_disi(tmp_path: Path):
    _, _, _, _, segments, gaps = _sample_fixture(tmp_path)
    data = _valid_data(segments, gaps)
    data["kadro_disi_notlari"] = {}
    data["konusmacilar"][0]["konusmaci"] = "Belirsiz"
    data["konusmacilar"][0]["not"] = None
    data["bosluklar"][0]["gorunen_karakterler"].append("KadroDisi_2")
    data["bosluklar"][0]["not"] = None

    report = validate_gold(data, ["Aslan", "Şahin"], segments, gaps, 25.0)
    assert report.ok
    warn_msgs = [w.message for w in report.warnings]
    assert any("Belirsiz" in m for m in warn_msgs)
    assert any("KadroDisi_1" in m for m in warn_msgs)
    assert any("KadroDisi_2" in m for m in warn_msgs)


# ---------------------------------------------------------------------------
# Excel export -> fill -> validate -> import (openpyxl gerektirir)
# ---------------------------------------------------------------------------


def test_real_s3_references_count():
    pytest.importorskip("openpyxl")
    refs = load_s3_references()
    if all(p.exists() for p in gold_io.DEFAULT_S3_REF_PATHS):
        assert len(refs) == 19


def test_export_structure_prefill_and_overwrite_guard(tmp_path: Path):
    openpyxl = pytest.importorskip("openpyxl")
    clip, interim, cast_root, splits_path, _, _ = _sample_fixture(tmp_path)

    # Sentetik S3 referans dosyası oluştur
    s3_path = tmp_path / "s3_ref.xlsx"
    s3_wb = openpyxl.Workbook()
    ws_s3 = s3_wb.active
    ws_s3.title = "Referans"
    ws_s3.append(["Klip", "Boşluk", "Referans betimleme", "Not"])
    ws_s3.append([clip, 0, "Çocuk avluda yürüyor.", "eski not"])
    s3_wb.save(s3_path)

    out_xlsx = tmp_path / f"{clip}.gold.xlsx"
    export_workbook(
        clip,
        out_path=out_xlsx,
        interim_dir=interim,
        cast_root=cast_root,
        splits_path=splits_path,
        s3_ref_paths=[s3_path],
    )
    with pytest.raises(FileExistsError):
        export_workbook(
            clip,
            out_path=out_xlsx,
            interim_dir=interim,
            cast_root=cast_root,
            splits_path=splits_path,
            s3_ref_paths=[s3_path],
            overwrite=False,
        )

    wb = openpyxl.load_workbook(out_xlsx, data_only=False)
    try:
        assert wb.sheetnames == [SHEET_GUIDE, SHEET_TRANSCRIPT, SHEET_AD, SHEET_SOUNDS]
        assert wb.active.title == SHEET_TRANSCRIPT
        for ws in wb.worksheets:
            assert ws.freeze_panes is not None

        ws_t = wb[SHEET_TRANSCRIPT]
        assert ws_t.cell(2, 6).value == ws_t.cell(2, 5).value  # Altın metin = Whisper kopyası
        assert ws_t.cell(2, 7).value == "hayir"

        ws_a = wb[SHEET_AD]
        assert ws_a.cell(2, 8).value == "Çocuk avluda yürüyor."
        assert ws_a.cell(2, 8).fill.fgColor.rgb.endswith(PREFILL_FILL_COLOR)
        assert ws_a.cell(2, 11).value == "eski not"  # yapay uyarı metni yok
        assert ws_a.cell(2, 6).value.startswith("=IF(")
        assert len(ws_a.conditional_formatting) >= 1

        ws_s = wb[SHEET_SOUNDS]
        for r in range(5, 5 + SOUND_BLANK_ROWS):
            assert all(ws_s.cell(r, c).value is None for c in range(1, 7))
        # WHITELIST açılır listesi warning modunda olmalı
        lbl_dvs = [dv for dv in ws_s.data_validations.dataValidation if "C5:C44" in str(dv.sqref)]
        assert len(lbl_dvs) == 1 and lbl_dvs[0].errorStyle == "warning"
        for label in WHITELIST:
            assert label in lbl_dvs[0].formula1
    finally:
        wb.close()


def test_roundtrip_export_fill_validate_import_and_error_blocks_write(tmp_path: Path):
    openpyxl = pytest.importorskip("openpyxl")
    clip, interim, cast_root, splits_path, _, _ = _sample_fixture(tmp_path)
    out_xlsx = tmp_path / "work" / f"{clip}.gold.xlsx"
    json_dir = tmp_path / "annotations"

    export_workbook(
        clip,
        out_path=out_xlsx,
        interim_dir=interim,
        cast_root=cast_root,
        splits_path=splits_path,
        s3_refs={(clip, 0): {"text": "Çocuk yürüyor.", "not": ""}},
    )

    # 1) Hatalı (doldurulmamış) çalışma kitabında import hiçbir JSON yazmamalı
    bad_report, bad_written = import_workbook(
        out_xlsx, out_dir=json_dir, interim_dir=interim, cast_root=cast_root
    )
    assert not bad_report.ok
    assert bad_written == {}
    assert not json_dir.exists()

    # 2) Çalışma kitabını doldur
    wb = openpyxl.load_workbook(out_xlsx)
    ws_g = wb[SHEET_GUIDE]
    for r in range(1, ws_g.max_row + 1):
        if ws_g.cell(r, 1).value == "KadroDisi Notları":
            ws_g.cell(r + 2, 1, "KadroDisi_1")
            ws_g.cell(r + 2, 2, "kırmızı montlu köylü")
            break

    ws_t = wb[SHEET_TRANSCRIPT]
    ws_t.cell(2, 6, "Ne oldu oğlum?")
    ws_t.cell(2, 8, "Aslan")
    ws_t.cell(2, 9, "Şahin")
    ws_t.cell(2, 10, "evet")
    # Segment 1: Whisper halüsinasyonu (konuşmacı/görünüyor boş!)
    ws_t.cell(3, 7, "evet")
    # Segment 2: KadroDisi_1
    ws_t.cell(4, 8, "KadroDisi_1")
    ws_t.cell(4, 10, "kismi")

    ws_a = wb[SHEET_AD]
    ws_a.cell(2, 8, "Aslan avluda yürüyor.")
    ws_a.cell(2, 9, "Aslan, Şahin")
    ws_a.cell(2, 10, "Aslan")
    ws_a.cell(3, 8, EMPTY_MARK)

    ws_s = wb[SHEET_SOUNDS]
    ws_s.cell(5, 1, "15:01.0")
    ws_s.cell(5, 2, "15:01.8")
    ws_s.cell(5, 3, "kapı")
    ws_s.cell(5, 4, "hayir")
    ws_s.cell(5, 5, "yuksek")
    ws_s.cell(6, 1, "15:10.5")
    ws_s.cell(6, 2, "15:11.5")
    ws_s.cell(6, 3, "diger:köpek hırıltısı")
    ws_s.cell(6, 4, "evet")
    ws_s.cell(6, 5, "orta")
    ws_s.cell(6, 6, "diyalog altında")
    wb.save(out_xlsx)

    # 3) Validate + CLI + Import
    rc_val = gold_workbook.main([
        "validate", str(out_xlsx), "--interim-dir", str(interim), "--cast-root", str(cast_root),
    ])
    assert rc_val == 0

    rc_imp = gold_workbook.main([
        "import", str(out_xlsx), "--annotator", "testuser",
        "--out-dir", str(json_dir), "--interim-dir", str(interim), "--cast-root", str(cast_root),
    ])
    assert rc_imp == 0

    tr = json.loads((json_dir / f"{clip}.transcript_gold.json").read_text(encoding="utf-8"))
    ad = json.loads((json_dir / f"{clip}.ref_ad.json").read_text(encoding="utf-8"))
    ch = json.loads((json_dir / f"{clip}.characters.json").read_text(encoding="utf-8"))
    so = json.loads((json_dir / f"{clip}.sounds_gold.json").read_text(encoding="utf-8"))

    assert tr["annotator"] == "testuser"
    assert tr["segments"][0]["gold_text"] == "Ne oldu oğlum?"
    assert tr["segments"][1]["halusinasyon"] is True
    assert tr["segments"][1]["gold_text"] == ""
    assert HALLUCINATION_NOTE in tr["segments"][1]["not"]

    assert ad["gaps"][0]["is_empty"] is False and ad["gaps"][0]["syllables"] > 0
    assert ad["gaps"][1]["is_empty"] is True and ad["gaps"][1]["syllables"] == 0

    # Kılavuz §2.5 şeması
    assert set(ch.keys()) == {"klip", "kilavuz_surumu", "kadro_disi_notlari", "konusmacilar", "bosluklar"}
    assert ch["kadro_disi_notlari"] == {"KadroDisi_1": "kırmızı montlu köylü"}
    assert ch["konusmacilar"][1]["konusmaci"] == "Belirsiz"
    assert ch["konusmacilar"][1]["gorunuyor"] == "hayir"
    assert HALLUCINATION_NOTE in ch["konusmacilar"][1]["not"]
    assert ch["konusmacilar"][2]["konusmaci"] == "KadroDisi_1"
    assert ch["bosluklar"][0]["gorunen_karakterler"] == ["Aslan", "Şahin"]
    assert ch["bosluklar"][0]["odak_karakterler"] == ["Aslan"]
    assert ch["bosluklar"][1]["gorunen_karakterler"] == []

    # Kılavuz §3.5 şeması
    assert isinstance(so, list) and len(so) == 2
    assert so[0] == {
        "klip": clip,
        "start": 1.0,
        "end": 1.8,
        "label": "kapı",
        "konusma_ile_cakisiyor": False,
        "onem": "yuksek",
        "not": None,
    }
    assert so[1]["label"] == "diger:köpek hırıltısı"
    assert so[1]["konusma_ile_cakisiyor"] is True

    # read_workbook doğrudan çağrı smoke testi
    raw = read_workbook(out_xlsx, interim_dir=interim, cast_root=cast_root)
    assert raw["klip"] == clip and len(raw["ses_olaylari"]) == 2

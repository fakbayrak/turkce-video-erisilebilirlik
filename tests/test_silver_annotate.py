from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import fill_silver_gold  # noqa: E402
from tvacc.gaps import capacity, count_syllables  # noqa: E402
from tvacc.gold_io import (  # noqa: E402
    EMPTY_MARK,
    SHEET_AD,
    SHEET_GUIDE,
    SHEET_SOUNDS,
    SHEET_TRANSCRIPT,
    SILVER_FILL_COLOR,
    export_workbook,
    format_film_time,
    import_workbook,
    read_workbook,
    restore_workbook_validations,
)
from tvacc.silver_annotate import (  # noqa: E402
    assign_chunk_index,
    fill_workbook_silver,
    normalize_char_list,
    normalize_character_name,
    plan_chunk_windows,
    repair_overlimit_ad,
    sanitize_sound_events,
)


def _mixed_fixture(tmp_path: Path):
    """sivas_3000 benzeri karma (insan + boş) sentetik klip verileri."""
    clip = "sivas_testXYZ_3000"
    interim = tmp_path / "interim"
    cast_root = tmp_path / "cast"
    splits_path = tmp_path / "splits.json"
    interim.mkdir()
    cast_dir = cast_root / "sivas"
    cast_dir.mkdir(parents=True)

    segments = [
        {"start": 12.0, "end": 13.0, "text": "Ayşe!", "speaker": "SPEAKER_00"},
        {"start": 14.0, "end": 15.0, "text": "Altyazı M.K.", "speaker": "SPEAKER_01"},
        {"start": 20.0, "end": 22.0, "text": "Gel buraya.", "speaker": "SPEAKER_00"},
        {"start": 88.0, "end": 94.0, "text": "Koş çabuk!", "speaker": "SPEAKER_01"},  # mid=91 -> parça 1
    ]
    gaps = [
        {"id": 0, "start": 0.0, "end": 5.0, "duration": 5.0, "scene_cuts": []},
        {"id": 1, "start": 5.0, "end": 8.0, "duration": 3.0, "scene_cuts": []},
        {"id": 2, "start": 25.0, "end": 27.0, "duration": 2.0, "scene_cuts": []},  # max_syl=10
        {"id": 3, "start": 96.0, "end": 100.0, "duration": 4.0, "scene_cuts": []},
    ]
    (interim / f"{clip}.json").write_text(
        json.dumps({"segments": segments}, ensure_ascii=False), encoding="utf-8"
    )
    (interim / f"{clip}.gaps.json").write_text(
        json.dumps(gaps, ensure_ascii=False), encoding="utf-8"
    )
    (cast_dir / "Aslan_1.jpg").write_bytes(b"\xff\xd8\xff\xe0dummy1")
    (cast_dir / "Aslan_2.jpg").write_bytes(b"\xff\xd8\xff\xe0dummy2")
    (cast_dir / "Aslan_3.jpg").write_bytes(b"\xff\xd8\xff\xe0dummy3")  # max 2 alınmalı
    (cast_dir / "cast.json").write_text(
        json.dumps(
            {
                "yapim": "sivas",
                "karakterler": [
                    {
                        "ad": "Aslan",
                        "oyuncu": "Doğan İzci",
                        "hitaplar": ["Aslan", "oğlum"],
                        "gorunum": "11 yaşında çocuk",
                        "fotolar": ["Aslan_1.jpg", "Aslan_2.jpg", "Aslan_3.jpg"],
                    },
                    {
                        "ad": "Ayşe",
                        "oyuncu": "Ezgi Ergin",
                        "hitaplar": ["Ayşe"],
                        "gorunum": "Kız çocuk",
                        "fotolar": [],
                    },
                    {
                        "ad": "Şahin",
                        "oyuncu": "Ozan Çelik",
                        "hitaplar": ["abi"],
                        "gorunum": "Genç erkek",
                        "fotolar": [],
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    splits_path.write_text(json.dumps({"test": [clip]}), encoding="utf-8")
    return clip, interim, cast_root, splits_path, segments, gaps


# ---------------------------------------------------------------------------
# Saf birim testleri (openpyxl gerektirmez — .venv'de de çalışır)
# ---------------------------------------------------------------------------


def test_normalize_character_name_and_lists():
    cast = ["Aslan", "Şahin", "Öğretmen"]
    assert normalize_character_name("Aslan", cast) == ("Aslan", False)
    assert normalize_character_name("  şahin ", cast) == ("Şahin", True)
    assert normalize_character_name("OGRETMEN", cast) == ("Öğretmen", True)
    assert normalize_character_name("kadro disi 2", cast) == ("KadroDisi_2", True)
    assert normalize_character_name("dışses", cast) == ("DisSes", True)
    assert normalize_character_name("KadroDisi_0", cast) == ("Belirsiz", True)
    assert normalize_character_name("Bilinmeyen Kişi", cast) == ("Belirsiz", True)

    names, changed = normalize_char_list(["aslan", "Aslan", "Şahin", "yabancı"], cast)
    assert names == ["Aslan", "Şahin", "Belirsiz"]
    assert changed == 2


def test_plan_and_assign_chunks_no_overlap_duplicates():
    assert plan_chunk_windows(89.6) == [(0, 0.0, 89.6)]
    assert assign_chunk_index(88.0, 94.0, 1) == 0

    wins = plan_chunk_windows(180.0)
    assert wins == [(0, 0.0, 95.0), (1, 85.0, 180.0)]
    assert assign_chunk_index(85.0, 94.8, 2) == 0  # mid = 89.9
    assert assign_chunk_index(88.0, 92.0, 2) == 1  # mid = 90.0


def test_sanitize_sound_events_merge_overlap_duration():
    speech_spans = [(20.0, 22.0)]  # halüsinasyon segmenti dahil edilmemiş varsayımı
    raw = [
        # Kısa olay -> 0.5 sn'ye uzatılmalı
        {"start": 10.0, "end": 10.2, "label": "kapi", "konusma_ile_cakisiyor": "hayir", "onem": "dusuk"},
        # 85-95 örtüşme penceresi + <=0.5 sn aralık -> birleşmeli, en yüksek önem korunmalı
        {"start": 88.0, "end": 91.0, "label": "ruzgar", "konusma_ile_cakisiyor": "hayir", "onem": "dusuk", "not": "p0"},
        {"start": 90.5, "end": 93.0, "label": "rüzgâr", "konusma_ile_cakisiyor": "hayir", "onem": "yuksek", "not": "p1"},
        {"start": 93.5, "end": 95.0, "label": "rüzgâr", "konusma_ile_cakisiyor": "hayir", "onem": "orta"},
        # Konuşmayla çakışan ama "hayir" işaretli + büyük harfli diger:
        {"start": 20.5, "end": 21.5, "label": "diger: Köpek Hırıltısı", "konusma_ile_cakisiyor": "hayir", "onem": "orta"},
        # Klip sonu sınırı: 179.9..180.0 -> 179.5..180.0
        {"start": 179.9, "end": 180.0, "label": "zil", "konusma_ile_cakisiyor": "hayir", "onem": "dusuk"},
    ]
    cleaned, stats = sanitize_sound_events(raw, speech_spans, 180.0)
    assert len(cleaned) == 4
    by_lbl = {e["label"]: e for e in cleaned}
    assert by_lbl["kapı"]["start"] == 10.0 and by_lbl["kapı"]["end"] == 10.5
    assert by_lbl["rüzgâr"]["start"] == 88.0 and by_lbl["rüzgâr"]["end"] == 95.0
    assert by_lbl["rüzgâr"]["onem"] == "yuksek"
    assert by_lbl["rüzgâr"]["not"] == "p0; p1"
    assert by_lbl["diger:köpek hırıltısı"]["konusma_ile_cakisiyor"] == "evet"
    assert by_lbl["zil"]["start"] == 179.5 and by_lbl["zil"]["end"] == 180.0
    assert stats["sound_merged"] == 2
    assert stats["sound_overlap_flagged"] == 1


def test_repair_overlimit_ad_single_batch_and_still_over_warning():
    gap_specs = {
        0: {"need_text": False, "max_syl": 10},  # insan satırı: onarıma gitmemeli
        2: {"need_text": True, "max_syl": 10},
        3: {"need_text": True, "max_syl": 8},
    }
    ad_results = {
        0: {"text": "İnsan tarafından yazılmış çok uzun örnek cümle burada duruyor.", "odak_karakterler": ["Aslan"]},
        2: {"text": "Aslan koşarak tepeden aşağıdaki arkadaşlarına doğru hızla ilerliyor.", "odak_karakterler": ["Aslan"]},
        3: {"text": "Çocuk avlunun kenarındaki taşın üstünde uzun süre oturuyor.", "odak_karakterler": ["Ayşe"]},
    }
    calls = []

    def fake_repair(prompt: str, sys_prompt: str) -> str:
        calls.append(prompt)
        assert "gap_id\": 0" not in prompt
        return json.dumps({
            "bosluklar": [
                {"gap_id": 2, "text": "Aslan koşuyor."},  # 5 hece <= 10
                {"gap_id": 3, "text": "Çocuk taşın üstünde uzun süre oturuyor."},  # hâlâ > 8
            ]
        }, ensure_ascii=False)

    stats = repair_overlimit_ad(ad_results, gap_specs, fake_repair)
    assert len(calls) == 1
    assert stats["syllable_calls"] == 1
    assert stats["syllable_fixed"] == 1
    assert ad_results[2]["text"] == "Aslan koşuyor."
    assert ad_results[0]["text"].startswith("İnsan tarafından")
    assert len(stats["syllable_still_over"]) == 1
    assert stats["syllable_still_over"][0]["gap_id"] == 3


# ---------------------------------------------------------------------------
# Uçtan uca Excel + import + DV korunumu testleri (openpyxl gerektirir)
# ---------------------------------------------------------------------------


def test_restore_workbook_validations_rebuilds_dropped_cross_sheet_dv(tmp_path: Path):
    openpyxl = pytest.importorskip("openpyxl")
    clip, interim, cast_root, splits_path, _, _ = _mixed_fixture(tmp_path)
    xlsx = tmp_path / f"{clip}.gold.xlsx"
    export_workbook(clip, out_path=xlsx, interim_dir=interim, cast_root=cast_root, splits_path=splits_path)

    wb = openpyxl.load_workbook(xlsx)
    ws_t = wb[SHEET_TRANSCRIPT]
    # Excel x14 düşmesini simüle et: H:I doğrulamasını sil
    ws_t.data_validations.dataValidation = [
        dv for dv in ws_t.data_validations.dataValidation if "H2:I" not in str(dv.sqref)
    ]
    assert not any("H2:I" in str(dv.sqref) for dv in ws_t.data_validations.dataValidation)

    restore_workbook_validations(wb)
    wb.save(xlsx)
    wb.close()

    wb2 = openpyxl.load_workbook(xlsx)
    try:
        t_dvs = {str(dv.sqref): dv.formula1 for dv in wb2[SHEET_TRANSCRIPT].data_validations.dataValidation}
        assert "G2:G5" in t_dvs and "H2:I5" in t_dvs and "J2:J5" in t_dvs
        assert f"'{SHEET_GUIDE}'!$A$" in t_dvs["H2:I5"]
        s_dvs = {str(dv.sqref): dv.formula1 for dv in wb2[SHEET_SOUNDS].data_validations.dataValidation}
        assert "C5:C44" in s_dvs and "D5:D44" in s_dvs and "E5:E44" in s_dvs
    finally:
        wb2.close()


def test_fill_workbook_silver_preserves_human_and_exports_sources(tmp_path: Path):
    openpyxl = pytest.importorskip("openpyxl")
    clip, interim, cast_root, splits_path, _, gaps = _mixed_fixture(tmp_path)
    xlsx = tmp_path / "work" / f"{clip}.gold.xlsx"
    json_dir = tmp_path / "out"
    export_workbook(clip, out_path=xlsx, interim_dir=interim, cast_root=cast_root, splits_path=splits_path)

    # İnsan hücrelerini doldur (sivas_3000 benzeri) ve cross-sheet DV'yi düşür
    wb = openpyxl.load_workbook(xlsx)
    ws_t = wb[SHEET_TRANSCRIPT]
    ws_t.cell(2, 2, format_film_time(3000 + 12.5))  # düzeltilmiş gerçek ses zamanı
    ws_t.cell(2, 3, format_film_time(3000 + 13.2))
    ws_t.cell(2, 6, "Ayşe!!")
    ws_t.cell(2, 8, "Aslan")
    ws_t.cell(2, 9, "Ayşe")
    ws_t.cell(2, 10, "evet")
    ws_t.cell(3, 7, "evet")  # Whisper halüsinasyonu (insan)
    ws_t.data_validations.dataValidation = [
        dv for dv in ws_t.data_validations.dataValidation if "H2:I" not in str(dv.sqref)
    ]

    ws_a = wb[SHEET_AD]
    ws_a.cell(2, 8, "İki küçük çocuk tepede uzanıyor.")  # gap 0: metin insan, karakterler boş
    ws_a.cell(3, 8, EMPTY_MARK)  # gap 1: (boş) insan, odak boş kalmalı!
    wb.save(xlsx)
    wb.close()

    # İki sentetik parça (ffmpeg gerekmez)
    fake_chunks = [
        {"index": 0, "start": 0.0, "end": 95.0, "path": tmp_path / "p0.mp4"},
        {"index": 1, "start": 85.0, "end": 120.0, "path": tmp_path / "p1.mp4"},
    ]
    seen_calls = []

    def fake_caller(mp4_path, prompt_text, system_prompt, cast_parts, chunk_info):
        seen_calls.append((chunk_info["index"], prompt_text, len(cast_parts)))
        # Cast foto sayısı: Aslan'da 3 foto var ama en fazla 2 foto + 2 etiket metni = 4 parça
        assert len(cast_parts) == 4
        if chunk_info["index"] == 0:
            assert '"segment_id": 0' in prompt_text  # salt-okur bağlam
            assert '"segment_id": 2' in prompt_text
            assert '"segment_id": 3' not in prompt_text  # mid=91 -> parça 1
            return json.dumps({
                "kadro_disi_notlari": {"KadroDisi_1": "yeşil ceketli köylü"},
                "transkript": [
                    # İnsan satırı gelse bile ezilmemeli!
                    {"segment_id": 0, "gold_text": "EZILMEMELI", "halusinasyon": "hayir", "konusmaci": "Şahin", "muhatap": None, "gorunuyor": "hayir"},
                    {"segment_id": 2, "gold_text": "Gel buraya.", "halusinasyon": "hayir", "konusmaci": "kadro disi 1", "muhatap": "aslan", "gorunuyor": "kismi"},
                ],
                "bosluklar": [
                    # gap 0 insan metni korunmalı; odak=şahin gorunen'e otomatik eklenmeli
                    {"gap_id": 0, "text": "EZILMEMELI", "gorunen_karakterler": ["aslan"], "odak_karakterler": ["Şahin"]},
                    # gap 1 (boş) olduğu için odak=[] zorlanmalı
                    {"gap_id": 1, "text": "EZILMEMELI", "gorunen_karakterler": ["Ayşe"], "odak_karakterler": ["Ayşe"]},
                    # gap 2 max_syl=10 -> hece aşımı üret, repair_caller kısaltsın
                    {"gap_id": 2, "text": "Aslan uzun taş duvara bakarak bekliyor.", "gorunen_karakterler": ["Aslan"], "odak_karakterler": ["Aslan"]},
                ],
                "sesler": [
                    {"start": 20.5, "end": 21.3, "label": "kapi", "konusma_ile_cakisiyor": "hayir", "onem": "yuksek"},
                    {"start": 88.0, "end": 90.0, "label": "rüzgar", "konusma_ile_cakisiyor": "hayir", "onem": "orta"},
                ],
            }, ensure_ascii=False)
        assert '"segment_id": 3' in prompt_text
        assert '"gap_id": 3' in prompt_text
        return json.dumps({
            "transkript": [
                {"segment_id": 3, "gold_text": "Koş çabuk!", "halusinasyon": "hayir", "konusmaci": "Ayşe", "muhatap": "Aslan", "gorunuyor": "evet"},
            ],
            "bosluklar": [
                {"gap_id": 3, "text": "(bos)", "gorunen_karakterler": ["KadroDisi_1"], "odak_karakterler": ["KadroDisi_1"]},
            ],
            "sesler": [
                # Örtüşme bölgesindeki mükerrer rüzgâr tek olay olarak birleşmeli
                {"start": 89.5, "end": 92.0, "label": "rüzgâr", "konusma_ile_cakisiyor": "hayir", "onem": "yuksek"},
                # Çok kısa olay >= 0.5 sn'ye uzatılmalı
                {"start": 100.0, "end": 100.2, "label": "diger: Köpek Hırıltısı", "konusma_ile_cakisiyor": "hayir", "onem": "dusuk"},
            ],
        }, ensure_ascii=False)

    repair_calls = []

    def fake_repair(prompt_text, sys_prompt):
        repair_calls.append(prompt_text)
        return json.dumps({"bosluklar": [{"gap_id": 2, "text": "Aslan bakıyor."}]}, ensure_ascii=False)

    summary = fill_workbook_silver(
        xlsx,
        interim_dir=interim,
        cast_root=cast_root,
        chunks=fake_chunks,
        caller=fake_caller,
        repair_caller=fake_repair,
    )
    assert len(seen_calls) == 2
    assert len(repair_calls) == 1
    assert summary["report"].ok, [e.format() for e in summary["report"].errors]
    assert summary["human_preserved"]["transcript_rows"] == 2
    assert summary["human_preserved"]["ad_text_rows"] == 2
    assert summary["silver_filled"]["transcript_rows"] == 2
    assert summary["silver_filled"]["ad_text_rows"] == 2
    assert summary["silver_filled"]["ad_gorunen_rows"] == 4
    assert summary["silver_filled"]["kadro_disi_notes"] == 1
    assert summary["repairs"]["syllable_fixed"] == 1
    assert summary["repairs"]["sound_merged"] == 1
    assert summary["repairs"]["sound_overlap_flagged"] >= 1

    # Excel renklerini ve insan hücrelerinin değişmediğini doğrula
    wb_chk = openpyxl.load_workbook(xlsx)
    try:
        ws_t = wb_chk[SHEET_TRANSCRIPT]
        assert ws_t.cell(2, 6).value == "Ayşe!!"
        assert ws_t.cell(2, 8).value == "Aslan"
        assert not (ws_t.cell(2, 8).fill.fill_type and str(ws_t.cell(2, 8).fill.fgColor.rgb).endswith(SILVER_FILL_COLOR))
        assert ws_t.cell(3, 7).value == "evet"
        assert ws_t.cell(4, 8).value == "KadroDisi_1"
        assert str(ws_t.cell(4, 8).fill.fgColor.rgb).endswith(SILVER_FILL_COLOR)
        assert any("H2:I5" in str(dv.sqref) for dv in ws_t.data_validations.dataValidation)

        ws_a = wb_chk[SHEET_AD]
        assert ws_a.cell(2, 8).value == "İki küçük çocuk tepede uzanıyor."
        assert not (ws_a.cell(2, 8).fill.fill_type and str(ws_a.cell(2, 8).fill.fgColor.rgb).endswith(SILVER_FILL_COLOR))
        assert str(ws_a.cell(2, 9).fill.fgColor.rgb).endswith(SILVER_FILL_COLOR)
        assert ws_a.cell(3, 8).value == EMPTY_MARK
        assert ws_a.cell(3, 10).value is None  # (boş) satırda odak boş
        assert ws_a.cell(4, 8).value == "Aslan bakıyor."
        assert count_syllables(ws_a.cell(4, 8).value) <= capacity(gaps[2]["duration"], "eleven", fast=True)
        assert ws_a.cell(5, 8).value == EMPTY_MARK
        assert ws_a.cell(5, 10).value is None  # (bos) -> (boş), odak []
    finally:
        wb_chk.close()

    # 4 JSON çıktısında source ve düzeltilmiş zaman damgalarını doğrula
    imp_report, written = import_workbook(
        xlsx, annotator="faruk", out_dir=json_dir, interim_dir=interim, cast_root=cast_root
    )
    assert imp_report.ok, [e.format() for e in imp_report.errors]
    tr = json.loads(written["transcript_gold"].read_text(encoding="utf-8"))
    ad = json.loads(written["ref_ad"].read_text(encoding="utf-8"))
    ch = json.loads(written["characters"].read_text(encoding="utf-8"))
    so = json.loads(written["sounds_gold"].read_text(encoding="utf-8"))

    assert tr["silver_model"] == "gemini-3.1-pro-preview"
    assert ad["silver_model"] == "gemini-3.1-pro-preview"
    assert ch["silver_model"] == "gemini-3.1-pro-preview"

    # Düzeltilmiş zaman damgaları korundu (12.0..13.0 yerine 12.5..13.2)
    assert tr["segments"][0]["start"] == 12.5 and tr["segments"][0]["end"] == 13.2
    assert tr["segments"][0]["source"] == "human"
    assert tr["segments"][1]["source"] == "human" and tr["segments"][1]["halusinasyon"] is True
    assert tr["segments"][2]["source"] == "silver_vlm"
    assert tr["segments"][3]["source"] == "silver_vlm"

    assert ch["konusmacilar"][0]["source"] == "human"
    assert ch["konusmacilar"][2]["konusmaci"] == "KadroDisi_1"
    assert ch["konusmacilar"][2]["source"] == "silver_vlm"
    assert ch["kadro_disi_notlari"] == {"KadroDisi_1": "yeşil ceketli köylü"}

    # Karma AD satırı: metin insan, karakterler silver_vlm!
    assert ad["gaps"][0]["source"] == "human"
    assert ch["bosluklar"][0]["source"] == "silver_vlm"
    assert set(ch["bosluklar"][0]["odak_karakterler"]).issubset(ch["bosluklar"][0]["gorunen_karakterler"])
    assert ad["gaps"][2]["source"] == "silver_vlm"
    assert ad["gaps"][3]["is_empty"] is True and ad["gaps"][3]["source"] == "silver_vlm"

    assert len(so) == 3
    assert all(ev["source"] == "silver_vlm" for ev in so)
    by_lbl = {ev["label"]: ev for ev in so}
    assert by_lbl["kapı"]["konusma_ile_cakisiyor"] is True
    assert by_lbl["rüzgâr"]["start"] == 88.0 and by_lbl["rüzgâr"]["end"] == 92.0
    assert by_lbl["rüzgâr"]["konusma_ile_cakisiyor"] is True
    assert round(by_lbl["diger:köpek hırıltısı"]["end"] - by_lbl["diger:köpek hırıltısı"]["start"], 1) >= 0.5


def test_fill_workbook_silver_preserves_existing_sounds_and_cli(tmp_path: Path, monkeypatch):
    openpyxl = pytest.importorskip("openpyxl")
    clip, interim, cast_root, splits_path, _, _ = _mixed_fixture(tmp_path)
    wb_dir = tmp_path / "workbooks"
    out_dir = tmp_path / "out"
    xlsx = wb_dir / f"{clip}.gold.xlsx"
    export_workbook(clip, out_path=xlsx, interim_dir=interim, cast_root=cast_root, splits_path=splits_path)

    # Mevcut insan ses olayı ekle
    wb = openpyxl.load_workbook(xlsx)
    ws_s = wb[SHEET_SOUNDS]
    ws_s.cell(5, 1, format_film_time(3001.0))
    ws_s.cell(5, 2, format_film_time(3002.0))
    ws_s.cell(5, 3, "kapı")
    ws_s.cell(5, 4, "hayir")
    ws_s.cell(5, 5, "yuksek")
    wb.save(xlsx)
    wb.close()

    def fake_caller(mp4_path, prompt_text, system_prompt, cast_parts, chunk_info):
        assert "SES OLAYLARI: İSTENMİYOR" in prompt_text
        return json.dumps({
            "transkript": [
                {"segment_id": i, "gold_text": "Selam.", "halusinasyon": "hayir", "konusmaci": "Aslan", "muhatap": None, "gorunuyor": "evet"}
                for i in (0, 1, 2, 3)
            ],
            "bosluklar": [
                {"gap_id": i, "text": EMPTY_MARK, "gorunen_karakterler": [], "odak_karakterler": []}
                for i in (0, 1, 2, 3)
            ],
            "sesler": [
                {"start": 50.0, "end": 52.0, "label": "zil", "konusma_ile_cakisiyor": "hayir", "onem": "orta"},
            ],
        }, ensure_ascii=False)

    fake_chunks = [
        {"index": 0, "start": 0.0, "end": 95.0, "path": tmp_path / "p0.mp4"},
        {"index": 1, "start": 85.0, "end": 120.0, "path": tmp_path / "p1.mp4"},
    ]
    orig_fill = fill_silver_gold.fill_workbook_silver

    monkeypatch.setattr(
        fill_silver_gold,
        "fill_workbook_silver",
        lambda path, **kw: orig_fill(path, chunks=fake_chunks, caller=fake_caller, **kw),
    )

    rc = fill_silver_gold.main([
        "--clips", clip,
        "--import",
        "--annotator", "faruk",
        "--workbook-dir", str(wb_dir),
        "--out-dir", str(out_dir),
        "--interim-dir", str(interim),
        "--cast-root", str(cast_root),
    ])
    assert rc == 0

    so = json.loads((out_dir / f"{clip}.sounds_gold.json").read_text(encoding="utf-8"))
    assert len(so) == 1
    assert so[0]["label"] == "kapı"
    assert so[0]["source"] == "human"
    raw = read_workbook(xlsx, interim_dir=interim, cast_root=cast_root)
    assert raw["ses_olaylari"][0]["source"] == "human"

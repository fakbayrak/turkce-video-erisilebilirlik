"""Kadro şema doğrulama ve HTML rapor üretimi birim testleri."""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from types import SimpleNamespace

import numpy as np

from check_cast_faces import check_faces, main, render_html, validate_cast_dir  # noqa: E402


def _valid_cast(yapim: str = "ornek", fotolar: list[str] | None = None, foto_yok: bool = False) -> dict:
    if fotolar is None:
        fotolar = [] if foto_yok else ["Ali_1.jpg"]
    return {
        "yapim": yapim,
        "baslik": "Örnek Yapım",
        "yil": 2014,
        "youtube_id": "abc123def45",
        "klipler": {"dev": ["ornek_abc123def45_0"], "test": []},
        "karakterler": [
            {
                "ad": "Ali",
                "oyuncu": "Ahmet Yılmaz",
                "hitaplar": ["Ali", "oğlum"],
                "gorunum": "Kısa koyu saçlı, montlu genç",
                "fotolar": fotolar,
                "foto_yok": foto_yok,
                "kaynak": ["https://example.com/ali"],
            }
        ],
        "kaynaklar": ["https://example.com/yapim"],
    }


def _write_cast(tmp_path: Path, data: dict, folder: str = "ornek", files: list[str] = ()) -> Path:
    yapim_dir = tmp_path / folder
    yapim_dir.mkdir(parents=True, exist_ok=True)
    (yapim_dir / "cast.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    for fname in files:
        (yapim_dir / fname).write_bytes(b"\xff\xd8\xff\xd9")
    return yapim_dir


def test_valid_cast_passes(tmp_path: Path):
    _write_cast(tmp_path, _valid_cast(), files=["Ali_1.jpg"])
    assert validate_cast_dir(tmp_path) == []


def test_foto_yok_true_with_nonempty_fotolar_fails(tmp_path: Path):
    data = _valid_cast(fotolar=["Ali_1.jpg"], foto_yok=True)
    _write_cast(tmp_path, data, files=["Ali_1.jpg"])
    errors = validate_cast_dir(tmp_path)
    assert any("boş olmalı" in e for e in errors)


def test_foto_yok_false_with_empty_fotolar_fails(tmp_path: Path):
    data = _valid_cast(fotolar=[], foto_yok=False)
    _write_cast(tmp_path, data)
    errors = validate_cast_dir(tmp_path)
    assert any("en az 1 fotoğraf" in e for e in errors)


def test_foto_yok_false_with_missing_file_fails(tmp_path: Path):
    data = _valid_cast(fotolar=["Eksik_1.jpg"], foto_yok=False)
    _write_cast(tmp_path, data)
    errors = validate_cast_dir(tmp_path)
    assert any("dosya bulunamadı" in e for e in errors)


def test_non_ascii_filename_fails(tmp_path: Path):
    data = _valid_cast(fotolar=["Şahin_1.jpg"], foto_yok=False)
    _write_cast(tmp_path, data, files=["Şahin_1.jpg"])
    errors = validate_cast_dir(tmp_path)
    assert any("ASCII dışı" in e for e in errors)


def test_path_separator_and_bad_extension_fail(tmp_path: Path):
    data = _valid_cast(fotolar=["sub/Ali_1.jpg", "Ali_2.webp"], foto_yok=False)
    _write_cast(tmp_path, data)
    errors = validate_cast_dir(tmp_path)
    assert any("yol ayırıcı" in e for e in errors)
    assert any("geçersiz uzantı" in e for e in errors)


def test_missing_required_fields_and_yapim_mismatch_fail(tmp_path: Path):
    data = _valid_cast(yapim="baska")
    del data["youtube_id"]
    del data["karakterler"][0]["hitaplar"]
    _write_cast(tmp_path, data, files=["Ali_1.jpg"])
    errors = validate_cast_dir(tmp_path)
    assert any("eşleşmeli" in e for e in errors)
    assert any("youtube_id" in e for e in errors)
    assert any("hitaplar" in e for e in errors)


def test_render_html_contains_character_and_image_path(tmp_path: Path):
    _write_cast(tmp_path, _valid_cast(), files=["Ali_1.jpg"])
    report = {
        "provider": "CPUExecutionProvider",
        "productions": {
            "ornek": {
                "baslik": "Örnek Yapım",
                "characters": [
                    {
                        "ad": "Ali",
                        "oyuncu": "Ahmet Yılmaz",
                        "foto_yok": False,
                        "photos": [
                            {
                                "file": "Ali_1.jpg",
                                "img_size": [640, 640],
                                "num_faces": 1,
                                "det_score": 0.91,
                                "face_size": [200, 220],
                                "status": "ok",
                                "issues": [],
                            }
                        ],
                        "intra_min_sim": None,
                        "intra_mean_sim": None,
                        "inter_max_sim": None,
                        "inter_nearest_char": None,
                        "warnings": [],
                    }
                ],
            }
        },
        "summary": {"total_photos": 1, "ok": 1, "warn": 0, "fail": 0, "warnings": 0},
    }
    out_html = tmp_path / "kontrol.html"
    render_html(tmp_path, report, out_html)
    html_text = out_html.read_text(encoding="utf-8")
    assert "Ali" in html_text
    assert 'src="ornek/Ali_1.jpg"' in html_text
    assert "0.910" in html_text


def test_cli_schema_only_writes_html_and_returns_nonzero_on_error(tmp_path: Path):
    _write_cast(tmp_path, _valid_cast(fotolar=["Şahin_1.jpg"]), files=["Şahin_1.jpg"])
    out_html = tmp_path / "kontrol.html"
    code = main(["--cast-dir", str(tmp_path), "--schema-only", "--html", str(out_html)])
    assert code == 1
    assert out_html.is_file()


def test_check_faces_status_and_similarities(tmp_path: Path, monkeypatch):
    import cv2

    import check_cast_faces

    data = _valid_cast(fotolar=["Ali_1.jpg", "Ali_2.jpg"])
    data["karakterler"].append(
        {
            "ad": "Veli",
            "oyuncu": "Mehmet Demir",
            "hitaplar": ["Veli"],
            "gorunum": "Uzun boylu",
            "fotolar": ["Veli_1.jpg", "Veli_2.jpg", "Veli_3.jpg"],
            "foto_yok": False,
            "kaynak": [],
        }
    )
    yapim_dir = _write_cast(tmp_path, data)
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    raw = buf.tobytes()
    for fname in ("Ali_1.jpg", "Ali_2.jpg", "Veli_1.jpg", "Veli_2.jpg"):
        (yapim_dir / fname).write_bytes(raw)
    (yapim_dir / "Veli_3.jpg").write_bytes(b"not-an-image")

    # Veli_1 ile Ali_1/Ali_2 çok benzer -> kişiler arası uyarı, Ali_1 vs Ali_2 çok farklı -> kişi içi uyarı
    e_a1 = np.array([1.0, 0.0], dtype=np.float32)
    e_a2 = np.array([0.0, 1.0], dtype=np.float32)
    e_v1 = np.array([0.7071, 0.7071], dtype=np.float32)
    calls = iter(
        [
            [SimpleNamespace(bbox=[0, 0, 80, 80], det_score=0.9, normed_embedding=e_a1)],  # Ali_1: ok
            [SimpleNamespace(bbox=[0, 0, 40, 40], det_score=0.5, normed_embedding=e_a2)],  # Ali_2: warn
            [SimpleNamespace(bbox=[0, 0, 80, 80], det_score=0.8, normed_embedding=e_v1)],  # Veli_1: ok
            [
                SimpleNamespace(bbox=[0, 0, 80, 80], det_score=0.85, normed_embedding=e_v1),
                SimpleNamespace(bbox=[10, 10, 50, 50], det_score=0.7, normed_embedding=e_a1),
            ],  # Veli_2: fail (>1 yüz)
        ]
    )

    class FakeApp:
        def get(self, _img):
            return next(calls)

    monkeypatch.setattr(check_cast_faces, "_load_face_analysis", lambda det_size: (FakeApp(), "CPUExecutionProvider"))
    report = check_faces(tmp_path)
    assert report["summary"] == {"total_photos": 5, "ok": 2, "warn": 1, "fail": 2, "warnings": 3}
    ali, veli = report["productions"]["ornek"]["characters"]
    assert ali["photos"][0]["status"] == "ok"
    assert ali["photos"][1]["status"] == "warn"
    assert ali["intra_min_sim"] == 0.0
    assert veli["photos"][1]["status"] == "fail"
    assert veli["photos"][2]["status"] == "fail"
    assert veli["inter_nearest_char"] == "Ali"
    assert veli["inter_max_sim"] > 0.50


def test_real_cast_dir_schema_if_present():
    real_cast = Path("data/cast")
    if not list(real_cast.glob("*/cast.json")):
        return
    assert validate_cast_dir(real_cast) == []

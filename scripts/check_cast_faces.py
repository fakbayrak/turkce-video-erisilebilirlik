"""Kadro (`data/cast/*/cast.json`) şema doğrulama, InsightFace ön kontrolü ve HTML raporu.

Kullanım:
  .venv\\Scripts\\python.exe scripts/check_cast_faces.py --schema-only
  .venv\\Scripts\\python.exe scripts/check_cast_faces.py --html data/cast/kontrol.html
"""
from __future__ import annotations

import argparse
import html
import itertools
import json
import math
from pathlib import Path
import sys
from typing import Any

ALLOWED_EXTS = {".jpg", ".jpeg", ".png"}
REQUIRED_TOP_KEYS = (
    "yapim",
    "baslik",
    "yil",
    "youtube_id",
    "klipler",
    "karakterler",
    "kaynaklar",
)
REQUIRED_CHAR_KEYS = (
    "ad",
    "oyuncu",
    "hitaplar",
    "gorunum",
    "fotolar",
    "foto_yok",
    "kaynak",
)
DET_SCORE_WARN_THRESH = 0.65
MIN_FACE_SIZE_WARN = 60
INTRA_MIN_SIM_WARN = 0.35
INTER_MAX_SIM_WARN = 0.50


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _validate_photo_filename(fname: str) -> list[str]:
    issues: list[str] = []
    if not fname:
        return ["boş dosya adı"]
    if not fname.isascii():
        issues.append(f"ASCII dışı dosya adı ({fname!r})")
    if "/" in fname or "\\" in fname:
        issues.append(f"yol ayırıcı içeriyor ({fname!r})")
    if Path(fname).suffix.lower() not in ALLOWED_EXTS:
        issues.append(f"geçersiz uzantı ({fname!r}; beklenen: .jpg/.jpeg/.png)")
    return issues


def validate_cast_dir(cast_root: Path) -> list[str]:
    """`cast_root/*/cast.json` dosyalarını şema ve dosya bütünlüğü açısından doğrular."""
    cast_root = Path(cast_root)
    if not cast_root.exists():
        return [f"{cast_root}: dizin bulunamadı"]

    errors: list[str] = []
    for cast_file in sorted(cast_root.glob("*/cast.json")):
        yapim_dir = cast_file.parent
        folder = yapim_dir.name
        prefix = f"{folder}/cast.json"

        try:
            data = json.loads(cast_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{prefix}: JSON okunamadı ({exc})")
            continue

        if not isinstance(data, dict):
            errors.append(f"{prefix}: üst düzey yapı dict olmalı")
            continue

        for key in REQUIRED_TOP_KEYS:
            if key not in data:
                errors.append(f"{prefix}: eksik üst düzey alan '{key}'")

        yapim = data.get("yapim")
        if "yapim" in data:
            if not isinstance(yapim, str) or yapim != folder:
                errors.append(
                    f"{prefix}: 'yapim' ({yapim!r}) klasör adıyla ({folder!r}) eşleşmeli"
                )

        if "baslik" in data and not isinstance(data["baslik"], str):
            errors.append(f"{prefix}: 'baslik' str olmalı")

        if "yil" in data and (
            isinstance(data["yil"], bool) or not isinstance(data["yil"], (int, str))
        ):
            errors.append(f"{prefix}: 'yil' int veya str olmalı")

        if "youtube_id" in data and not isinstance(data["youtube_id"], str):
            errors.append(f"{prefix}: 'youtube_id' str olmalı")

        klipler = data.get("klipler")
        if "klipler" in data:
            if not isinstance(klipler, dict):
                errors.append(f"{prefix}: 'klipler' dict olmalı")
            else:
                for split in ("dev", "test"):
                    if split not in klipler or not _is_str_list(klipler[split]):
                        errors.append(f"{prefix}: 'klipler.{split}' list[str] olmalı")

        if "kaynaklar" in data and not isinstance(data["kaynaklar"], list):
            errors.append(f"{prefix}: 'kaynaklar' list olmalı")

        karakterler = data.get("karakterler")
        if "karakterler" not in data:
            continue
        if not isinstance(karakterler, list):
            errors.append(f"{prefix}: 'karakterler' list olmalı")
            continue

        for idx, char in enumerate(karakterler):
            cprefix = f"{prefix} karakterler[{idx}]"
            if not isinstance(char, dict):
                errors.append(f"{cprefix}: kayıt dict olmalı")
                continue

            ad = char.get("ad")
            if isinstance(ad, str) and ad.strip():
                cprefix = f"{prefix} [{ad}]"

            for key in REQUIRED_CHAR_KEYS:
                if key not in char:
                    errors.append(f"{cprefix}: eksik alan '{key}'")

            if "ad" in char and (not isinstance(ad, str) or not ad.strip()):
                errors.append(f"{cprefix}: 'ad' boş olmayan str olmalı")

            if "oyuncu" in char and char["oyuncu"] is not None and not isinstance(
                char["oyuncu"], str
            ):
                errors.append(f"{cprefix}: 'oyuncu' str veya None olmalı")

            if "hitaplar" in char and not _is_str_list(char["hitaplar"]):
                errors.append(f"{cprefix}: 'hitaplar' list[str] olmalı")

            if "gorunum" in char and not isinstance(char["gorunum"], str):
                errors.append(f"{cprefix}: 'gorunum' str olmalı")

            if "kaynak" in char and not _is_str_list(char["kaynak"]):
                errors.append(f"{cprefix}: 'kaynak' list[str] olmalı")

            foto_yok = char.get("foto_yok")
            fotolar = char.get("fotolar")
            if "foto_yok" in char and not isinstance(foto_yok, bool):
                errors.append(f"{cprefix}: 'foto_yok' bool olmalı")
            if "fotolar" in char and not _is_str_list(fotolar):
                errors.append(f"{cprefix}: 'fotolar' list[str] olmalı")
                continue

            if not isinstance(foto_yok, bool) or not isinstance(fotolar, list):
                continue

            if foto_yok:
                if fotolar:
                    errors.append(
                        f"{cprefix}: foto_yok=true iken 'fotolar' boş olmalı ({fotolar!r})"
                    )
            else:
                if not fotolar:
                    errors.append(
                        f"{cprefix}: foto_yok=false iken en az 1 fotoğraf olmalı"
                    )
                for fname in fotolar:
                    fname_issues = _validate_photo_filename(fname)
                    for issue in fname_issues:
                        errors.append(f"{cprefix}: {issue}")
                    if "/" in fname or "\\" in fname or not fname:
                        continue
                    if not (yapim_dir / fname).is_file():
                        errors.append(f"{cprefix}: dosya bulunamadı ({folder}/{fname})")

    return errors


def _load_face_analysis(det_size: tuple[int, int]) -> tuple[Any, str]:
    import onnxruntime as ort
    from insightface.app import FaceAnalysis

    available = ort.get_available_providers()
    if "CUDAExecutionProvider" in available:
        try:
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
            app = FaceAnalysis(name="buffalo_l", providers=providers)
            app.prepare(ctx_id=0, det_size=det_size)
            return app, "CUDAExecutionProvider"
        except Exception as exc:
            print(
                f"CUDAExecutionProvider başlatılamadı ({exc}); CPUExecutionProvider'a düşülüyor.",
                file=sys.stderr,
            )

    app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=det_size)
    return app, "CPUExecutionProvider"


def _l2_normalize(vec: Any) -> Any | None:
    import numpy as np

    if vec is None:
        return None
    arr = np.asarray(vec, dtype=np.float32).reshape(-1)
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        return None
    norm = float(np.linalg.norm(arr))
    if norm <= 0.0:
        return None
    return arr / norm


def _read_image_unicode(img_path: Path) -> Any | None:
    import cv2
    import numpy as np

    try:
        buf = np.fromfile(str(img_path), dtype=np.uint8)
        if buf.size == 0:
            return None
        return cv2.imdecode(buf, cv2.IMREAD_COLOR)
    except (OSError, ValueError, cv2.error):
        return None


def _analyze_photo(app: Any, img_path: Path, fname: str) -> tuple[dict[str, Any], Any | None]:
    result: dict[str, Any] = {
        "file": fname,
        "img_size": None,
        "num_faces": 0,
        "det_score": None,
        "face_size": None,
        "status": "fail",
        "issues": [],
    }
    if not fname or "/" in fname or "\\" in fname:
        result["issues"].append("geçersiz dosya adı")
        return result, None
    if not img_path.is_file():
        result["issues"].append("dosya bulunamadı")
        return result, None

    img = _read_image_unicode(img_path)
    if img is None:
        result["issues"].append("dosya okunamadı")
        return result, None

    h, w = img.shape[:2]
    result["img_size"] = [int(w), int(h)]

    faces = app.get(img)
    num_faces = len(faces)
    result["num_faces"] = num_faces
    if num_faces == 0:
        result["issues"].append("yüz bulunamadı")
        return result, None

    best_face = max(faces, key=lambda f: float(getattr(f, "det_score", 0.0) or 0.0))
    det_score = float(getattr(best_face, "det_score", 0.0) or 0.0)
    bbox = best_face.bbox
    fw = max(0, int(round(float(bbox[2] - bbox[0]))))
    fh = max(0, int(round(float(bbox[3] - bbox[1]))))
    result["det_score"] = round(det_score, 4)
    result["face_size"] = [fw, fh]

    warn_issues: list[str] = []
    if det_score < DET_SCORE_WARN_THRESH:
        warn_issues.append(f"düşük det_score ({det_score:.3f} < {DET_SCORE_WARN_THRESH})")
    if min(fw, fh) < MIN_FACE_SIZE_WARN:
        warn_issues.append(f"küçük yüz ({fw}x{fh}, min < {MIN_FACE_SIZE_WARN})")

    if num_faces > 1:
        result["status"] = "fail"
        result["issues"] = [f"birden fazla yüz tespit edildi ({num_faces})", *warn_issues]
        return result, None

    if warn_issues:
        result["status"] = "warn"
        result["issues"] = warn_issues
    else:
        result["status"] = "ok"
        result["issues"] = []

    emb = _l2_normalize(getattr(best_face, "normed_embedding", None))
    return result, emb


def check_faces(cast_root: Path, det_size: tuple[int, int] = (640, 640)) -> dict[str, Any]:
    """Her karakter fotoğrafında InsightFace (`buffalo_l`) yüz ve benzerlik ön kontrolü."""
    import numpy as np

    cast_root = Path(cast_root)
    app, used_provider = _load_face_analysis(det_size)
    report: dict[str, Any] = {
        "det_size": [int(det_size[0]), int(det_size[1])],
        "provider": used_provider,
        "productions": {},
        "summary": {
            "total_photos": 0,
            "ok": 0,
            "warn": 0,
            "fail": 0,
            "warnings": 0,
        },
    }
    if not cast_root.exists():
        return report

    summary = report["summary"]
    for cast_file in sorted(cast_root.glob("*/cast.json")):
        yapim_dir = cast_file.parent
        folder = yapim_dir.name
        try:
            data = json.loads(cast_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("karakterler"), list):
            continue

        char_reports: list[dict[str, Any]] = []
        mean_embs: list[tuple[int, str, Any]] = []

        for char in data["karakterler"]:
            if not isinstance(char, dict):
                continue
            ad = str(char.get("ad", ""))
            foto_yok = bool(char.get("foto_yok", False))
            fotolar = char.get("fotolar") if isinstance(char.get("fotolar"), list) else []

            photo_results: list[dict[str, Any]] = []
            embs: list[Any] = []
            if not foto_yok:
                for fname in fotolar:
                    if not isinstance(fname, str):
                        continue
                    pres, emb = _analyze_photo(app, yapim_dir / fname, fname)
                    photo_results.append(pres)
                    summary["total_photos"] += 1
                    summary[pres["status"]] += 1
                    if emb is not None:
                        embs.append(emb)

            intra_min_sim: float | None = None
            intra_mean_sim: float | None = None
            warnings: list[str] = []
            if len(embs) >= 2:
                sims = [
                    float(np.dot(e1, e2))
                    for e1, e2 in itertools.combinations(embs, 2)
                ]
                intra_min_sim = round(min(sims), 4)
                intra_mean_sim = round(sum(sims) / len(sims), 4)
                if intra_min_sim < INTRA_MIN_SIM_WARN:
                    warnings.append(
                        f"düşük kişi içi benzerlik (min={intra_min_sim:.3f} < {INTRA_MIN_SIM_WARN})"
                    )

            creport: dict[str, Any] = {
                "ad": ad,
                "oyuncu": char.get("oyuncu"),
                "foto_yok": foto_yok,
                "photos": photo_results,
                "intra_min_sim": intra_min_sim,
                "intra_mean_sim": intra_mean_sim,
                "inter_max_sim": None,
                "inter_nearest_char": None,
                "warnings": warnings,
            }
            cidx = len(char_reports)
            char_reports.append(creport)

            if embs:
                mean_emb = _l2_normalize(np.mean(np.stack(embs, axis=0), axis=0))
                if mean_emb is not None:
                    mean_embs.append((cidx, ad, mean_emb))

        for i, (cidx, _ad, emb_i) in enumerate(mean_embs):
            best_sim = -math.inf
            best_name: str | None = None
            for j, (_other_idx, other_ad, emb_j) in enumerate(mean_embs):
                if i == j:
                    continue
                sim = float(np.dot(emb_i, emb_j))
                if sim > best_sim:
                    best_sim = sim
                    best_name = other_ad
            if best_name is not None:
                rounded = round(best_sim, 4)
                char_reports[cidx]["inter_max_sim"] = rounded
                char_reports[cidx]["inter_nearest_char"] = best_name
                if rounded > INTER_MAX_SIM_WARN:
                    char_reports[cidx]["warnings"].append(
                        f"yüksek kişiler arası benzerlik ({best_name}: {rounded:.3f} > {INTER_MAX_SIM_WARN})"
                    )

        for creport in char_reports:
            summary["warnings"] += len(creport["warnings"])

        report["productions"][folder] = {
            "baslik": data.get("baslik", folder),
            "characters": char_reports,
        }

    return report


def _format_source_item(src: str) -> str:
    esc = html.escape(src, quote=True)
    if src.startswith(("http://", "https://")):
        return f'<a href="{esc}" target="_blank" rel="noopener noreferrer">{esc}</a>'
    return esc


def _badge_html(label: str, css_class: str) -> str:
    return f'<span class="badge badge-{css_class}">{html.escape(label)}</span>'


def render_html(
    cast_root: Path,
    report: dict[str, Any] | None,
    out_html: Path,
    schema_errors: list[str] | None = None,
) -> None:
    """Harici CDN kullanmayan tek dosyalık görsel kadro kontrol sayfası üretir."""
    cast_root = Path(cast_root)
    out_html = Path(out_html)
    productions_report = (report or {}).get("productions", {}) if isinstance(report, dict) else {}

    parts: list[str] = [
        "<!doctype html>",
        '<html lang="tr">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Kadro ve Yüz Ön Kontrolü</title>",
        "<style>",
        "body{font-family:system-ui,-apple-system,sans-serif;margin:0;padding:24px;background:#f5f6f8;color:#1f2937;line-height:1.45}",
        "h1{margin:0 0 8px;font-size:24px}",
        ".meta{color:#4b5563;font-size:13px;margin-bottom:20px}",
        ".error-box{background:#fef2f2;border:1px solid #fecaca;color:#991b1b;padding:12px 16px;border-radius:8px;margin-bottom:20px}",
        ".error-box ul{margin:6px 0 0;padding-left:20px}",
        "section.production{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:18px 20px;margin-bottom:22px}",
        "section.production h2{margin:0 0 6px;font-size:20px}",
        ".prod-meta{font-size:13px;color:#4b5563;margin-bottom:14px}",
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}",
        ".card{border:1px solid #e5e7eb;border-radius:8px;padding:14px;background:#fafafa;display:flex;flex-direction:column;gap:8px}",
        ".card-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}",
        ".char-name{font-size:16px;font-weight:700}",
        ".actor-name{font-size:13px;color:#374151}",
        ".field{font-size:12px;color:#374151;word-break:break-word}",
        ".field strong{color:#111827}",
        ".photos{display:flex;flex-wrap:wrap;gap:10px}",
        ".photo-box{background:#fff;border:1px solid #d1d5db;border-radius:6px;padding:6px;width:140px;font-size:11px}",
        ".photo-box img{width:100%;height:140px;object-fit:cover;border-radius:4px;background:#e5e7eb;display:block;margin-bottom:5px}",
        ".photo-name{font-weight:600;word-break:break-all;margin-bottom:3px}",
        ".photo-issues{color:#991b1b;margin-top:3px}",
        ".warn-box{background:#fffbeb;border:1px solid #fde68a;color:#92400e;border-radius:6px;padding:6px 8px;font-size:12px}",
        ".badge{display:inline-block;padding:2px 7px;border-radius:999px;font-size:11px;font-weight:700;letter-spacing:.02em}",
        ".badge-ok{background:#dcfce7;color:#166534}",
        ".badge-warn{background:#fef3c7;color:#92400e}",
        ".badge-fail{background:#fee2e2;color:#991b1b}",
        ".badge-muted{background:#e5e7eb;color:#374151}",
        ".sources{font-size:11px;color:#4b5563;margin:0;padding-left:16px}",
        ".sources a{color:#1d4ed8}",
        "</style>",
        "</head>",
        "<body>",
        "<h1>Kadro ve Yüz Ön Kontrolü</h1>",
    ]

    if isinstance(report, dict):
        summary = report.get("summary", {})
        parts.append(
            '<div class="meta">'
            f"Sağlayıcı: <strong>{html.escape(str(report.get('provider', '?')))}</strong> | "
            f"Fotoğraf: {summary.get('total_photos', 0)} | "
            f"OK: {summary.get('ok', 0)} | "
            f"WARN: {summary.get('warn', 0)} | "
            f"FAIL: {summary.get('fail', 0)} | "
            f"Benzerlik uyarısı: {summary.get('warnings', 0)}"
            "</div>"
        )
    else:
        parts.append('<div class="meta">Yalnız şema kontrolü (InsightFace çalıştırılmadı).</div>')

    if schema_errors:
        parts.append('<div class="error-box"><strong>Şema Hataları</strong><ul>')
        for err in schema_errors:
            parts.append(f"<li>{html.escape(err)}</li>")
        parts.append("</ul></div>")

    cast_files = sorted(cast_root.glob("*/cast.json")) if cast_root.exists() else []
    for cast_file in cast_files:
        yapim = cast_file.parent.name
        try:
            data = json.loads(cast_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            parts.append(
                f'<section class="production"><h2>{html.escape(yapim)}</h2>'
                f'<div class="error-box">cast.json okunamadı: {html.escape(str(exc))}</div></section>'
            )
            continue
        if not isinstance(data, dict):
            continue

        baslik = str(data.get("baslik", yapim))
        yil = str(data.get("yil", ""))
        youtube_id = str(data.get("youtube_id", ""))
        klipler = data.get("klipler") if isinstance(data.get("klipler"), dict) else {}
        dev_clips = ", ".join(str(x) for x in klipler.get("dev", [])) or "-"
        test_clips = ", ".join(str(x) for x in klipler.get("test", [])) or "-"

        parts.append('<section class="production">')
        parts.append(f"<h2>{html.escape(baslik)} ({html.escape(yil)})</h2>")
        parts.append(
            '<div class="prod-meta">'
            f"Klasör: <code>{html.escape(yapim)}</code> | "
            f"YouTube: <code>{html.escape(youtube_id)}</code> | "
            f"dev: {html.escape(dev_clips)} | test: {html.escape(test_clips)}"
            "</div>"
        )

        prod_rep = productions_report.get(yapim, {})
        rep_chars = prod_rep.get("characters", []) if isinstance(prod_rep, dict) else []
        rep_by_idx = list(rep_chars)

        parts.append('<div class="grid">')
        karakterler = [
            c for c in (data.get("karakterler") if isinstance(data.get("karakterler"), list) else [])
            if isinstance(c, dict)
        ]
        for idx, char in enumerate(karakterler):
            ad = str(char.get("ad", ""))
            oyuncu = char.get("oyuncu")
            oyuncu_txt = str(oyuncu) if oyuncu else "Bilinmiyor"
            hitaplar = char.get("hitaplar") if isinstance(char.get("hitaplar"), list) else []
            gorunum = str(char.get("gorunum", ""))
            foto_yok = bool(char.get("foto_yok", False))
            fotolar = char.get("fotolar") if isinstance(char.get("fotolar"), list) else []
            kaynak = char.get("kaynak") if isinstance(char.get("kaynak"), list) else []

            char_rep = rep_by_idx[idx] if idx < len(rep_by_idx) and rep_by_idx[idx].get("ad") == ad else None
            photo_rep_map = {
                p.get("file"): p for p in (char_rep or {}).get("photos", []) if isinstance(p, dict)
            }

            parts.append('<div class="card">')
            parts.append('<div class="card-head"><div>')
            parts.append(f'<div class="char-name">{html.escape(ad)}</div>')
            parts.append(f'<div class="actor-name">Oyuncu: {html.escape(oyuncu_txt)}</div>')
            parts.append("</div>")
            if foto_yok:
                parts.append(_badge_html("foto_yok", "muted"))
            parts.append("</div>")

            hitap_txt = ", ".join(str(x) for x in hitaplar) if hitaplar else "-"
            parts.append(f'<div class="field"><strong>Hitaplar:</strong> {html.escape(hitap_txt)}</div>')
            parts.append(f'<div class="field"><strong>Görünüm:</strong> {html.escape(gorunum or "-")}</div>')

            if not foto_yok:
                parts.append('<div class="photos">')
                for fname in fotolar:
                    if not isinstance(fname, str):
                        continue
                    rel_src = html.escape(f"{yapim}/{fname}", quote=True)
                    parts.append('<div class="photo-box">')
                    parts.append(f'<img src="{rel_src}" alt="{html.escape(ad + " - " + fname, quote=True)}">')
                    parts.append(f'<div class="photo-name">{html.escape(fname)}</div>')
                    prep = photo_rep_map.get(fname)
                    if prep:
                        status = str(prep.get("status", "fail"))
                        badge_cls = status if status in ("ok", "warn", "fail") else "muted"
                        parts.append(_badge_html(status.upper(), badge_cls))
                        det_s = prep.get("det_score")
                        fsize = prep.get("face_size")
                        nfaces = prep.get("num_faces", 0)
                        det_txt = f"{det_s:.3f}" if isinstance(det_s, (int, float)) else "-"
                        fsize_txt = f"{fsize[0]}x{fsize[1]}" if isinstance(fsize, list) and len(fsize) == 2 else "-"
                        parts.append(
                            f"<div>yüz: {nfaces} | skor: {det_txt}<br>boyut: {fsize_txt}</div>"
                        )
                        issues = prep.get("issues") or []
                        if issues:
                            parts.append(
                                '<div class="photo-issues">'
                                + html.escape("; ".join(str(x) for x in issues))
                                + "</div>"
                            )
                    parts.append("</div>")
                parts.append("</div>")

            if char_rep:
                sim_bits: list[str] = []
                if char_rep.get("intra_min_sim") is not None:
                    sim_bits.append(
                        f"Kişi içi min/ort: {char_rep['intra_min_sim']:.3f} / {char_rep['intra_mean_sim']:.3f}"
                    )
                if char_rep.get("inter_max_sim") is not None:
                    sim_bits.append(
                        f"En yakın karakter: {char_rep['inter_nearest_char']} ({char_rep['inter_max_sim']:.3f})"
                    )
                if sim_bits:
                    parts.append(
                        f'<div class="field">{html.escape(" | ".join(sim_bits))}</div>'
                    )
                for w in char_rep.get("warnings") or []:
                    parts.append(f'<div class="warn-box">{html.escape(str(w))}</div>')

            if kaynak:
                parts.append('<div class="field"><strong>Kaynak:</strong><ul class="sources">')
                for src in kaynak:
                    if isinstance(src, str):
                        parts.append(f"<li>{_format_source_item(src)}</li>")
                parts.append("</ul></div>")

            parts.append("</div>")
        parts.append("</div>")

        kaynaklar = data.get("kaynaklar") if isinstance(data.get("kaynaklar"), list) else []
        if kaynaklar:
            parts.append('<div class="field" style="margin-top:12px"><strong>Yapım Kaynakları:</strong><ul class="sources">')
            for src in kaynaklar:
                if isinstance(src, str):
                    parts.append(f"<li>{_format_source_item(src)}</li>")
            parts.append("</ul></div>")

        parts.append("</section>")

    parts.extend(["</body>", "</html>", ""])
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text("\n".join(parts), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kadro şema ve InsightFace yüz ön kontrolü")
    parser.add_argument("--cast-dir", type=Path, default=Path("data/cast"))
    parser.add_argument("--schema-only", action="store_true")
    parser.add_argument("--report", type=Path, default=Path("data/cast/face_check_report.json"))
    parser.add_argument("--html", type=Path, default=None)
    args = parser.parse_args(argv)

    schema_errors = validate_cast_dir(args.cast_dir)
    if schema_errors:
        print(f"Şema hataları ({len(schema_errors)}):", file=sys.stderr)
        for err in schema_errors:
            print(f"  - {err}", file=sys.stderr)
    else:
        print("Şema kontrolü OK.")

    report: dict[str, Any] | None = None
    if not args.schema_only:
        report = check_faces(args.cast_dir)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        summary = report["summary"]
        print(
            f"Yüz kontrolü ({report['provider']}): "
            f"{summary['total_photos']} foto | OK={summary['ok']} "
            f"WARN={summary['warn']} FAIL={summary['fail']} "
            f"uyarı={summary['warnings']} -> {args.report}"
        )

    if args.html is not None:
        render_html(args.cast_dir, report, args.html, schema_errors=schema_errors)
        print(f"HTML kontrol sayfası yazıldı -> {args.html}")

    has_fail = report is not None and report["summary"]["fail"] > 0
    return 1 if (schema_errors or has_fail) else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Altın veri etiketleme (#18, #19, #20): Excel çalışma kitabı üretici, doğrulayıcı ve JSON dönüştürücü.

openpyxl yalnızca Excel okuma/yazma işlevlerinde (lazy import) yüklenir;
zaman ayrıştırma, doğrulama ve veri modelleri openpyxl'siz ortamlarda (.venv) çalışır.
"""
from __future__ import annotations

import datetime
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tvacc.audio_events import MAX_GAP_S, MIN_EVENT_S, WHITELIST
from tvacc.gaps import MAX_DESC_SYL, capacity, count_syllables, video_duration

GUIDELINE_VERSION = "v1.0"
EMPTY_MARK = "(boş)"
HALLUCINATION_NOTE = "whisper_halusinasyonu"
PREFILL_FILL_COLOR = "FFF9C4"  # S3 ön-doldurması vurgusu (açık sarı)
SILVER_FILL_COLOR = "E3F2FD"  # VLM gümüş ön-doldurması vurgusu (açık mavi)
DEFAULT_SILVER_MODEL = "gemini-3.1-pro-preview"
OVER_LIMIT_FILL_COLOR = "FFCDD2"
OVER_LIMIT_FONT_COLOR = "B71C1C"

DEFAULT_INTERIM_DIR = Path("data/interim")
DEFAULT_CAST_ROOT = Path("data/cast")
DEFAULT_SPLITS_PATH = Path("data/annotations/splits.json")
DEFAULT_WORKBOOK_DIR = Path("data/annotations/workbooks")
DEFAULT_OUT_DIR = Path("data/annotations")
DEFAULT_S3_REF_PATHS = (
    Path("data/annotations/s3_referans_faruk.xlsx"),
    Path("data/annotations/s3_referans_ondeneme_faruk.xlsx"),
)

SHEET_GUIDE = "Yönerge & Kadro"
SHEET_TRANSCRIPT = "Transkript & Konuşmacı"
SHEET_AD = "AD & Boşluk Karakterleri"
SHEET_SOUNDS = "Ses Olayları"

SPECIAL_CODES_FIXED = ("DisSes", "Kalabalik", "Belirsiz")
SPECIAL_CODES_DROPDOWN = (
    "KadroDisi_1",
    "KadroDisi_2",
    "KadroDisi_3",
    "DisSes",
    "Kalabalik",
    "Belirsiz",
)
SPECIAL_CODE_DESCRIPTIONS = (
    ("KadroDisi_1", "cast.json dışında klipte geçen 1. kişi (aşağıdaki tabloya kısa görsel tanım yazın)"),
    ("KadroDisi_2", "cast.json dışında klipte geçen 2. kişi (daha fazla kişi için KadroDisi_3, KadroDisi_4...)"),
    ("KadroDisi_3", "cast.json dışında klipte geçen 3. kişi"),
    ("DisSes", "Ekranda görünmeyen ve kadrodaki bir karakterle eşleşmeyen konuşmacı (radyo/TV/dış ses)"),
    ("Kalabalik", "Bireyselleştirilemeyen grup konuşması veya topluluk"),
    ("Belirsiz", "Görüntü veya ses kesin ayırt edilemiyorsa (Not alanına gerekçe yazın)"),
)

KADRO_DISI_RE = re.compile(r"^KadroDisi_[1-9]\d*$")
DIGER_LABEL_RE = re.compile(r"^diger:[^\s].*$")
_MM_SS_RE = re.compile(r"^(\d+):([0-5]\d(?:\.\d+)?)$")
_HH_MM_SS_RE = re.compile(r"^(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)$")

GORUNUYOR_VALUES = ("evet", "hayir", "kismi")
EVET_HAYIR_VALUES = ("evet", "hayir")
ONEM_VALUES = ("yuksek", "orta", "dusuk")
WHITELIST_LABELS = tuple(WHITELIST.keys())

_LOWER_VOWELS = "aeıioöuüâîû"
_UPPER_VOWELS = "AEIİOÖUÜÂÎÛ"

SOUND_BLANK_ROWS = 40
KADRO_DISI_BLANK_ROWS = 10
TIME_EPS = 1e-6
START_TOL_S = 0.5
END_TOL_S = 1.0
REF_TIME_WARN_S = 0.2

TRANSCRIPT_HEADERS = [
    "Segment",
    "Başlangıç (filmde)",
    "Bitiş (filmde)",
    "Video (YouTube)",
    "Whisper metni",
    "Altın metin",
    "Halüsinasyon",
    "Konuşmacı",
    "Muhatap",
    "Görünüyor",
    "Not",
]
AD_HEADERS = [
    "Boşluk",
    "Başlangıç (filmde)",
    "Bitiş (filmde)",
    "Süre (sn)",
    "Hece sınırı",
    "Hece (canlı)",
    "Video (YouTube)",
    "Referans betimleme",
    "Görünen karakterler",
    "Odak karakterler",
    "Not",
]
SOUNDS_HEADERS = [
    "Başlangıç (filmde)",
    "Bitiş (filmde)",
    "Etiket",
    "Konuşma ile çakışıyor",
    "Önem",
    "Not",
]


@dataclass(frozen=True)
class Issue:
    sheet: str
    row: int | None
    field: str
    message: str
    severity: str = "error"  # "error" | "warning"

    def format(self) -> str:
        loc = self.sheet if self.row is None else f"{self.sheet} satır {self.row}"
        return f"[{self.severity.upper()}] {loc} ({self.field}): {self.message}"


@dataclass
class ValidationReport:
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def add_error(self, sheet: str, row: int | None, field_name: str, message: str) -> None:
        self.errors.append(Issue(sheet, row, field_name, message, "error"))

    def add_warning(self, sheet: str, row: int | None, field_name: str, message: str) -> None:
        self.warnings.append(Issue(sheet, row, field_name, message, "warning"))


# ---------------------------------------------------------------------------
# Klip, kadro, zaman ve S3 yardımcıları
# ---------------------------------------------------------------------------


def parse_clip(clip: str) -> tuple[str, str, int]:
    """'{yapim}_{video_id}_{ofset_sn}' biçimindeki klip adından (yapim, video_id, ofset_sn) döndürür."""
    parts = clip.strip().rsplit("_", 2)
    if len(parts) != 3 or not parts[0] or not parts[1]:
        raise ValueError(f"Beklenmeyen klip adı biçimi: {clip!r}")
    offset = int(parts[2])
    if offset < 0:
        raise ValueError(f"Negatif klip ofseti: {clip!r}")
    return parts[0], parts[1], offset


def youtube_url(video_id: str, abs_start: float) -> str:
    """3 sn bağlam paylı YouTube bağlantısı (s3_referans_sablon.py kuralı)."""
    yt_sec = max(0, int(round(abs_start, 1)) - 3)
    return f"https://www.youtube.com/watch?v={video_id}&t={yt_sec}s"


def format_film_time(sec: float) -> str:
    """Film zamanını <3600 sn için DD:ss.o, >=3600 sn için SS:DD:ss.o biçiminde yazar."""
    val = float(sec)
    if val < 0:
        raise ValueError(f"Negatif film zamanı: {sec!r}")
    total = round(val, 1)  # önce yuvarla: 59.96 -> 01:00.0, 3599.96 -> 01:00:00.0
    if total < 3600:
        m, s = divmod(total, 60)
        return f"{int(m):02d}:{s:04.1f}"
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:04.1f}"


def parse_film_time(val: Any) -> float:
    """DD:ss(.o), SS:DD:ss(.o) veya Excel datetime.time değerini saniyeye çevirir."""
    if val is None:
        raise ValueError("Boş zaman değeri")
    if isinstance(val, bool) or isinstance(val, (int, float)):
        raise ValueError(
            f"Belirsiz çıplak sayısal zaman değeri: {val!r} (DD:ss.o veya SS:DD:ss.o biçiminde girin)"
        )
    if isinstance(val, datetime.datetime):
        return val.hour * 3600 + val.minute * 60 + val.second + val.microsecond / 1_000_000
    if isinstance(val, datetime.time):
        return val.hour * 3600 + val.minute * 60 + val.second + val.microsecond / 1_000_000
    if isinstance(val, datetime.timedelta):
        return val.total_seconds()
    if not isinstance(val, str):
        raise ValueError(f"Desteklenmeyen zaman değeri tipi: {type(val).__name__} ({val!r})")

    text = val.strip().replace(",", ".")
    if not text:
        raise ValueError("Boş zaman değeri")
    m_hh = _HH_MM_SS_RE.match(text)
    if m_hh:
        return int(m_hh.group(1)) * 3600 + int(m_hh.group(2)) * 60 + float(m_hh.group(3))
    m_mm = _MM_SS_RE.match(text)
    if m_mm:
        return int(m_mm.group(1)) * 60 + float(m_mm.group(2))
    raise ValueError(
        f"Geçersiz film zamanı biçimi: {val!r} (beklenen: DD:ss, DD:ss.o, SS:DD:ss veya SS:DD:ss.o)"
    )


def excel_syllable_formula(cell_ref: str) -> str:
    """11 Türkçe ünlü (küçük/büyük) için locale-bağımsız iç içe SUBSTITUTE hece sayım formülü."""
    expr = cell_ref
    for ch in _LOWER_VOWELS + _UPPER_VOWELS:
        expr = f'SUBSTITUTE({expr},"{ch}","")'
    return f'=IF(OR(TRIM({cell_ref})="",TRIM({cell_ref})="{EMPTY_MARK}"),0,LEN({cell_ref})-LEN({expr}))'


def load_cast_entries(show: str, cast_root: Path = DEFAULT_CAST_ROOT) -> list[dict[str, Any]]:
    cast_path = Path(cast_root) / show / "cast.json"
    data = json.loads(cast_path.read_text(encoding="utf-8"))
    return list(data.get("karakterler", []))


def load_cast_names(show: str, cast_root: Path = DEFAULT_CAST_ROOT) -> list[str]:
    return [str(entry["ad"]).strip() for entry in load_cast_entries(show, cast_root)]


def load_splits(splits_path: Path = DEFAULT_SPLITS_PATH) -> dict[str, list[str]]:
    raw = json.loads(Path(splits_path).read_text(encoding="utf-8"))
    return {k: list(v) for k, v in raw.items() if isinstance(v, list)}


def find_clip_split(clip: str, splits_path: Path = DEFAULT_SPLITS_PATH) -> str | None:
    path = Path(splits_path)
    if not path.exists():
        return None
    for split_name, clips in load_splits(path).items():
        if clip in clips:
            return split_name
    return None


def _load_clip_inputs(
    clip: str,
    interim_dir: Path = DEFAULT_INTERIM_DIR,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], float]:
    base = Path(interim_dir)
    transcript = json.loads((base / f"{clip}.json").read_text(encoding="utf-8"))
    segments = list(transcript.get("segments", []))
    gaps = list(json.loads((base / f"{clip}.gaps.json").read_text(encoding="utf-8")))
    fallback_dur = max(
        [float(s["end"]) for s in segments] + [float(g["end"]) for g in gaps],
        default=0.0,
    )
    mp4 = base / f"{clip}.mp4"
    dur = fallback_dur
    if mp4.exists():
        try:
            dur = video_duration(mp4)
        except Exception:
            dur = fallback_dur
    return segments, gaps, dur


def _clean_text(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _none_if_empty(val: Any) -> str | None:
    text = _clean_text(val)
    return text or None


def _split_names(val: Any) -> list[str]:
    text = _clean_text(val)
    if not text:
        return []
    return [part.strip() for part in text.split(",") if part.strip()]


def _dedupe_preserve(items: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _is_valid_character(name: str, cast_set: set[str]) -> bool:
    return name in cast_set or name in SPECIAL_CODES_FIXED or bool(KADRO_DISI_RE.match(name))


def _norm_evet_hayir(val: Any) -> bool | None:
    if isinstance(val, bool):
        return val
    text = _clean_text(val).lower()
    if text == "evet":
        return True
    if text == "hayir":
        return False
    return None


def _parse_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float) and val.is_integer():
        return int(val)
    text = _clean_text(val)
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def load_s3_references(
    paths: Sequence[Path] | None = None,
) -> dict[tuple[str, int], dict[str, str]]:
    """S3 referans Excel dosyalarından dolu (clip, gap_id) -> {'text', 'not'} eşlemesini yükler."""
    ref_paths = DEFAULT_S3_REF_PATHS if paths is None else paths
    existing = [Path(p) for p in ref_paths if Path(p).exists()]
    if not existing:
        return {}
    from openpyxl import load_workbook

    refs: dict[tuple[str, int], dict[str, str]] = {}
    for path in existing:
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            if "Referans" not in wb.sheetnames:
                continue
            ws = wb["Referans"]
            rows = ws.iter_rows(values_only=True)
            header_row = next(rows, None)
            if not header_row:
                continue
            header = [_clean_text(h) for h in header_row]
            if not {"Klip", "Boşluk", "Referans betimleme"}.issubset(header):
                continue
            i_clip = header.index("Klip")
            i_gap = header.index("Boşluk")
            i_text = header.index("Referans betimleme")
            i_note = header.index("Not") if "Not" in header else None
            for row in rows:
                if row is None or len(row) <= max(i_clip, i_gap, i_text):
                    continue
                clip = _clean_text(row[i_clip])
                gap_id = _parse_int(row[i_gap])
                text = _clean_text(row[i_text])
                if not clip or gap_id is None or not text:
                    continue
                note = _clean_text(row[i_note]) if i_note is not None and i_note < len(row) else ""
                refs[(clip, gap_id)] = {"text": text, "not": note}
        finally:
            wb.close()
    return refs


# ---------------------------------------------------------------------------
# Excel çalışma kitabı üretimi (export)
# ---------------------------------------------------------------------------


def _build_guide_lines(prefilled_count: int) -> list[str]:
    return [
        f"Altın Veri Etiketleme Çalışma Kitabı — Kılavuz {GUIDELINE_VERSION} (docs/etiketleme_kilavuzu.md)",
        "1. Zaman ekseni: Bu çalışma kitabındaki tüm zamanlar filmdeki saattir (DD:ss.o, 1 saatten uzunlarda SS:DD:ss.o). "
        "İçe aktarımda (import) otomatik olarak klip içi saniyeye çevrilir.",
        "2. Zaman hücresi biçimi: Başlangıç/Bitiş sütunları metin (@) biçimindedir; DD:ss.o biçiminde yazın (ör. 15:05.2).",
        "3. Sarı vurgulanan hücreler (Referans betimleme): Önceki S3 referans oturumundan ön-doldurulan metinlerdir "
        f"(bu klipte {prefilled_count} boşluk). Lütfen cast.json kanonik karakter adlarına hizalayın ve hece sınırını kontrol edin.",
        "4. Transkript & Konuşmacı: Altın metin başta Whisper metninin kopyasıdır, hataları düzeltin. "
        "Whisper uydurma satırıysa Halüsinasyon='evet' seçin (Konuşmacı/Görünüyor boş kalabilir; import sırasında Belirsiz/hayir/whisper_halusinasyonu işlenir).",
        f"5. AD & Boşluk Karakterleri: Şimdiki zaman, 3. tekil şahıs, nesnel dil. Hece (canlı) > Hece sınırı ise kırmızı vurgulanır "
        f"(üst sınır {MAX_DESC_SYL} hece). Kayda değer eylem yoksa tam olarak {EMPTY_MARK} yazın.",
        "6. Karakter adları: Kanonik cast.json adlarını birebir kullanın; birden çok adı virgülle ayırın. "
        "Odak karakterler, Görünen karakterler listesinin alt kümesi olmalıdır.",
        f"7. Ses Olayları: AST ön-tespiti yanlılığı önlemek için bilerek BOŞ bırakılmıştır. Süre >= {MIN_EVENT_S} sn; "
        f"aynı etiketli iki olay arası <= {MAX_GAP_S} sn ise birleştirin. Liste dışı önemli ses için diger:<kısa_ad> (küçük harf, boşluksuz) yazın.",
        "8. Belirsiz veya KadroDisi_N kullandığınız her yerde gerekçe/görsel tanım yazın (KadroDisi Notları tablosu veya satır Not sütunu).",
    ]


def export_workbook(
    clip: str,
    out_path: Path | None = None,
    *,
    interim_dir: Path = DEFAULT_INTERIM_DIR,
    cast_root: Path = DEFAULT_CAST_ROOT,
    splits_path: Path = DEFAULT_SPLITS_PATH,
    s3_refs: dict[tuple[str, int], dict[str, str]] | None = None,
    s3_ref_paths: Sequence[Path] | None = None,
    overwrite: bool = False,
) -> Path:
    """Klip için 4 sekmeli altın veri etiketleme Excel çalışma kitabı üretir."""
    from openpyxl import Workbook
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    show, video_id, offset = parse_clip(clip)
    target = Path(out_path) if out_path is not None else DEFAULT_WORKBOOK_DIR / f"{clip}.gold.xlsx"
    if target.exists() and not overwrite:
        raise FileExistsError(f"Dosya zaten var (üzerine yazmak için --overwrite): {target}")

    segments, gaps, clip_dur = _load_clip_inputs(clip, interim_dir)
    cast_entries = load_cast_entries(show, cast_root)
    split_name = find_clip_split(clip, splits_path) or "bilinmiyor"
    refs = load_s3_references(s3_ref_paths) if s3_refs is None else s3_refs
    prefilled_count = sum(1 for g in gaps if (clip, int(g["id"])) in refs)

    wb = Workbook()
    header_font = Font(name="Calibri", size=11, bold=True)
    section_font = Font(name="Calibri", size=11, bold=True, color="1A237E")
    data_font = Font(name="Calibri", size=11)
    link_font = Font(name="Calibri", size=11, color="FF0000FF", underline="single")
    header_fill = PatternFill(start_color="E8EAF6", end_color="E8EAF6", fill_type="solid")
    prefill_fill = PatternFill(start_color=PREFILL_FILL_COLOR, end_color=PREFILL_FILL_COLOR, fill_type="solid")
    over_fill = PatternFill(start_color=OVER_LIMIT_FILL_COLOR, end_color=OVER_LIMIT_FILL_COLOR, fill_type="solid")
    over_font = Font(name="Calibri", size=11, bold=True, color=OVER_LIMIT_FONT_COLOR)
    wrap_top = Alignment(vertical="top", wrap_text=True)

    # ------------------------------------------------------------------
    # Sekme 1: Yönerge & Kadro
    # ------------------------------------------------------------------
    ws_g = wb.active
    ws_g.title = SHEET_GUIDE
    r = 1
    for idx, line in enumerate(_build_guide_lines(prefilled_count)):
        ws_g.cell(r, 1, line).alignment = wrap_top
        ws_g.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
        ws_g.cell(r, 1).font = section_font if idx == 0 else data_font
        ws_g.row_dimensions[r].height = 30.0 if idx in (1, 3, 4, 5, 7) else 22.0
        r += 1

    r += 1
    ws_g.cell(r, 1, "Klip Bilgileri").font = section_font
    r += 1
    clip_yt = youtube_url(video_id, offset)
    meta_rows = [
        ("Klip", clip),
        ("Küme", split_name),
        ("Film aralığı", f"{format_film_time(offset)} - {format_film_time(offset + clip_dur)}"),
        ("YouTube", clip_yt),
        ("Ofset (sn)", offset),
        ("Klip süresi (sn)", round(clip_dur, 1)),
        ("Kılavuz sürümü", GUIDELINE_VERSION),
        ("Segment sayısı", len(segments)),
        ("Boşluk sayısı", len(gaps)),
        ("S3 ön-doldurulan", prefilled_count),
    ]
    for label, value in meta_rows:
        ws_g.cell(r, 1, label).font = header_font
        c_val = ws_g.cell(r, 2, value)
        c_val.alignment = wrap_top
        if label == "YouTube":
            c_val.hyperlink = value
            c_val.font = link_font
        else:
            c_val.font = data_font
        r += 1

    r += 1
    ws_g.cell(r, 1, "Kanonik Kadro (cast.json) ve Özel Kodlar").font = section_font
    r += 1
    for col_i, h in enumerate(("Ad (Kanonik)", "Tür / Oyuncu", "Hitaplar", "Görünüm"), start=1):
        c = ws_g.cell(r, col_i, h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = wrap_top
    r += 1
    valid_list_start = r
    for entry in cast_entries:
        ws_g.cell(r, 1, str(entry["ad"]).strip()).font = data_font
        ws_g.cell(r, 2, f"Kadro · {entry.get('oyuncu') or '-'}").font = data_font
        hitaplar = ", ".join(str(x) for x in entry.get("hitaplar", []))
        ws_g.cell(r, 3, hitaplar).font = data_font
        ws_g.cell(r, 4, str(entry.get("gorunum") or "")).font = data_font
        for col_i in range(1, 5):
            ws_g.cell(r, col_i).alignment = wrap_top
        r += 1
    for code, desc in SPECIAL_CODE_DESCRIPTIONS:
        ws_g.cell(r, 1, code).font = data_font
        ws_g.cell(r, 2, "Özel kod").font = data_font
        ws_g.cell(r, 3, "").font = data_font
        ws_g.cell(r, 4, desc).font = data_font
        for col_i in range(1, 5):
            ws_g.cell(r, col_i).alignment = wrap_top
        r += 1
    valid_list_end = r - 1
    speaker_formula = f"'{SHEET_GUIDE}'!$A${valid_list_start}:$A${valid_list_end}"

    r += 1
    ws_g.cell(r, 1, "KadroDisi Notları").font = section_font
    r += 1
    for col_i, h in enumerate(("Kod", "Açıklama"), start=1):
        c = ws_g.cell(r, col_i, h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = wrap_top
    r += 1
    for _ in range(KADRO_DISI_BLANK_ROWS):
        ws_g.cell(r, 1, None).number_format = "@"
        ws_g.cell(r, 1).alignment = wrap_top
        ws_g.cell(r, 2, None).alignment = wrap_top
        ws_g.row_dimensions[r].height = 20.0
        r += 1

    for col_letter, width in (("A", 24.0), ("B", 34.0), ("C", 28.0), ("D", 72.0)):
        ws_g.column_dimensions[col_letter].width = width
    ws_g.freeze_panes = "A2"
    ws_g.sheet_view.tabSelected = False

    # ------------------------------------------------------------------
    # Sekme 2: Transkript & Konuşmacı
    # ------------------------------------------------------------------
    ws_t = wb.create_sheet(SHEET_TRANSCRIPT)
    ws_t.append(TRANSCRIPT_HEADERS)
    for cell in ws_t[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = wrap_top

    for idx, seg in enumerate(segments):
        row_idx = idx + 2
        abs_start = offset + float(seg["start"])
        abs_end = offset + float(seg["end"])
        whisper_text = str(seg.get("text", "")).strip()
        yt = youtube_url(video_id, abs_start)
        row_vals = [
            idx,
            format_film_time(abs_start),
            format_film_time(abs_end),
            yt,
            whisper_text,
            whisper_text,
            "hayir",
            None,
            None,
            None,
            None,
        ]
        ws_t.append(row_vals)
        ws_t.row_dimensions[row_idx].height = 36.0
        for col_i in range(1, len(TRANSCRIPT_HEADERS) + 1):
            c = ws_t.cell(row_idx, col_i)
            c.alignment = wrap_top
            if col_i in (2, 3):
                c.number_format = "@"
            if col_i == 4:
                c.hyperlink = yt
                c.font = link_font
            else:
                c.font = data_font

    if segments:
        last_t = len(segments) + 1
        dv_hal = DataValidation(type="list", formula1='"hayir,evet"', allow_blank=True)
        ws_t.add_data_validation(dv_hal)
        dv_hal.add(f"G2:G{last_t}")

        dv_spk = DataValidation(type="list", formula1=speaker_formula, allow_blank=True, errorStyle="warning")
        ws_t.add_data_validation(dv_spk)
        dv_spk.add(f"H2:I{last_t}")

        dv_vis = DataValidation(type="list", formula1='"evet,hayir,kismi"', allow_blank=True)
        ws_t.add_data_validation(dv_vis)
        dv_vis.add(f"J2:J{last_t}")

    t_widths = (10, 16, 16, 38, 42, 42, 13, 18, 18, 12, 30)
    for col_i, w in enumerate(t_widths, start=1):
        ws_t.column_dimensions[get_column_letter(col_i)].width = float(w)
    ws_t.freeze_panes = "A2"

    # ------------------------------------------------------------------
    # Sekme 3: AD & Boşluk Karakterleri
    # ------------------------------------------------------------------
    ws_a = wb.create_sheet(SHEET_AD)
    ws_a.append(AD_HEADERS)
    for cell in ws_a[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = wrap_top

    for i, g in enumerate(gaps):
        row_idx = i + 2
        gid = int(g["id"])
        abs_start = offset + float(g["start"])
        abs_end = offset + float(g["end"])
        duration = float(g["duration"])
        max_syl = capacity(duration, "eleven", fast=True)
        yt = youtube_url(video_id, abs_start)
        ref = refs.get((clip, gid))
        ref_text = ref["text"] if ref else None
        ref_note = (ref["not"] or None) if ref else None
        row_vals = [
            gid,
            format_film_time(abs_start),
            format_film_time(abs_end),
            round(duration, 1),
            max_syl,
            excel_syllable_formula(f"H{row_idx}"),
            yt,
            ref_text,
            None,
            None,
            ref_note,
        ]
        ws_a.append(row_vals)
        ws_a.row_dimensions[row_idx].height = 52.0
        for col_i in range(1, len(AD_HEADERS) + 1):
            c = ws_a.cell(row_idx, col_i)
            c.alignment = wrap_top
            if col_i in (2, 3):
                c.number_format = "@"
            if col_i == 7:
                c.hyperlink = yt
                c.font = link_font
            else:
                c.font = data_font
            if col_i == 8 and ref is not None:
                c.fill = prefill_fill

    if gaps:
        last_a = len(gaps) + 1
        ws_a.conditional_formatting.add(
            f"F2:F{last_a}",
            FormulaRule(
                formula=["AND(ISNUMBER(F2),F2>E2)"],
                fill=over_fill,
                font=over_font,
            ),
        )

    a_widths = (9, 16, 16, 10, 11, 12, 38, 56, 26, 24, 30)
    for col_i, w in enumerate(a_widths, start=1):
        ws_a.column_dimensions[get_column_letter(col_i)].width = float(w)
    ws_a.freeze_panes = "A2"
    ws_a.sheet_view.tabSelected = False

    # ------------------------------------------------------------------
    # Sekme 4: Ses Olayları (AST ön-tespiti YOK — tamamen boş veri satırları)
    # ------------------------------------------------------------------
    ws_s = wb.create_sheet(SHEET_SOUNDS)
    ws_s.cell(1, 1, "Klip").font = header_font
    ws_s.cell(1, 2, clip).font = data_font
    ws_s.cell(1, 3, "Film aralığı").font = header_font
    ws_s.cell(1, 4, f"{format_film_time(offset)} - {format_film_time(offset + clip_dur)}").font = data_font

    ws_s.cell(2, 1, "Video (YouTube)").font = header_font
    c_slink = ws_s.cell(2, 2, clip_yt)
    c_slink.hyperlink = clip_yt
    c_slink.font = link_font
    ws_s.cell(2, 3, "Kural").font = header_font
    c_srule = ws_s.cell(
        2,
        4,
        f"Süre >= {MIN_EVENT_S} sn; aynı etiket <= {MAX_GAP_S} sn arayla birleştirilir; liste dışı: diger:<kısa_ad>",
    )
    c_srule.font = data_font
    c_srule.alignment = wrap_top
    ws_s.merge_cells(start_row=2, start_column=4, end_row=2, end_column=6)
    ws_s.row_dimensions[2].height = 28.0

    header_row = 4
    for col_i, h in enumerate(SOUNDS_HEADERS, start=1):
        c = ws_s.cell(header_row, col_i, h)
        c.font = header_font
        c.fill = header_fill
        c.alignment = wrap_top

    first_sound_row = header_row + 1
    last_sound_row = first_sound_row + SOUND_BLANK_ROWS - 1
    for row_idx in range(first_sound_row, last_sound_row + 1):
        ws_s.row_dimensions[row_idx].height = 22.0
        for col_i in range(1, len(SOUNDS_HEADERS) + 1):
            c = ws_s.cell(row_idx, col_i, None)
            c.font = data_font
            c.alignment = wrap_top
            if col_i in (1, 2):
                c.number_format = "@"

    label_list = ",".join(WHITELIST_LABELS)
    dv_lbl = DataValidation(type="list", formula1=f'"{label_list}"', allow_blank=True, errorStyle="warning")
    ws_s.add_data_validation(dv_lbl)
    dv_lbl.add(f"C{first_sound_row}:C{last_sound_row}")

    dv_ovl = DataValidation(type="list", formula1='"evet,hayir"', allow_blank=True)
    ws_s.add_data_validation(dv_ovl)
    dv_ovl.add(f"D{first_sound_row}:D{last_sound_row}")

    dv_imp = DataValidation(type="list", formula1='"yuksek,orta,dusuk"', allow_blank=True)
    ws_s.add_data_validation(dv_imp)
    dv_imp.add(f"E{first_sound_row}:E{last_sound_row}")

    s_widths = (18, 18, 24, 22, 12, 40)
    for col_i, w in enumerate(s_widths, start=1):
        ws_s.column_dimensions[get_column_letter(col_i)].width = float(w)
    ws_s.freeze_panes = f"A{first_sound_row}"
    ws_s.sheet_view.tabSelected = False

    # Excel açılışında aktif sekme: Transkript & Konuşmacı
    ws_t.sheet_view.tabSelected = True
    wb.active = wb.sheetnames.index(SHEET_TRANSCRIPT)

    target.parent.mkdir(parents=True, exist_ok=True)
    wb.save(target)
    return target


def _is_silver_cell(cell: Any) -> bool:
    """Hücre dolgusu SILVER_FILL_COLOR (E3F2FD) ise True döndürür."""
    if cell is None:
        return False
    fill = getattr(cell, "fill", None)
    if fill is None or not getattr(fill, "fill_type", None):
        return False
    for attr in ("fgColor", "start_color"):
        color = getattr(fill, attr, None)
        rgb = getattr(color, "rgb", None) if color is not None else None
        if isinstance(rgb, str) and rgb.upper().endswith(SILVER_FILL_COLOR):
            return True
    return False


def _dv_touches_cols(dv: Any, target_cols: set[int]) -> bool:
    sqref = getattr(dv, "sqref", None)
    if sqref is None:
        return False
    ranges = getattr(sqref, "ranges", None) or ()
    for rng in ranges:
        if rng.min_col is None or rng.max_col is None:
            continue
        if any(rng.min_col <= col <= rng.max_col for col in target_cols):
            return True
    return False


def restore_workbook_validations(wb: Any) -> None:
    """Transkript & Konuşmacı ve Ses Olayları açılır listelerini dinamik yeniden kurar.

    Excel'in x14 uzantısıyla kaydettiği cross-sheet DataValidation kuralları openpyxl
    tarafından yüklendiğinde düşer; kaydetmeden önce bu işlev çağrılmalıdır.
    """
    from openpyxl.worksheet.datavalidation import DataValidation

    speaker_formula = None
    if SHEET_GUIDE in wb.sheetnames:
        ws_g = wb[SHEET_GUIDE]
        valid_start = None
        valid_end = None
        for r in range(1, ws_g.max_row + 1):
            val = _clean_text(ws_g.cell(r, 1).value)
            if val == "Ad (Kanonik)":
                valid_start = r + 1
                continue
            if valid_start is not None:
                if not val or val == "KadroDisi Notları":
                    valid_end = r - 1
                    break
        if valid_start is not None and valid_end is None:
            valid_end = ws_g.max_row
        if valid_start is not None and valid_end is not None and valid_end >= valid_start:
            speaker_formula = f"'{SHEET_GUIDE}'!$A${valid_start}:$A${valid_end}"

    if SHEET_TRANSCRIPT in wb.sheetnames:
        ws_t = wb[SHEET_TRANSCRIPT]
        last_t = 0
        for r in range(2, ws_t.max_row + 1):
            if _parse_int(ws_t.cell(r, 1).value) is not None:
                last_t = r
        ws_t.data_validations.dataValidation = [
            dv for dv in ws_t.data_validations.dataValidation
            if not _dv_touches_cols(dv, {7, 8, 9, 10})
        ]
        if last_t >= 2:
            dv_hal = DataValidation(type="list", formula1='"hayir,evet"', allow_blank=True)
            ws_t.add_data_validation(dv_hal)
            dv_hal.add(f"G2:G{last_t}")

            if speaker_formula:
                dv_spk = DataValidation(
                    type="list", formula1=speaker_formula, allow_blank=True, errorStyle="warning"
                )
                ws_t.add_data_validation(dv_spk)
                dv_spk.add(f"H2:I{last_t}")

            dv_vis = DataValidation(type="list", formula1='"evet,hayir,kismi"', allow_blank=True)
            ws_t.add_data_validation(dv_vis)
            dv_vis.add(f"J2:J{last_t}")

    if SHEET_SOUNDS in wb.sheetnames:
        ws_s = wb[SHEET_SOUNDS]
        header_row = None
        for r in range(1, min(11, ws_s.max_row + 1)):
            if _clean_text(ws_s.cell(r, 1).value) == "Başlangıç (filmde)":
                header_row = r
                break
        if header_row is not None:
            first_sound_row = header_row + 1
            last_sound_row = max(ws_s.max_row, first_sound_row + SOUND_BLANK_ROWS - 1)
            ws_s.data_validations.dataValidation = [
                dv for dv in ws_s.data_validations.dataValidation
                if not _dv_touches_cols(dv, {3, 4, 5})
            ]
            label_list = ",".join(WHITELIST_LABELS)
            dv_lbl = DataValidation(
                type="list", formula1=f'"{label_list}"', allow_blank=True, errorStyle="warning"
            )
            ws_s.add_data_validation(dv_lbl)
            dv_lbl.add(f"C{first_sound_row}:C{last_sound_row}")

            dv_ovl = DataValidation(type="list", formula1='"evet,hayir"', allow_blank=True)
            ws_s.add_data_validation(dv_ovl)
            dv_ovl.add(f"D{first_sound_row}:D{last_sound_row}")

            dv_imp = DataValidation(type="list", formula1='"yuksek,orta,dusuk"', allow_blank=True)
            ws_s.add_data_validation(dv_imp)
            dv_imp.add(f"E{first_sound_row}:E{last_sound_row}")


# ---------------------------------------------------------------------------
# Excel okuma (read_workbook)
# ---------------------------------------------------------------------------


def _infer_clip_from_path(xlsx_path: Path) -> str:
    name = xlsx_path.name
    for suffix in (".gold.xlsx", ".xlsx"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return xlsx_path.stem


def _parse_offset_time(raw: Any, offset: int) -> tuple[float | None, str | None]:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, None
    try:
        return parse_film_time(raw) - offset, None
    except ValueError as exc:
        return None, str(exc)


def _header_index_map(row_values: Sequence[Any]) -> dict[str, int]:
    return {_clean_text(v): idx for idx, v in enumerate(row_values) if _clean_text(v)}


def read_workbook(
    xlsx_path: Path,
    interim_dir: Path = DEFAULT_INTERIM_DIR,  # noqa: ARG001 - imzada uyumluluk için tutulur
    cast_root: Path = DEFAULT_CAST_ROOT,  # noqa: ARG001 - imzada uyumluluk için tutulur
) -> dict[str, Any]:
    """4 sekmeli altın veri Excel çalışma kitabını yapılandırılmış ham sözlüğe okur."""
    from openpyxl import load_workbook

    path = Path(xlsx_path)
    wb = load_workbook(path, data_only=True)
    try:
        missing_sheets = [
            s for s in (SHEET_GUIDE, SHEET_TRANSCRIPT, SHEET_AD, SHEET_SOUNDS) if s not in wb.sheetnames
        ]
        if missing_sheets:
            raise ValueError(f"Eksik sekme(ler): {missing_sheets}")

        # Yönerge & Kadro: klip adı + KadroDisi Notları
        ws_g = wb[SHEET_GUIDE]
        clip = ""
        kadro_disi_notlari: dict[str, str] = {}
        guide_rows = list(ws_g.iter_rows(values_only=True))
        in_kd_section = False
        kd_header_seen = False
        for row in guide_rows:
            c0 = _clean_text(row[0]) if row and len(row) > 0 else ""
            c1 = _clean_text(row[1]) if row and len(row) > 1 else ""
            if c0 == "Klip" and c1 and not clip:
                clip = c1
            if c0 == "KadroDisi Notları":
                in_kd_section = True
                kd_header_seen = False
                continue
            if in_kd_section:
                if not kd_header_seen:
                    if c0 == "Kod" and c1 == "Açıklama":
                        kd_header_seen = True
                    continue
                if c0:
                    kadro_disi_notlari[c0] = c1

        if not clip:
            clip = _infer_clip_from_path(path)
        show, video_id, offset = parse_clip(clip)

        # Transkript & Konuşmacı
        ws_t = wb[SHEET_TRANSCRIPT]
        t_rows = list(ws_t.iter_rows(values_only=False))
        konusmacilar: list[dict[str, Any]] = []
        if t_rows:
            hmap = _header_index_map([c.value for c in t_rows[0]])
            req_t = {"Segment", "Başlangıç (filmde)", "Bitiş (filmde)", "Altın metin", "Halüsinasyon",
                     "Konuşmacı", "Muhatap", "Görünüyor", "Not"}
            missing_cols = sorted(req_t - set(hmap))
            if missing_cols:
                raise ValueError(f"{SHEET_TRANSCRIPT} eksik sütun(lar): {missing_cols}")
            for row_idx, row in enumerate(t_rows[1:], start=2):
                seg_id = _parse_int(row[hmap["Segment"]].value)
                if seg_id is None:
                    continue
                s_val, s_err = _parse_offset_time(row[hmap["Başlangıç (filmde)"]].value, offset)
                e_val, e_err = _parse_offset_time(row[hmap["Bitiş (filmde)"]].value, offset)
                whisper = _clean_text(row[hmap["Whisper metni"]].value) if "Whisper metni" in hmap else ""
                c_gold = row[hmap["Altın metin"]]
                c_spk = row[hmap["Konuşmacı"]]
                is_silver = _is_silver_cell(c_spk) or _is_silver_cell(c_gold)
                konusmacilar.append({
                    "row": row_idx,
                    "segment_id": seg_id,
                    "start": s_val,
                    "end": e_val,
                    "start_error": s_err,
                    "end_error": e_err,
                    "whisper_text": whisper,
                    "gold_text": _clean_text(c_gold.value),
                    "halusinasyon": _clean_text(row[hmap["Halüsinasyon"]].value).lower(),
                    "konusmaci": _clean_text(c_spk.value),
                    "muhatap": _clean_text(row[hmap["Muhatap"]].value),
                    "gorunuyor": _clean_text(row[hmap["Görünüyor"]].value).lower(),
                    "not": _none_if_empty(row[hmap["Not"]].value),
                    "source": "silver_vlm" if is_silver else "human",
                })

        # AD & Boşluk Karakterleri
        ws_a = wb[SHEET_AD]
        a_rows = list(ws_a.iter_rows(values_only=False))
        bosluklar: list[dict[str, Any]] = []
        if a_rows:
            hmap = _header_index_map([c.value for c in a_rows[0]])
            req_a = {"Boşluk", "Başlangıç (filmde)", "Bitiş (filmde)", "Hece sınırı",
                     "Referans betimleme", "Görünen karakterler", "Odak karakterler", "Not"}
            missing_cols = sorted(req_a - set(hmap))
            if missing_cols:
                raise ValueError(f"{SHEET_AD} eksik sütun(lar): {missing_cols}")
            for row_idx, row in enumerate(a_rows[1:], start=2):
                gap_id = _parse_int(row[hmap["Boşluk"]].value)
                if gap_id is None:
                    continue
                s_val, s_err = _parse_offset_time(row[hmap["Başlangıç (filmde)"]].value, offset)
                e_val, e_err = _parse_offset_time(row[hmap["Bitiş (filmde)"]].value, offset)
                dur_raw = row[hmap["Süre (sn)"]].value if "Süre (sn)" in hmap else None
                dur_val = float(dur_raw) if isinstance(dur_raw, (int, float)) else None
                max_syl = _parse_int(row[hmap["Hece sınırı"]].value)
                c_text = row[hmap["Referans betimleme"]]
                c_gor = row[hmap["Görünen karakterler"]]
                c_odak = row[hmap["Odak karakterler"]]
                text_silver = _is_silver_cell(c_text)
                char_silver = _is_silver_cell(c_gor) or _is_silver_cell(c_odak)
                bosluklar.append({
                    "row": row_idx,
                    "gap_id": gap_id,
                    "start": s_val,
                    "end": e_val,
                    "start_error": s_err,
                    "end_error": e_err,
                    "duration": dur_val,
                    "max_syl": max_syl,
                    "text": _clean_text(c_text.value),
                    "gorunen_karakterler": _split_names(c_gor.value),
                    "odak_karakterler": _split_names(c_odak.value),
                    "not": _none_if_empty(row[hmap["Not"]].value),
                    "text_source": "silver_vlm" if text_silver else "human",
                    "char_source": "silver_vlm" if char_silver else "human",
                })

        # Ses Olayları
        ws_s = wb[SHEET_SOUNDS]
        s_rows = list(ws_s.iter_rows(values_only=False))
        header_idx = None
        for idx, row in enumerate(s_rows[:10]):
            if row and _clean_text(row[0].value) == "Başlangıç (filmde)":
                header_idx = idx
                break
        if header_idx is None:
            raise ValueError(f"{SHEET_SOUNDS} içinde başlık satırı ('Başlangıç (filmde)') bulunamadı")
        hmap = _header_index_map([c.value for c in s_rows[header_idx]])
        req_s = {"Başlangıç (filmde)", "Bitiş (filmde)", "Etiket", "Konuşma ile çakışıyor", "Önem", "Not"}
        missing_cols = sorted(req_s - set(hmap))
        if missing_cols:
            raise ValueError(f"{SHEET_SOUNDS} eksik sütun(lar): {missing_cols}")

        ses_olaylari: list[dict[str, Any]] = []
        for row_idx, row in enumerate(s_rows[header_idx + 1 :], start=header_idx + 2):
            cells = [row[hmap[col]] if hmap[col] < len(row) else None for col in SOUNDS_HEADERS]
            vals = [c.value if c is not None else None for c in cells]
            if all(v is None or (isinstance(v, str) and not v.strip()) for v in vals):
                continue
            s_val, s_err = _parse_offset_time(vals[0], offset)
            e_val, e_err = _parse_offset_time(vals[1], offset)
            is_silver = _is_silver_cell(cells[2])
            ses_olaylari.append({
                "row": row_idx,
                "start": s_val,
                "end": e_val,
                "start_error": s_err,
                "end_error": e_err,
                "label": _clean_text(vals[2]),
                "konusma_ile_cakisiyor": vals[3],
                "onem": _clean_text(vals[4]).lower(),
                "not": _none_if_empty(vals[5]),
                "source": "silver_vlm" if is_silver else "human",
            })
    finally:
        wb.close()

    return {
        "klip": clip,
        "show": show,
        "video_id": video_id,
        "offset": offset,
        "kilavuz_surumu": GUIDELINE_VERSION,
        "kadro_disi_notlari": kadro_disi_notlari,
        "konusmacilar": konusmacilar,
        "bosluklar": bosluklar,
        "ses_olaylari": ses_olaylari,
    }


# ---------------------------------------------------------------------------
# Doğrulama (validate_gold) — Kılavuz §4.1'deki 6 kontrol
# ---------------------------------------------------------------------------


def _check_duplicates(
    names: Sequence[str],
    sheet: str,
    row: int | None,
    field_name: str,
    report: ValidationReport,
) -> None:
    seen: set[str] = set()
    warned: set[str] = set()
    for name in names:
        if name in seen and name not in warned:
            report.add_warning(sheet, row, field_name, f"Mükerrer karakter adı: {name!r}")
            warned.add(name)
        seen.add(name)


def _check_note_for_code(
    name: str,
    row_note: str | None,
    kadro_disi_notlari: dict[str, str],
    sheet: str,
    row: int | None,
    field_name: str,
    report: ValidationReport,
) -> None:
    if name == "Belirsiz" and not row_note:
        report.add_warning(sheet, row, field_name, "Belirsiz kullanıldığında Not alanında gerekçe beklenir.")
    elif KADRO_DISI_RE.match(name) and not row_note and not _clean_text(kadro_disi_notlari.get(name)):
        report.add_warning(
            sheet,
            row,
            field_name,
            f"{name} için ne KadroDisi Notları tablosunda ne de satır Not sütununda açıklama var.",
        )


def validate_gold(
    data: dict[str, Any],
    cast_names: Sequence[str],
    segments: Sequence[dict[str, Any]],
    gaps: Sequence[dict[str, Any]],
    clip_duration: float,
    allow_partial: bool = False,
) -> ValidationReport:
    """Okunan altın etiket verisini kılavuz §4.1'deki 6 kurala göre doğrular."""
    report = ValidationReport()
    cast_set = {str(n).strip() for n in cast_names}
    kadro_disi_notlari: dict[str, str] = {
        _clean_text(k): _clean_text(v) for k, v in data.get("kadro_disi_notlari", {}).items()
    }
    for code in kadro_disi_notlari:
        if not KADRO_DISI_RE.match(code):
            report.add_error(
                SHEET_GUIDE,
                None,
                "KadroDisi Notları",
                f"Geçersiz kadro dışı kodu: {code!r} (beklenen: KadroDisi_1, KadroDisi_2, ...)",
            )

    missing_sev = "warning" if allow_partial else "error"

    def add_missing(sheet: str, row: int | None, field_name: str, message: str) -> None:
        if missing_sev == "warning":
            report.add_warning(sheet, row, field_name, message)
        else:
            report.add_error(sheet, row, field_name, message)

    # 1. Transkript & Konuşmacı
    real_speech_spans: list[tuple[float, float]] = []
    seen_seg_ids: set[int] = set()
    for item in data.get("konusmacilar", []):
        row = item.get("row")
        seg_id = item.get("segment_id")
        if seg_id is None or not (0 <= seg_id < len(segments)):
            report.add_error(SHEET_TRANSCRIPT, row, "Segment", f"Geçersiz segment id: {seg_id!r}")
            continue
        if seg_id in seen_seg_ids:
            report.add_error(SHEET_TRANSCRIPT, row, "Segment", f"Mükerrer segment id: {seg_id}")
        seen_seg_ids.add(seg_id)

        if item.get("start_error"):
            report.add_error(SHEET_TRANSCRIPT, row, "Başlangıç (filmde)", item["start_error"])
        if item.get("end_error"):
            report.add_error(SHEET_TRANSCRIPT, row, "Bitiş (filmde)", item["end_error"])

        s, e = item.get("start"), item.get("end")
        if s is not None and e is not None:
            if s >= e:
                report.add_error(SHEET_TRANSCRIPT, row, "Zaman", f"Başlangıç < Bitiş olmalı ({s:.3f} >= {e:.3f})")
            elif s < -START_TOL_S or e > clip_duration + END_TOL_S:
                report.add_error(
                    SHEET_TRANSCRIPT, row, "Zaman",
                    f"Klip aralığı dışında: [{s:.3f}, {e:.3f}] (0..{clip_duration:.3f})",
                )
            ref_seg = segments[seg_id]
            if abs(s - float(ref_seg["start"])) > REF_TIME_WARN_S or abs(e - float(ref_seg["end"])) > REF_TIME_WARN_S:
                report.add_warning(
                    SHEET_TRANSCRIPT, row, "Zaman",
                    f"Kaynak segment zamanından sapma var ({ref_seg['start']:.1f}-{ref_seg['end']:.1f} sn).",
                )

        hal_raw = item.get("halusinasyon")
        if hal_raw in (None, ""):
            hal_bool = False
            report.add_warning(SHEET_TRANSCRIPT, row, "Halüsinasyon", "Boş bırakıldı; 'hayir' varsayıldı.")
        else:
            hal_parsed = _norm_evet_hayir(hal_raw)
            if hal_parsed is None:
                report.add_error(
                    SHEET_TRANSCRIPT, row, "Halüsinasyon",
                    f"Geçersiz değer: {hal_raw!r} ('evet' veya 'hayir' olmalı)",
                )
                hal_bool = False
            else:
                hal_bool = hal_parsed

        gold_text = _clean_text(item.get("gold_text"))
        konusmaci = _clean_text(item.get("konusmaci"))
        muhatap = _clean_text(item.get("muhatap"))
        gorunuyor = _clean_text(item.get("gorunuyor")).lower()
        row_note = _none_if_empty(item.get("not"))

        if not hal_bool:
            if not gold_text:
                add_missing(SHEET_TRANSCRIPT, row, "Altın metin", "Altın metin boş bırakılmış.")
            if not konusmaci:
                add_missing(SHEET_TRANSCRIPT, row, "Konuşmacı", "Konuşmacı boş bırakılmış.")
            if not gorunuyor:
                add_missing(SHEET_TRANSCRIPT, row, "Görünüyor", "Görünüyor alanı boş bırakılmış.")
            span_s = s if s is not None else float(segments[seg_id]["start"])
            span_e = e if e is not None else float(segments[seg_id]["end"])
            if span_s < span_e:
                real_speech_spans.append((span_s, span_e))

        if konusmaci:
            if not _is_valid_character(konusmaci, cast_set):
                report.add_error(
                    SHEET_TRANSCRIPT, row, "Konuşmacı",
                    f"Kanonik olmayan ad veya geçersiz kod: {konusmaci!r}",
                )
            else:
                _check_note_for_code(
                    konusmaci, row_note, kadro_disi_notlari, SHEET_TRANSCRIPT, row, "Konuşmacı", report
                )

        if muhatap:
            if not _is_valid_character(muhatap, cast_set):
                report.add_error(
                    SHEET_TRANSCRIPT, row, "Muhatap",
                    f"Kanonik olmayan ad veya geçersiz kod: {muhatap!r}",
                )
            else:
                _check_note_for_code(
                    muhatap, row_note, kadro_disi_notlari, SHEET_TRANSCRIPT, row, "Muhatap", report
                )

        if gorunuyor and gorunuyor not in GORUNUYOR_VALUES:
            report.add_error(
                SHEET_TRANSCRIPT, row, "Görünüyor",
                f"Geçersiz değer: {gorunuyor!r} ({', '.join(GORUNUYOR_VALUES)} olmalı)",
            )

    for expected_id in range(len(segments)):
        if expected_id not in seen_seg_ids:
            add_missing(SHEET_TRANSCRIPT, None, "Segment", f"Eksik segment satırı: {expected_id}")

    # 2. AD & Boşluk Karakterleri
    gaps_by_id = {int(g["id"]): g for g in gaps}
    seen_gap_ids: set[int] = set()
    for item in data.get("bosluklar", []):
        row = item.get("row")
        gap_id = item.get("gap_id")
        if gap_id is None or gap_id not in gaps_by_id:
            report.add_error(SHEET_AD, row, "Boşluk", f"Geçersiz boşluk id: {gap_id!r}")
            continue
        if gap_id in seen_gap_ids:
            report.add_error(SHEET_AD, row, "Boşluk", f"Mükerrer boşluk id: {gap_id}")
        seen_gap_ids.add(gap_id)

        ref_gap = gaps_by_id[gap_id]
        if item.get("start_error"):
            report.add_error(SHEET_AD, row, "Başlangıç (filmde)", item["start_error"])
        if item.get("end_error"):
            report.add_error(SHEET_AD, row, "Bitiş (filmde)", item["end_error"])

        s, e = item.get("start"), item.get("end")
        if s is not None and e is not None:
            if s >= e:
                report.add_error(SHEET_AD, row, "Zaman", f"Başlangıç < Bitiş olmalı ({s:.3f} >= {e:.3f})")
            elif s < -START_TOL_S or e > clip_duration + END_TOL_S:
                report.add_error(
                    SHEET_AD, row, "Zaman",
                    f"Klip aralığı dışında: [{s:.3f}, {e:.3f}] (0..{clip_duration:.3f})",
                )
            if abs(s - float(ref_gap["start"])) > REF_TIME_WARN_S or abs(e - float(ref_gap["end"])) > REF_TIME_WARN_S:
                report.add_warning(
                    SHEET_AD, row, "Zaman",
                    f"Kaynak boşluk zamanından sapma var ({ref_gap['start']:.1f}-{ref_gap['end']:.1f} sn).",
                )

        max_syl = capacity(float(ref_gap["duration"]), "eleven", fast=True)
        sheet_max = item.get("max_syl")
        if sheet_max is not None and int(sheet_max) != max_syl:
            report.add_warning(
                SHEET_AD, row, "Hece sınırı",
                f"Tablodaki hece sınırı ({sheet_max}) hesaplanan değerden ({max_syl}) farklı; {max_syl} esas alındı.",
            )

        text = _clean_text(item.get("text"))
        if not text:
            add_missing(SHEET_AD, row, "Referans betimleme", "Referans betimleme boş bırakılmış.")
        elif text == EMPTY_MARK:
            pass
        elif text.lower() in ("(boş)", "(bos)"):
            report.add_error(
                SHEET_AD, row, "Referans betimleme",
                f"Boşluk işareti tam olarak {EMPTY_MARK!r} olmalı (girilen: {text!r}).",
            )
        else:
            syl = count_syllables(text)
            if syl > max_syl:
                report.add_error(
                    SHEET_AD, row, "Referans betimleme",
                    f"Hece sınırı aşıldı: {syl} > {max_syl} hece",
                )

        gorunen = [str(x).strip() for x in item.get("gorunen_karakterler", []) if str(x).strip()]
        odak = [str(x).strip() for x in item.get("odak_karakterler", []) if str(x).strip()]
        row_note = _none_if_empty(item.get("not"))

        _check_duplicates(gorunen, SHEET_AD, row, "Görünen karakterler", report)
        _check_duplicates(odak, SHEET_AD, row, "Odak karakterler", report)

        for name in gorunen:
            if not _is_valid_character(name, cast_set):
                report.add_error(
                    SHEET_AD, row, "Görünen karakterler",
                    f"Kanonik olmayan ad veya geçersiz kod: {name!r}",
                )
            else:
                _check_note_for_code(
                    name, row_note, kadro_disi_notlari, SHEET_AD, row, "Görünen karakterler", report
                )

        gorunen_set = set(gorunen)
        for name in odak:
            if not _is_valid_character(name, cast_set):
                report.add_error(
                    SHEET_AD, row, "Odak karakterler",
                    f"Kanonik olmayan ad veya geçersiz kod: {name!r}",
                )
            else:
                _check_note_for_code(
                    name, row_note, kadro_disi_notlari, SHEET_AD, row, "Odak karakterler", report
                )
            if name not in gorunen_set:
                report.add_error(
                    SHEET_AD, row, "Odak karakterler",
                    f"Odak karakter Görünen karakterler içinde yok: {name!r}",
                )

    for expected_gid in sorted(gaps_by_id):
        if expected_gid not in seen_gap_ids:
            add_missing(SHEET_AD, None, "Boşluk", f"Eksik boşluk satırı: {expected_gid}")

    # 3. Ses Olayları
    events_by_label: dict[str, list[tuple[float, float, int | None]]] = {}
    for item in data.get("ses_olaylari", []):
        row = item.get("row")
        if item.get("start_error"):
            report.add_error(SHEET_SOUNDS, row, "Başlangıç (filmde)", item["start_error"])
        if item.get("end_error"):
            report.add_error(SHEET_SOUNDS, row, "Bitiş (filmde)", item["end_error"])

        s, e = item.get("start"), item.get("end")
        if s is None and not item.get("start_error"):
            report.add_error(SHEET_SOUNDS, row, "Başlangıç (filmde)", "Başlangıç zamanı zorunludur.")
        if e is None and not item.get("end_error"):
            report.add_error(SHEET_SOUNDS, row, "Bitiş (filmde)", "Bitiş zamanı zorunludur.")

        valid_span = False
        if s is not None and e is not None:
            if s >= e:
                report.add_error(SHEET_SOUNDS, row, "Zaman", f"Başlangıç < Bitiş olmalı ({s:.3f} >= {e:.3f})")
            else:
                dur = e - s
                if dur < MIN_EVENT_S - TIME_EPS:
                    report.add_error(
                        SHEET_SOUNDS, row, "Zaman",
                        f"Ses olayı en az {MIN_EVENT_S} sn olmalı (süre: {dur:.3f} sn)",
                    )
                if s < -START_TOL_S or e > clip_duration + END_TOL_S:
                    report.add_error(
                        SHEET_SOUNDS, row, "Zaman",
                        f"Klip aralığı dışında: [{s:.3f}, {e:.3f}] (0..{clip_duration:.3f})",
                    )
                valid_span = True

        label = _clean_text(item.get("label"))
        if not label:
            report.add_error(SHEET_SOUNDS, row, "Etiket", "Ses etiketi zorunludur.")
        elif label not in WHITELIST:
            if label != label.lower() or not DIGER_LABEL_RE.match(label):
                report.add_error(
                    SHEET_SOUNDS, row, "Etiket",
                    f"Geçersiz ses etiketi: {label!r} (16 WHITELIST etiketi veya küçük harf 'diger:<kısa_ad>' olmalı)",
                )

        if valid_span and label:
            events_by_label.setdefault(label, []).append((s, e, row))

        onem = _clean_text(item.get("onem")).lower()
        if onem not in ONEM_VALUES:
            report.add_error(
                SHEET_SOUNDS, row, "Önem",
                f"Geçersiz önem değeri: {onem!r} ({', '.join(ONEM_VALUES)} olmalı)",
            )

        ovl_raw = item.get("konusma_ile_cakisiyor")
        ovl_bool = _norm_evet_hayir(ovl_raw)
        if ovl_bool is None:
            report.add_error(
                SHEET_SOUNDS, row, "Konuşma ile çakışıyor",
                f"Geçersiz değer: {ovl_raw!r} ('evet' veya 'hayir' olmalı)",
            )
        elif not ovl_bool and valid_span:
            if any(s < se and e > ss for ss, se in real_speech_spans):
                report.add_warning(
                    SHEET_SOUNDS, row, "Konuşma ile çakışıyor",
                    "Gerçek konuşma segmentiyle çakışma var; 'evet' olarak işaretlenmesi önerilir.",
                )

    for label, spans in events_by_label.items():
        spans.sort(key=lambda x: (x[0], x[1]))
        for (prev_s, prev_e, prev_r), (cur_s, cur_e, cur_r) in zip(spans, spans[1:]):
            gap_s = cur_s - prev_e
            if gap_s <= MAX_GAP_S + TIME_EPS:
                report.add_warning(
                    SHEET_SOUNDS,
                    cur_r,
                    "Zaman",
                    f"Aynı etiketli ('{label}') ardışık olaylar arası {gap_s:.2f} sn <= {MAX_GAP_S} sn "
                    f"(satır {prev_r} ile birleştirilmesi önerilir).",
                )

    return report


# ---------------------------------------------------------------------------
# Altın JSON üretimi (import_workbook)
# ---------------------------------------------------------------------------


def _append_hallucination_note(note: str | None) -> str:
    if not note:
        return HALLUCINATION_NOTE
    if HALLUCINATION_NOTE in note:
        return note
    return f"{HALLUCINATION_NOTE}; {note}"


def _write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def import_workbook(
    xlsx_path: Path,
    annotator: str = "faruk",
    out_dir: Path = DEFAULT_OUT_DIR,
    *,
    interim_dir: Path = DEFAULT_INTERIM_DIR,
    cast_root: Path = DEFAULT_CAST_ROOT,
    allow_partial: bool = False,
    silver_model: str = DEFAULT_SILVER_MODEL,
) -> tuple[ValidationReport, dict[str, Path]]:
    """Çalışma kitabını doğrular; hata yoksa 4 altın JSON dosyasını yazar, hata varsa yazmadan rapor döndürür."""
    data = read_workbook(xlsx_path, interim_dir=interim_dir, cast_root=cast_root)
    clip = data["klip"]
    show = data["show"]
    segments, gaps, clip_dur = _load_clip_inputs(clip, interim_dir)
    cast_names = load_cast_names(show, cast_root)

    report = validate_gold(data, cast_names, segments, gaps, clip_dur, allow_partial=allow_partial)
    if not report.ok:
        return report, {}

    has_silver = (
        any(item.get("source") == "silver_vlm" for item in data.get("konusmacilar", []))
        or any(
            item.get("text_source") == "silver_vlm" or item.get("char_source") == "silver_vlm"
            for item in data.get("bosluklar", [])
        )
        or any(item.get("source") == "silver_vlm" for item in data.get("ses_olaylari", []))
    )

    gaps_by_id = {int(g["id"]): g for g in gaps}
    transcript_segs: list[dict[str, Any]] = []
    char_speakers: list[dict[str, Any]] = []
    for item in sorted(data["konusmacilar"], key=lambda x: x["segment_id"]):
        seg_id = item["segment_id"]
        ref_seg = segments[seg_id]
        hal = _norm_evet_hayir(item.get("halusinasyon")) is True
        s_item, e_item = item.get("start"), item.get("end")
        if s_item is not None and e_item is not None and s_item < e_item:
            start = round(float(s_item), 3)
            end = round(float(e_item), 3)
        else:
            start = round(float(ref_seg["start"]), 3)
            end = round(float(ref_seg["end"]), 3)
        note = _none_if_empty(item.get("not"))
        if hal:
            note = _append_hallucination_note(note)
        whisper_text = _clean_text(item.get("whisper_text")) or _clean_text(ref_seg.get("text"))
        gold_text = "" if hal else _clean_text(item.get("gold_text"))
        konusmaci = _clean_text(item.get("konusmaci")) or ("Belirsiz" if hal else "")
        gorunuyor = _clean_text(item.get("gorunuyor")).lower() or ("hayir" if hal else "")
        muhatap = _none_if_empty(item.get("muhatap"))

        tr_rec: dict[str, Any] = {
            "segment_id": seg_id,
            "start": start,
            "end": end,
            "whisper_text": whisper_text,
            "gold_text": gold_text,
            "halusinasyon": hal,
            "not": note,
        }
        sp_rec: dict[str, Any] = {
            "segment_id": seg_id,
            "start": start,
            "end": end,
            "konusmaci": konusmaci,
            "muhatap": muhatap,
            "gorunuyor": gorunuyor,
            "not": note,
        }
        if has_silver:
            src = item.get("source", "human")
            tr_rec["source"] = src
            sp_rec["source"] = src
        transcript_segs.append(tr_rec)
        char_speakers.append(sp_rec)

    ref_ad_gaps: list[dict[str, Any]] = []
    char_gaps: list[dict[str, Any]] = []
    for item in sorted(data["bosluklar"], key=lambda x: x["gap_id"]):
        gid = item["gap_id"]
        ref_gap = gaps_by_id[gid]
        start = round(float(ref_gap["start"]), 3)
        end = round(float(ref_gap["end"]), 3)
        duration = round(float(ref_gap["duration"]), 3)
        max_syl = capacity(float(ref_gap["duration"]), "eleven", fast=True)
        text = _clean_text(item.get("text"))
        is_empty = text == EMPTY_MARK
        syllables = 0 if (is_empty or not text) else count_syllables(text)
        note = _none_if_empty(item.get("not"))
        gorunen = _dedupe_preserve([str(x).strip() for x in item.get("gorunen_karakterler", []) if str(x).strip()])
        odak = _dedupe_preserve([str(x).strip() for x in item.get("odak_karakterler", []) if str(x).strip()])

        ad_rec: dict[str, Any] = {
            "gap_id": gid,
            "start": start,
            "end": end,
            "duration": duration,
            "max_syl": max_syl,
            "text": text,
            "is_empty": is_empty,
            "syllables": syllables,
            "not": note,
        }
        ch_rec: dict[str, Any] = {
            "gap_id": gid,
            "start": start,
            "end": end,
            "gorunen_karakterler": gorunen,
            "odak_karakterler": odak,
            "not": note,
        }
        if has_silver:
            ad_rec["source"] = item.get("text_source", "human")
            ch_rec["source"] = item.get("char_source", "human")
        ref_ad_gaps.append(ad_rec)
        char_gaps.append(ch_rec)

    sounds_out: list[dict[str, Any]] = []
    for item in data["ses_olaylari"]:
        s_rec: dict[str, Any] = {
            "klip": clip,
            "start": round(float(item["start"]), 3),
            "end": round(float(item["end"]), 3),
            "label": _clean_text(item["label"]),
            "konusma_ile_cakisiyor": _norm_evet_hayir(item["konusma_ile_cakisiyor"]) is True,
            "onem": _clean_text(item["onem"]).lower(),
            "not": _none_if_empty(item.get("not")),
        }
        if has_silver:
            s_rec["source"] = item.get("source", "human")
        sounds_out.append(s_rec)
    sounds_out.sort(key=lambda x: (x["start"], x["end"], x["label"]))

    transcript_payload: dict[str, Any] = {
        "klip": clip,
        "kilavuz_surumu": GUIDELINE_VERSION,
        "annotator": annotator,
    }
    ref_ad_payload: dict[str, Any] = {
        "klip": clip,
        "kilavuz_surumu": GUIDELINE_VERSION,
        "annotator": annotator,
    }
    characters_payload: dict[str, Any] = {
        "klip": clip,
        "kilavuz_surumu": GUIDELINE_VERSION,
        "kadro_disi_notlari": data.get("kadro_disi_notlari", {}),
    }
    if has_silver:
        transcript_payload["silver_model"] = silver_model
        ref_ad_payload["silver_model"] = silver_model
        characters_payload["silver_model"] = silver_model
    transcript_payload["segments"] = transcript_segs
    ref_ad_payload["gaps"] = ref_ad_gaps
    characters_payload["konusmacilar"] = char_speakers
    characters_payload["bosluklar"] = char_gaps

    target_dir = Path(out_dir)
    written = {
        "transcript_gold": _write_json(target_dir / f"{clip}.transcript_gold.json", transcript_payload),
        "ref_ad": _write_json(target_dir / f"{clip}.ref_ad.json", ref_ad_payload),
        "characters": _write_json(target_dir / f"{clip}.characters.json", characters_payload),
        "sounds_gold": _write_json(target_dir / f"{clip}.sounds_gold.json", sounds_out),
    }
    return report, written

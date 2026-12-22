"""dataset/tvacc-tr-ad-v1 paketini schema.json'a karşı doğrular (jsonschema bağımlılığı yok: küçük özyinelemeli denetçi)."""
import json
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1] / "dataset" / "tvacc-tr-ad-v1"
_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None), "number": (int, float), "integer": int}


def check(value, schema, path="$"):
    errs = []
    types = schema.get("type")
    if types:
        ok = any(isinstance(value, _TYPES[t]) and not (t in ("number", "integer") and isinstance(value, bool))
                 for t in ([types] if isinstance(types, str) else types))
        if not ok:
            return [f"{path}: tip {type(value).__name__}, beklenen {types}"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} enum dışı")
    if "minimum" in schema and isinstance(value, (int, float)) and value < schema["minimum"]:
        errs.append(f"{path}: {value} < minimum")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        errs += [f"{path}: eksik alan {k}" for k in schema.get("required", []) if k not in value]
        if schema.get("additionalProperties") is False:
            errs += [f"{path}: bilinmeyen alan {k}" for k in value if k not in props]
        for k, v in value.items():
            if k in props:
                errs += check(v, props[k], f"{path}.{k}")
    if isinstance(value, list) and "items" in schema:
        for i, v in enumerate(value):
            errs += check(v, schema["items"], f"{path}[{i}]")
    return errs


@pytest.mark.skipif(not PKG.exists(), reason="dataset üretilmemiş (scripts/build_dataset.py)")
def test_package_valid():
    schema = json.loads((PKG / "schema.json").read_text(encoding="utf-8"))
    clips = sorted((PKG / "clips").glob("*.json"))
    assert len(clips) == 6
    for p in clips:
        doc = json.loads(p.read_text(encoding="utf-8"))
        assert check(doc, schema) == [], p.name
        assert doc["clip_id"] == p.stem and p.stem.endswith(f"_{doc['youtube_id']}_{doc['start_s']}")
        for rec in doc["transcript"] + doc["ad_refs"] + doc["sound_events"]:
            assert rec["yt_start"] == pytest.approx(doc["start_s"] + rec["start"], abs=1e-3)
            assert rec["start"] < rec["end"] <= doc["duration_s"] + 1.0
    stats = json.loads((PKG / "stats.json").read_text(encoding="utf-8"))
    assert stats["total"]["clips"] == 6
    # Kişisel veri / medya sızıntısı yok
    assert not [f for f in PKG.rglob("*") if f.suffix.lower() in {".mp4", ".wav", ".jpg", ".png", ".xlsx"}]
    assert "@" not in "".join(f.read_text(encoding="utf-8") for f in PKG.rglob("*.json"))


def test_checker_catches_errors():
    s = {"type": "object", "required": ["a"], "properties": {"a": {"enum": ["x"]}}, "additionalProperties": False}
    assert check({"a": "x"}, s) == []
    assert len(check({"a": "y", "b": 1}, s)) == 2

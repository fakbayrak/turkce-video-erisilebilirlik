"""S3 LLM puanlama paneli. Proje kökünden: .venv\\Scripts\\python.exe scripts/s3_llm_panel.py --judges gemini,qwen,glm,claude --clips bavul_hYKtmYgIqZo_30
Çıktı: data/processed/s3_panel_<hakem>.json (satır listesi; yeniden çalıştırınca bitmiş boşlukları atlar).
Gizli anahtar (s3_sistem_anahtari.json) yalnız sonda özet tablosu için okunur, hakeme verilmez."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, "src")
from tvacc.evaluate import _claude, _frames, _grid  # noqa: E402
from tvacc.llm import chat  # noqa: E402
from tvacc.panel import DIMS, build_prompt, parse_response  # noqa: E402

XLSX = Path("data/annotations/s3_puanlama.xlsx")
ZAMAN = Path("data/annotations/s3_zamanlar.json")
KEY = Path("data/annotations/s3_sistem_anahtari.json")
WORK = Path("data/interim/panel")
VERTEX_MAX = 80
PAD = 2.0
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def read_xlsx(path: Path) -> list[dict]:
    """Ilk sayfanin Klip/Bosluk/Betimleme/Kod sutunlari. shortcut: openpyxl venv'de yok, yalniz bu sayfa bicimi; genel xlsx okuyucu degil."""
    z = zipfile.ZipFile(path)
    sst = [("".join(t.text or "" for t in si.iter(f"{NS}t"))) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{NS}si")] \
        if "xl/sharedStrings.xml" in z.namelist() else []
    rows = []
    for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(f"{NS}row"):
        cells = {}
        for c in r.iter(f"{NS}c"):
            col = re.match(r"[A-Z]+", c.get("r")).group()
            if c.get("t") == "s":
                cells[col] = sst[int(c.find(f"{NS}v").text)]
            elif c.get("t") == "inlineStr":
                cells[col] = "".join(t.text or "" for t in c.iter(f"{NS}t"))
            elif c.find(f"{NS}v") is not None:
                cells[col] = c.find(f"{NS}v").text
        rows.append(cells)
    return [{"clip": r["A"], "gap": int(float(r["B"])), "text": r.get("E", ""), "code": r["F"]} for r in rows[1:] if "A" in r]


def visual(judge: str, clip: str, gap: int, t0: float, t1: float):
    from tvacc.gaps import video_duration
    a, b = max(0.0, t0 - PAD), min(t1 + PAD, video_duration(f"data/raw/{clip}.mp4") - 0.5)
    d = WORK / clip
    d.mkdir(parents=True, exist_ok=True)
    if judge == "gemini":
        mp4 = d / f"g{gap}.mp4"
        if not mp4.exists():
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", f"data/raw/{clip}.mp4",
                            "-vf", "scale=-2:480", "-c:v", "libx264", "-crf", "28", "-c:a", "aac", "-b:a", "64k", str(mp4)], check=True)
        return mp4
    return _grid(_frames(f"data/raw/{clip}.mp4", a, b, d / f"f{gap}"), d / f"grid{gap}.jpg").resolve()


def ask(judge: str, prompt: str, vis) -> str:
    if judge == "gemini":
        from tvacc.video_events import _call
        return _call(vis, prompt, "Sen sesli betimleme puanlayıcısısın; yalnız istenen JSON'u döndür.")[0]
    if judge == "claude":
        return _claude(f"{prompt}\n\nGörsel: zaman damgalı kare ızgarası (her karenin sol üstünde t = klip içi sn). Bu dosyayı Read ile aç: {vis}", vis)
    return chat(judge, [{"role": "user", "content": prompt + "\n\nGörsel: boşluk çevresinden kare ızgarası (sol üstte t = klip içi sn)."}],
                images=[vis], max_tokens=4000)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--judges", default="gemini,qwen,glm,claude")
    ap.add_argument("--clips", default="bavul_hYKtmYgIqZo_30,sivas_bzOjtoGhtqM_3000,teamul_3HFwnZfNlSs_300")
    ap.add_argument("--xlsx", default=str(XLSX), help="ör. data/annotations/s3_ondeneme.xlsx")
    ap.add_argument("--tag", default="", help="çıktı adı soneki; eski çıktıları korur (ör. v2)")
    a = ap.parse_args()
    rows, zaman = read_xlsx(Path(a.xlsx)), json.loads(ZAMAN.read_text(encoding="utf-8"))
    gaps: dict = {}  # (klip, bosluk) -> {kod: metin}; xlsx sirasi korunur
    for r in rows:
        gaps.setdefault((r["clip"], r["gap"]), {})[r["code"]] = r["text"]
    clips = a.clips.split(",")
    for judge in a.judges.split(","):
        out = Path(f"data/processed/s3_panel_{judge}{'_' + a.tag if a.tag else ''}.json")
        done = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
        have = {(r["clip"], r["gap"]) for r in done if r["parsed"]}
        done = [r for r in done if r["parsed"]]  # ayrışmayanlar yeniden denenir
        calls = fails = 0
        for (clip, gap), items in gaps.items():
            if clip not in clips or (clip, gap) in have:
                continue
            if judge == "gemini" and calls >= VERTEX_MAX:
                print("Vertex sınırı (80) doldu"); break
            t0, t1 = min(v[0] for k, v in zaman.items() if k.startswith(f"{clip}|{gap}|")), max(v[1] for k, v in zaman.items() if k.startswith(f"{clip}|{gap}|"))
            codes = list(items)
            empty = {c for c, t in items.items() if t.strip() in ("", "(boş)")}
            prompt = build_prompt(t0, t1, items)
            try:
                raw = ask(judge, prompt, visual(judge, clip, gap, t0, t1))
                calls += 1
            except Exception as e:  # kimlik/kota hatasi: bu hakemi durdur, digerleri surer
                print(f"[{judge}] DURDU {clip} #{gap}: {type(e).__name__}: {str(e)[:200]}")
                break
            res = parse_response(raw, codes, empty)
            ok = bool(res) and all(any(v is not None for v in res[c].values()) for c in codes)
            fails += not ok
            for c in codes:
                done.append({"clip": clip, "gap": gap, "code": c, "parsed": ok, **{m: (res.get(c) or {}).get(m) for m in DIMS},
                             "en_iyi": res.get("en_iyi") if res else None, "raw": None if ok else (raw or "")[:1500]})
            out.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{judge}] çağrı={calls} ayrışmayan={fails} toplam_satır={len(done)}")
    summary(a.judges.split(","), a.tag)


def summary(judges: list[str], tag: str = "") -> None:
    key = json.loads(KEY.read_text(encoding="utf-8"))
    print("\nhakem x sistem ortalama (" + "/".join(DIMS) + "), n")
    for j in judges:
        f = Path(f"data/processed/s3_panel_{j}{'_' + tag if tag else ''}.json")
        if not f.exists():
            continue
        by: dict = {}
        for r in json.loads(f.read_text(encoding="utf-8")):
            by.setdefault(key[r["clip"]][r["code"]], []).append(r)
        for s in sorted(by):
            avg = [f"{sum(v)/len(v):.2f}" if (v := [r[m] for r in by[s] if r[m] is not None]) else "-" for m in DIMS]
            print(f"{j:7s} {s}: " + " / ".join(avg) + f"  n={len(by[s])}")


if __name__ == "__main__":
    main()

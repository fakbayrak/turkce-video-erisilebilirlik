"""Ablasyon koşuları (#43/#45). Kullanım: python scripts/run_ablation.py KOSUL[,KOSUL] KLIP[,KLIP]
Her koşul describe_two_stage.py'yi aynı süreçte çalıştırır; token kullanımı openai çağrılarından toplanır, kosu.json'a yazılır."""
import json
import runpy
import sys
import time
from pathlib import Path

from openai.resources.chat.completions import Completions

FLAGS = {"tam": ["--context", "yakin", "--named-dialogue", "--mark-faces"],
         "m2siz": ["--context", "yok", "--named-dialogue", "--mark-faces"],
         "genis": ["--context", "genis", "--named-dialogue", "--mark-faces"],
         "m1siz": ["--context", "yakin"]}
ROOT = Path("data/interim/ablation")
USE = {}  # model -> [çağrı, girdi, çıktı]
_orig = Completions.create


def _create(self, *a, **kw):
    r = _orig(self, *a, **kw)
    u = getattr(r, "usage", None)
    s = USE.setdefault(kw.get("model", "?"), [0, 0, 0])
    s[0] += 1
    if u:
        s[1] += u.prompt_tokens or 0
        s[2] += u.completion_tokens or 0
    return r


Completions.create = _create
(ROOT / "log").mkdir(parents=True, exist_ok=True)  # paralel süreçler ayrı dosyaya yazar; birleştirme: --merge
if sys.argv[1] == "--merge":
    logs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "log").glob("*.json"))]
    (ROOT / "kosu.json").write_text(json.dumps(logs, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.exit()
for cond in sys.argv[1].split(","):
    for clip in sys.argv[2].split(","):
        if (ROOT / cond / f"{clip}.json").exists():
            continue  # biten koşu atlanır
        USE.clear()
        t0 = time.time()
        status = "tamam"
        for attempt in range(3):  # en çok 2 yeniden deneme
            try:
                sys.argv = ["describe_two_stage.py", f"data/raw/{clip}.mp4", f"data/interim/{clip}.gaps.json", "--stage1", "frames",
                            "--suffix", f".abl-{cond}", *FLAGS[cond]]
                runpy.run_path("scripts/describe_two_stage.py", run_name="__main__")
                status = "tamam"
                break
            except Exception as e:  # noqa: BLE001
                status = f"hata: {type(e).__name__}: {e}"[:300]
        if status == "tamam":
            src = next(Path("data/interim").glob(f"{clip}.desc.2a-*.abl-{cond}.json"))
            d = json.loads(src.read_text(encoding="utf-8"))
            out = [{"gap_id": g["id"], "start": g["start"], "end": g["end"], "betimleme": g["betimleme"],
                    "betimleme_ham": g["betimleme_ham"], "hece": g["syllables"], "max_syl": g["max_syl"], "fits": g["fits"],
                    "kod_duzeltme": g["kod_duzeltme"]} for g in d["gaps"]]
            (ROOT / cond).mkdir(parents=True, exist_ok=True)
            (ROOT / cond / f"{clip}.json").write_text(json.dumps({"kosul": cond, "klip": clip, "gaps": out}, ensure_ascii=False, indent=1), encoding="utf-8")
        (ROOT / "log" / f"{cond}__{clip}.json").write_text(json.dumps({"kosul": cond, "klip": clip, "durum": status, "sn": round(time.time() - t0), "kullanim_model_cagri_girdi_cikti": dict(USE)}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("KOSU", cond, clip, status, dict(USE))

"""Yuz kumesi + diyalog adlariyla SPEAKER_xx adlandirir, <klip>.speakers_named.json ve <klip>.named.srt yazar.

Kullanim: .venv\\Scripts\\python.exe scripts/name_speakers.py [--clip KLIP ...]  (varsayilan: dev+test)
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tvacc.active_speaker import build, speaker_names  # noqa: E402
from tvacc.naming import analyze_clip, find_cast_path, load_cast  # noqa: E402
from tvacc.subtitles import build_cues, write_srt  # noqa: E402

I = Path("data/interim")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip", action="append")
    a = ap.parse_args()
    sp = json.loads(Path("data/annotations/splits.json").read_text(encoding="utf-8"))
    for clip in a.clip or sp["dev"] + sp["test"]:
        tr = json.loads((I / f"{clip}.json").read_text(encoding="utf-8"))
        faces = json.loads((I / f"{clip}.faces.json").read_text(encoding="utf-8"))
        cp = find_cast_path(clip)
        dmap = analyze_clip(clip, tr, load_cast(cp), cast_path=cp)["speaker_map"] if cp else {}
        res = build(clip, tr, faces, dmap)
        (I / f"{clip}.speakers_named.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        write_srt(build_cues(tr["segments"], speaker_names=speaker_names(res)), I / f"{clip}.named.srt")
        k = res["konusmacilar"]
        named = sum(1 for v in k.values() if v["ad"])
        src = dict(Counter(v["kaynak"] for v in k.values() if v["ad"]))
        linked = sum(1 for v in k.values() if v["kume"] is not None)
        tt = sum(1 for t in res["turlar"] if t["aktif_kume"] is not None)
        print(f"{clip}: adli {named}/{len(k)}, kaynak {src}, kumeye bagli {linked}, "
              f"yuzlu tur {tt}/{len(res['turlar'])}, cakisma {len(res['cakismalar'])}")
        for c in res["cakismalar"]:
            print("   cakisma:", c)
        for s, v in sorted(k.items()):
            print(f"   {s}: {v['ad']} ({v['kaynak']}, g={v['guven']}, kume={v['kume']})")


if __name__ == "__main__":
    main()
